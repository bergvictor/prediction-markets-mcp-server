from __future__ import annotations

import asyncio
import json
from typing import Callable

import httpx
import pytest

from prediction_markets_mcp import server

REQUIRED_MARKET_KEYS = {
    "source",
    "id",
    "title",
    "category",
    "status",
    "yes_probability",
    "no_probability",
    "yes_bid",
    "yes_ask",
    "spread",
    "volume_24h_usd",
    "volume_total_usd",
    "liquidity_usd",
    "close_time",
    "url",
}


def _patch_http(
    monkeypatch: pytest.MonkeyPatch,
    handler: Callable[[httpx.Request], httpx.Response],
) -> None:
    def fake_client(timeout: float = 20.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            headers={"User-Agent": server.USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
        )

    monkeypatch.setattr(server, "_client", fake_client)


def test_kalshi_normalization_dollars_and_legacy_cents() -> None:
    ev = {
        "event_ticker": "KXFEDDECISION-27JAN",
        "series_ticker": "KXFEDDECISION",
        "title": "Fed decision in Jan 2027?",
        "category": "Economics",
    }
    m_dollars = {
        "ticker": "KXFEDDECISION-27JAN-H0",
        "event_ticker": "KXFEDDECISION-27JAN",
        "title": "Fed decision in Jan 2027?",
        "yes_sub_title": "Hike 25 bps",
        "status": "active",
        "yes_bid_dollars": "0.1900",
        "yes_ask_dollars": "0.2100",
        "last_price_dollars": "0.2000",
        "volume_24h_fp": "12500.5",
        "volume_fp": "99000.25",
        "open_interest_fp": "41000.0",
        "close_time": "2027-01-27T19:00:00Z",
    }
    rec, hay = server._normalize_kalshi(m_dollars, ev)
    assert set(rec.keys()) == REQUIRED_MARKET_KEYS
    assert rec["source"] == "kalshi"
    assert rec["title"] == "Fed decision in Jan 2027? — Hike 25 bps"
    assert rec["yes_probability"] == 0.2
    assert rec["no_probability"] == 0.8
    assert rec["spread"] == 0.02
    assert rec["volume_24h_usd"] == 12500.5
    assert rec["volume_total_usd"] == 99000.25
    assert rec["liquidity_usd"] == 41000.0
    assert rec["url"] == "https://kalshi.com/markets/kxfeddecision/kxfeddecision-27jan"
    assert "hike 25 bps" in hay

    # Legacy cent integers (including 1 cent -> 0.01, not 1.0) and wide-book fallback to last_price.
    m_cents = {
        "ticker": "KXLEGACY-1",
        "title": "Legacy cent market",
        "status": "open",
        "yes_bid": 1,
        "yes_ask": 99,
        "last_price": 4,
        "volume_24h": 50,
        "volume": 500,
    }
    rec_c, _ = server._normalize_kalshi(m_cents)
    assert rec_c["yes_bid"] == 0.01
    assert rec_c["yes_ask"] == 0.99
    assert rec_c["spread"] == 0.98
    assert rec_c["yes_probability"] == 0.04
    assert rec_c["no_probability"] == 0.96


def test_polymarket_normalization_json_string_and_list() -> None:
    raw_str = {
        "id": "561992",
        "slug": "will-fed-cut-jan-2027",
        "question": "Will the Fed cut rates in January 2027?",
        "active": True,
        "closed": False,
        "outcomePrices": '["0.35", "0.65"]',
        "bestBid": 0.34,
        "bestAsk": 0.36,
        "volume24hr": 80000.123,
        "volumeNum": 250000.5,
        "liquidityNum": 95000.0,
        "endDate": "2027-01-27T19:00:00Z",
        "events": [{"slug": "fed-decision-january-2027", "tags": [{"label": "Macro"}]}],
    }
    rec, hay = server._normalize_polymarket(raw_str)
    assert set(rec.keys()) == REQUIRED_MARKET_KEYS
    assert rec["source"] == "polymarket"
    assert rec["id"] == "561992"
    assert rec["category"] == "Macro"
    assert rec["yes_probability"] == 0.35
    assert rec["no_probability"] == 0.65
    assert rec["spread"] == 0.02
    assert rec["url"] == "https://polymarket.com/event/fed-decision-january-2027"
    assert "will-fed-cut-jan-2027" in hay

    raw_list = {
        "id": "99",
        "question": "Closed list market",
        "active": True,
        "closed": True,
        "outcomePrices": [0.9],
        "volume": "1200",
    }
    rec_l, _ = server._normalize_polymarket(raw_list)
    assert rec_l["status"] == "closed"
    assert rec_l["yes_probability"] == 0.9
    assert rec_l["no_probability"] == 0.1
    assert rec_l["volume_total_usd"] == 1200.0


def test_search_filters_and_graceful_partial_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_ua: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_ua.append(req.headers["user-agent"])
        if req.url.host == "api.elections.kalshi.com":
            raise httpx.ReadTimeout("kalshi timeout")
        if req.url.path == "/public-search":
            return httpx.Response(
                200,
                json={
                    "events": [
                        {
                            "slug": "fed-jan",
                            "title": "Fed January",
                            "markets": [
                                {
                                    "id": "1",
                                    "slug": "fed-cut-25",
                                    "question": "Will the Fed cut rates by 25 bps?",
                                    "active": True,
                                    "closed": False,
                                    "outcomePrices": '["0.25","0.75"]',
                                    "volume24hr": 5000,
                                    "volumeNum": 50000,
                                },
                                {
                                    "id": "2",
                                    "slug": "fed-tiny",
                                    "question": "Will the Fed cut rates by 100 bps?",
                                    "active": True,
                                    "closed": False,
                                    "outcomePrices": '["0.01","0.99"]',
                                    "volume24hr": 100,
                                    "volumeNum": 200,
                                },
                                {
                                    "id": "3",
                                    "slug": "fed-closed",
                                    "question": "Will the Fed cut rates in 2020?",
                                    "active": True,
                                    "closed": True,
                                    "outcomePrices": '["1.0","0.0"]',
                                    "volume24hr": 0,
                                    "volumeNum": 900000,
                                },
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.search_prediction_markets(query="fed", min_volume_usd=1000, active_only=True)))
    assert all(ua == server.USER_AGENT for ua in seen_ua)
    assert res["sources_queried"] == ["kalshi", "polymarket"]
    assert len(res["warnings"]) == 1
    assert "kalshi" in res["warnings"][0] and "ReadTimeout" in res["warnings"][0]
    assert res["count"] == 1
    assert res["markets"][0]["id"] == "1"


def test_get_market_details_both_sources_and_404(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.elections.kalshi.com":
            if req.url.path == "/trade-api/v2/markets/KXBTC-1":
                return httpx.Response(
                    200,
                    json={
                        "market": {
                            "ticker": "KXBTC-1",
                            "event_ticker": "KXBTC",
                            "title": "Bitcoin above $100k?",
                            "status": "active",
                            "yes_bid_dollars": "0.55",
                            "yes_ask_dollars": "0.57",
                            "last_price_dollars": "0.56",
                            "open_interest_fp": "1234",
                            "rules_primary": "Resolves Yes if BTC >= 100k.",
                        }
                    },
                )
            if req.url.path == "/trade-api/v2/events/KXBTC":
                return httpx.Response(200, json={"event": {"series_ticker": "KXBTC", "category": "Crypto"}})
            return httpx.Response(404)
        if req.url.path == "/markets/slug/btc-100k":
            return httpx.Response(
                200,
                json={
                    "id": "42",
                    "slug": "btc-100k",
                    "question": "Will Bitcoin hit $100k?",
                    "active": True,
                    "closed": False,
                    "outcomePrices": '["0.60","0.40"]',
                    "outcomes": '["Yes","No"]',
                    "lastTradePrice": 0.6,
                    "description": "Based on Coinbase spot.",
                },
            )
        if req.url.path == "/markets/42":
            return httpx.Response(200, json={"id": "42", "slug": "btc-100k", "question": "Will Bitcoin hit $100k?"})
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)
    k = json.loads(asyncio.run(server.get_market_details("kalshi", "kxbtc-1")))["market"]
    assert k["id"] == "KXBTC-1"
    assert k["category"] == "Crypto"
    assert k["open_interest_usd"] == 1234.0
    assert k["description"] == "Resolves Yes if BTC >= 100k."

    p_slug = json.loads(asyncio.run(server.get_market_details("polymarket", "btc-100k")))["market"]
    assert p_slug["id"] == "42"
    assert p_slug["slug"] == "btc-100k"
    assert p_slug["outcomes"] == ["Yes", "No"]

    p_id = json.loads(asyncio.run(server.get_market_details("polymarket", "42")))["market"]
    assert p_id["id"] == "42"

    missing = json.loads(asyncio.run(server.get_market_details("kalshi", "MISSING-1")))
    assert "not found" in missing["error"].lower()


def test_top_markets_sorting_24h_with_total_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.elections.kalshi.com":
            if req.url.path.endswith("/series"):
                return httpx.Response(200, json={"series": [{"ticker": "S1", "volume_fp": "1000"}]})
            return httpx.Response(
                200,
                json={
                    "events": [
                        {
                            "event_ticker": "E1",
                            "series_ticker": "S1",
                            "markets": [
                                {"ticker": "K-ZERO-BIG", "title": "Zero 24h big total", "status": "active", "volume_24h_fp": "0", "volume_fp": "900000", "last_price_dollars": "0.5"},
                                {"ticker": "K-HIGH", "title": "High 24h", "status": "active", "volume_24h_fp": "50000", "volume_fp": "60000", "last_price_dollars": "0.5"},
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json=[
                {"id": "P-MID", "question": "Mid 24h", "active": True, "closed": False, "outcomePrices": '["0.5","0.5"]', "volume24hr": 10000, "volumeNum": 20000},
                {"id": "P-ZERO-SMALL", "question": "Zero 24h small total", "active": True, "closed": False, "outcomePrices": '["0.5","0.5"]', "volume24hr": 0, "volumeNum": 5000},
            ],
        )

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.get_top_markets_by_volume(source="all", limit=10)))
    assert [m["id"] for m in res["markets"]] == ["K-HIGH", "P-MID", "K-ZERO-BIG", "P-ZERO-SMALL"]


def test_compare_cross_platform_odds_matching_and_diff(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.elections.kalshi.com":
            if req.url.path.endswith("/series"):
                return httpx.Response(200, json={"series": [{"ticker": "KXFEDDECISION", "title": "Fed meeting", "volume_fp": "9999"}]})
            return httpx.Response(
                200,
                json={
                    "events": [
                        {
                            "event_ticker": "KXFED-27JAN",
                            "series_ticker": "KXFEDDECISION",
                            "markets": [
                                {
                                    "ticker": "K-CUT",
                                    "title": "Will the Federal Reserve cut rates by 25 bps in Jan 2027?",
                                    "status": "active",
                                    "yes_bid_dollars": "0.24",
                                    "yes_ask_dollars": "0.26",
                                    "volume_24h_fp": "10000",
                                },
                                {
                                    "ticker": "K-UNREL",
                                    "title": "Fed meeting press conference mentions bagels?",
                                    "status": "active",
                                    "last_price_dollars": "0.10",
                                    "volume_24h_fp": "100",
                                },
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "events": [
                    {
                        "slug": "fed-jan-2027",
                        "markets": [
                            {
                                "id": "P-CUT",
                                "slug": "fed-cut-25-jan-2027",
                                "question": "Will the Fed decrease interest rates by 25 bps after the January 2027 meeting?",
                                "active": True,
                                "closed": False,
                                "outcomePrices": '["0.20","0.80"]',
                                "volume24hr": 20000,
                            },
                            {
                                "id": "P-NOISE",
                                "slug": "fed-weather",
                                "question": "Fed chair wears purple tie during eclipse?",
                                "active": True,
                                "closed": False,
                                "outcomePrices": '["0.05","0.95"]',
                                "volume24hr": 50,
                            },
                        ],
                    }
                ]
            },
        )

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.compare_cross_platform_odds(query="fed", limit=5)))
    assert res["kalshi_count"] == 2
    assert res["polymarket_count"] == 2
    assert res["count"] >= 1
    top = res["pairs"][0]
    assert top["kalshi"]["id"] == "K-CUT"
    assert top["polymarket"]["id"] == "P-CUT"
    assert top["similarity_score"] > 0.4
    assert top["yes_prob_diff_pct"] == 5.0
    assert "research" in res["note"].lower() and "financial advice" in res["note"].lower()


def test_validation_and_limit_clamping(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "gamma-api.polymarket.com":
            return httpx.Response(
                200,
                json=[
                    {"id": str(i), "question": f"Market {i}", "active": True, "closed": False, "outcomePrices": '["0.5","0.5"]', "volume24hr": i}
                    for i in range(150)
                ],
            )
        return httpx.Response(200, json={"series": []})

    _patch_http(monkeypatch, handler)
    assert "error" in json.loads(asyncio.run(server.search_prediction_markets(source="manifold")))
    assert "error" in json.loads(asyncio.run(server.get_top_markets_by_volume(source="bad")))
    assert "error" in json.loads(asyncio.run(server.get_market_details("bad", "123")))
    assert "error" in json.loads(asyncio.run(server.get_market_details("kalshi", "../etc/passwd")))
    assert "error" in json.loads(asyncio.run(server.compare_cross_platform_odds("   ")))

    high = json.loads(asyncio.run(server.get_top_markets_by_volume(source="polymarket", limit=999)))
    assert high["count"] == 100
    low = json.loads(asyncio.run(server.get_top_markets_by_volume(source="polymarket", limit=-5)))
    assert low["count"] == 1


def test_kalshi_fallback_scan_when_no_series_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/series"):
            return httpx.Response(200, json={"series": [{"ticker": "KXOTHER", "title": "Other", "volume_fp": "10"}]})
        if req.url.path.endswith("/events") and "series_ticker" not in req.url.params:
            return httpx.Response(
                200,
                json={
                    "events": [
                        {
                            "event_ticker": "KXELONMARS-99",
                            "series_ticker": "KXELONMARS",
                            "markets": [
                                {"ticker": "KXELONMARS-99", "title": "Will Elon Musk visit Mars?", "status": "active", "last_price_dollars": "0.11"}
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"events": []})

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.search_prediction_markets(query="elon mars", source="kalshi")))
    assert res["count"] == 1
    assert res["markets"][0]["id"] == "KXELONMARS-99"


def test_kalshi_retries_once_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def no_sleep(_delay: float) -> None:
        return None

    monkeypatch.setattr(server.asyncio, "sleep", no_sleep)

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        if req.url.path.endswith("/series"):
            return httpx.Response(200, json={"series": [{"ticker": "KXFED", "title": "Fed", "volume_fp": "100"}]})
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0.1"})
        return httpx.Response(
            200,
            json={
                "events": [
                    {
                        "event_ticker": "KXFED-1",
                        "series_ticker": "KXFED",
                        "markets": [{"ticker": "KXFED-1", "title": "Fed rate?", "status": "active", "last_price_dollars": "0.5"}],
                    }
                ]
            },
        )

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.search_prediction_markets(query="fed", source="kalshi")))
    assert calls == 2
    assert res["count"] == 1
    assert res["warnings"] == []

