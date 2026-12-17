from __future__ import annotations

import asyncio
from difflib import SequenceMatcher
import json
import math
import re
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from prediction_markets_mcp import __version__

USER_AGENT = f"prediction-markets-mcp-server/{__version__} victor.berg@vimplement.com"
KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
POLY_BASE = "https://gamma-api.polymarket.com"
SOURCES = ("kalshi", "polymarket")
MAX_LIMIT = 100
MAX_COMPARE_LIMIT = 50
KALSHI_ACTIVE_STATUSES = frozenset({"active", "open"})
RESEARCH_NOTE = "Read-only market quotes for research only; not trade execution or financial advice."

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,199}$")
_WS_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does", "for",
    "from", "how", "in", "is", "it", "its", "of", "on", "or", "that", "the",
    "this", "to", "was", "were", "what", "when", "who", "will", "with", "s",
})
_ALIASES = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "federal": "fed",
    "reserve": "fed",
    "bps": "bp",
    "decrease": "cut",
    "lower": "cut",
    "increase": "hike",
    "raise": "hike",
    "jan": "january",
    "feb": "february",
    "mar": "march",
    "apr": "april",
    "jun": "june",
    "jul": "july",
    "aug": "august",
    "sep": "september",
    "sept": "september",
    "oct": "october",
    "nov": "november",
    "dec": "december",
}
_QUERY_ALIASES = {
    "btc": ("btc", "bitcoin"),
    "bitcoin": ("bitcoin", "btc"),
    "eth": ("eth", "ethereum"),
    "ethereum": ("ethereum", "eth"),
    "fed": ("fed", "federal"),
}

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)

mcp = MCPServer("prediction-markets-mcp-server", version=__version__)


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _clamp(value: int, low: int = 1, high: int = MAX_LIMIT) -> int:
    return max(low, min(high, value))


def _clean(val: Any) -> str | None:
    if val is None:
        return None
    text = _WS_RE.sub(" ", str(val)).strip()
    return text or None


def _num(val: Any) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        parsed = float(val)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _first_num(mapping: dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        parsed = _num(mapping.get(key))
        if parsed is not None:
            return parsed
    return default


def _prob(val: Any) -> float | None:
    parsed = _num(val)
    if parsed is None:
        return None
    return round(max(0.0, min(1.0, parsed)), 4)


def _kalshi_price(market: dict[str, Any], dollars_key: str, cents_key: str) -> float | None:
    dollars = _num(market.get(dollars_key))
    if dollars is not None:
        return round(max(0.0, min(1.0, dollars)), 4)
    # Kalshi legacy integer price fields are denominated in cents (0..100).
    cents = _num(market.get(cents_key))
    if cents is None:
        return None
    return round(max(0.0, min(1.0, cents / 100.0)), 4)


def _parse_json_list(val: Any) -> list[Any]:
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
        except ValueError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def _client(timeout: float = 20.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
        follow_redirects=True,
    )


def _format_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, httpx.RequestError):
        return type(exc).__name__
    return "invalid JSON response"


def _resolve_sources(source: str) -> tuple[tuple[str, ...] | None, str | None]:
    norm = source.strip().lower() or "all"
    if norm == "all":
        return SOURCES, None
    if norm in SOURCES:
        return (norm,), None
    return None, f"Invalid source: {source}. Expected 'all', 'kalshi', or 'polymarket'."


def _validate_id(raw: str) -> str | None:
    cleaned = raw.strip()
    return cleaned if _ID_RE.match(cleaned) else None


def _normalize_kalshi(
    market: dict[str, Any],
    event: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    ev = event if isinstance(event, dict) else {}
    ticker = _clean(market.get("ticker")) or ""
    event_ticker = _clean(market.get("event_ticker") or ev.get("event_ticker")) or ""
    series_ticker = (_clean(ev.get("series_ticker") or market.get("series_ticker")) or "").lower()

    raw_title = _clean(market.get("title") or ev.get("title") or ticker) or ticker
    subtitle = _clean(market.get("yes_sub_title") or market.get("subtitle") or ev.get("sub_title"))
    if subtitle and subtitle.lower() not in ("yes", "no") and subtitle.lower() not in raw_title.lower():
        title = f"{raw_title} — {subtitle}"
    else:
        title = raw_title

    category = _clean(ev.get("category") or market.get("category"))
    status = (_clean(market.get("status")) or "unknown").lower()

    yes_bid = _kalshi_price(market, "yes_bid_dollars", "yes_bid")
    yes_ask = _kalshi_price(market, "yes_ask_dollars", "yes_ask")
    last_price = _kalshi_price(market, "last_price_dollars", "last_price")

    if yes_bid is not None and yes_ask is not None and yes_ask > 0:
        spread = round(max(0.0, yes_ask - yes_bid), 4)
        mid = round((yes_bid + yes_ask) / 2.0, 4)
        # Avoid misleading 0.50 midpoint on empty/wide books when a last trade exists.
        yes_prob = last_price if (spread > 0.5 and last_price is not None) else mid
    else:
        spread = None
        yes_prob = last_price if last_price is not None else yes_ask

    no_prob = round(max(0.0, min(1.0, 1.0 - yes_prob)), 4) if yes_prob is not None else None
    vol_24h = round(_first_num(market, "volume_24h_fp", "volume_24h"), 2)
    vol_total = round(_first_num(market, "volume_fp", "volume"), 2)
    liquidity = round(_first_num(market, "liquidity_dollars", "open_interest_fp", "open_interest"), 2)
    close_time = _clean(market.get("close_time") or market.get("expected_expiration_time"))

    if series_ticker and event_ticker:
        url = f"https://kalshi.com/markets/{quote(series_ticker, safe='')}/{quote(event_ticker.lower(), safe='')}"
    else:
        url = f"https://kalshi.com/markets/{quote(ticker.lower(), safe='')}"

    record = {
        "source": "kalshi",
        "id": ticker,
        "title": title,
        "category": category,
        "status": status,
        "yes_probability": yes_prob,
        "no_probability": no_prob,
        "yes_bid": yes_bid,
        "yes_ask": yes_ask,
        "spread": spread,
        "volume_24h_usd": vol_24h,
        "volume_total_usd": vol_total,
        "liquidity_usd": liquidity,
        "close_time": close_time,
        "url": url,
    }
    haystack = " ".join(
        p for p in (title, subtitle, category, ticker, event_ticker, series_ticker, _clean(ev.get("title"))) if p
    ).lower()
    return record, haystack


def _normalize_polymarket(
    raw: dict[str, Any],
    event: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    events = raw.get("events") if isinstance(raw.get("events"), list) else []
    parent = event if isinstance(event, dict) else (events[0] if events and isinstance(events[0], dict) else {})

    prices = _parse_json_list(raw.get("outcomePrices"))
    yes_prob = _prob(prices[0]) if len(prices) >= 1 else _prob(raw.get("lastTradePrice"))
    if len(prices) >= 2:
        no_prob = _prob(prices[1])
    elif yes_prob is not None:
        no_prob = round(max(0.0, min(1.0, 1.0 - yes_prob)), 4)
    else:
        no_prob = None

    yes_bid = _prob(raw.get("bestBid"))
    yes_ask = _prob(raw.get("bestAsk"))
    spread = round(max(0.0, yes_ask - yes_bid), 4) if (yes_bid is not None and yes_ask is not None) else None

    vol_24h = round(_first_num(raw, "volume24hr"), 2)
    vol_total = round(_first_num(raw, "volumeNum", "volume"), 2)
    liquidity = round(_first_num(raw, "liquidityNum", "liquidity"), 2)

    category = _clean(raw.get("category") or parent.get("category"))
    if not category:
        for tag in (parent.get("tags") or raw.get("tags") or []):
            if isinstance(tag, dict) and (label := _clean(tag.get("label"))):
                category = label
                break

    if raw.get("closed") is True:
        status = "closed"
    elif raw.get("active") is False:
        status = "inactive"
    else:
        status = "active"

    slug = _clean(raw.get("slug")) or ""
    market_id = _clean(raw.get("id")) or slug
    event_slug = _clean(parent.get("slug")) or slug
    title = _clean(raw.get("question") or raw.get("title") or parent.get("title") or slug) or market_id
    subtitle = _clean(raw.get("groupItemTitle"))
    close_time = _clean(raw.get("endDate") or raw.get("endDateIso") or parent.get("endDate"))
    url = f"https://polymarket.com/event/{quote(event_slug, safe='')}" if event_slug else "https://polymarket.com"

    record = {
        "source": "polymarket",
        "id": market_id,
        "title": title,
        "category": category,
        "status": status,
        "yes_probability": yes_prob,
        "no_probability": no_prob,
        "yes_bid": yes_bid,
        "yes_ask": yes_ask,
        "spread": spread,
        "volume_24h_usd": vol_24h,
        "volume_total_usd": vol_total,
        "liquidity_usd": liquidity,
        "close_time": close_time,
        "url": url,
    }
    haystack = " ".join(
        p for p in (title, subtitle, category, slug, event_slug, market_id, _clean(parent.get("title"))) if p
    ).lower()
    return record, haystack


def _query_tokens(query: str) -> list[str]:
    return _TOKEN_RE.findall(query.lower())


def _token_in(tok: str, haystack: str) -> bool:
    return any(alias in haystack for alias in _QUERY_ALIASES.get(tok, (tok,)))


def _matches_query(haystack: str, needle: str, tokens: list[str]) -> bool:
    if not tokens:
        return True
    if needle and needle in haystack:
        return True
    return all(_token_in(tok, haystack) for tok in tokens)


def _passes_volume(record: dict[str, Any], min_volume_usd: float) -> bool:
    if min_volume_usd <= 0:
        return True
    vol = record["volume_total_usd"] or record["volume_24h_usd"] or 0.0
    return vol >= min_volume_usd


def _volume_sort_key(record: dict[str, Any]) -> tuple[int, float, float, float]:
    v24 = record["volume_24h_usd"] or 0.0
    vtot = record["volume_total_usd"] or 0.0
    liq = record["liquidity_usd"] or 0.0
    return (1 if v24 > 0 else 0, v24, vtot, liq)


async def _fetch_kalshi_series_events(
    client: httpx.AsyncClient,
    series_tickers: list[str],
    *,
    active_only: bool,
    events_per_series: int,
) -> tuple[list[dict[str, Any]], int, int]:
    # Kalshi public endpoints burst-limit around ~10-20 req/s; keep concurrency gentle.
    sem = asyncio.Semaphore(3)
    failed = 0
    rate_limited = 0

    async def one(series_ticker: str) -> list[dict[str, Any]]:
        nonlocal failed, rate_limited
        params: dict[str, Any] = {
            "series_ticker": series_ticker,
            "with_nested_markets": "true",
            "limit": events_per_series,
        }
        if active_only:
            params["status"] = "open"
        async with sem:
            for attempt in range(2):
                try:
                    resp = await client.get(f"{KALSHI_BASE}/events", params=params)
                    if resp.status_code == 429 and attempt == 0:
                        delay = _num(resp.headers.get("retry-after"))
                        await asyncio.sleep(min(1.5, delay) if delay and delay > 0 else 0.4)
                        continue
                    resp.raise_for_status()
                    payload = resp.json()
                    events = payload.get("events") if isinstance(payload, dict) else None
                    return events if isinstance(events, list) else []
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 429:
                        rate_limited += 1
                    failed += 1
                    return []
                except (httpx.RequestError, ValueError):
                    failed += 1
                    return []
        return []

    batches = await asyncio.gather(*(one(st) for st in series_tickers))
    return [ev for batch in batches for ev in batch if isinstance(ev, dict)], failed, rate_limited


async def _scan_kalshi_events(
    client: httpx.AsyncClient,
    *,
    active_only: bool,
    max_pages: int,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    cursor: str | None = None
    for _ in range(max_pages):
        params: dict[str, Any] = {"with_nested_markets": "true", "limit": 200}
        if active_only:
            params["status"] = "open"
        if cursor:
            params["cursor"] = cursor
        resp = await client.get(f"{KALSHI_BASE}/events", params=params)
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, dict):
            break
        events = payload.get("events")
        if not isinstance(events, list) or not events:
            break
        collected.extend(ev for ev in events if isinstance(ev, dict))
        cursor = _clean(payload.get("cursor"))
        if not cursor:
            break
    return collected


def _select_kalshi_series(series_list: list[Any], needle: str, tokens: list[str]) -> list[str]:
    scored: list[tuple[int, float, str]] = []
    for item in series_list:
        if not isinstance(item, dict):
            continue
        ticker = _clean(item.get("ticker"))
        if not ticker:
            continue
        vol = _first_num(item, "volume_fp", "volume")
        if not tokens:
            scored.append((1, vol, ticker))
            continue
        tags = " ".join(str(t) for t in (item.get("tags") or []) if t)
        hay = f"{ticker} {item.get('title') or ''} {item.get('category') or ''} {tags}".lower()
        hits = sum(1 for tok in tokens if _token_in(tok, hay))
        if needle and needle in hay:
            hits = len(tokens) + 1
        elif hits == 0 or (hits < len(tokens) and len(tokens) == 1):
            continue
        scored.append((hits, vol, ticker))

    scored.sort(key=lambda row: (-row[0], -row[1]))
    cap = 8 if tokens else 12
    if tokens:
        full = [t for h, _, t in scored if h >= len(tokens)]
        if len(full) >= 5:
            return full[:cap]
    return [t for _, _, t in scored[:cap]]


async def _fetch_kalshi(
    client: httpx.AsyncClient,
    *,
    query: str,
    active_only: bool,
    min_volume_usd: float,
) -> tuple[list[dict[str, Any]], str | None]:
    needle = query.strip().lower()
    tokens = _query_tokens(query)

    # /events orders far-dated contracts first, so index active high-volume series first.
    resp = await client.get(f"{KALSHI_BASE}/series", params={"include_volume": "true"})
    resp.raise_for_status()
    payload = resp.json()
    series_list = payload.get("series") if isinstance(payload, dict) and isinstance(payload.get("series"), list) else []

    chosen = _select_kalshi_series(series_list, needle, tokens)
    if chosen:
        events, failed, rate_limited = await _fetch_kalshi_series_events(
            client,
            chosen,
            active_only=active_only,
            events_per_series=20 if tokens else 8,
        )
    else:
        events, failed, rate_limited = [], 0, 0

    def extract(ev_list: list[dict[str, Any]], seen: set[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for ev in ev_list:
            for market in ev.get("markets") or []:
                if not isinstance(market, dict):
                    continue
                rec, hay = _normalize_kalshi(market, ev)
                if not rec["id"] or rec["id"] in seen:
                    continue
                if active_only and rec["status"] not in KALSHI_ACTIVE_STATUSES:
                    continue
                if not _matches_query(hay, needle, tokens) or not _passes_volume(rec, min_volume_usd):
                    continue
                seen.add(rec["id"])
                rows.append(rec)
        return rows

    seen_ids: set[str] = set()
    rows = extract(events, seen_ids)
    if not rows:
        fallback = await _scan_kalshi_events(client, active_only=active_only, max_pages=3 if tokens else 1)
        rows.extend(extract(fallback, seen_ids))
    warning: str | None = None
    if chosen and failed > 0:
        reason = f"{rate_limited} rate-limited" if rate_limited else f"{failed} failed"
        warning = f"kalshi skipped {failed}/{len(chosen)} series ({reason})."
    return rows, warning


async def _fetch_polymarket(
    client: httpx.AsyncClient,
    *,
    query: str,
    limit: int,
    active_only: bool,
    min_volume_usd: float,
) -> list[dict[str, Any]]:
    needle = query.strip().lower()
    tokens = _query_tokens(query)
    seen_ids: set[str] = set()
    rows: list[dict[str, Any]] = []

    if tokens:
        params: dict[str, Any] = {"q": query.strip(), "limit_per_type": 25}
        if active_only:
            params["events_status"] = "active"
        resp = await client.get(f"{POLY_BASE}/public-search", params=params)
        resp.raise_for_status()
        payload = resp.json()
        events = payload.get("events") if isinstance(payload, dict) and isinstance(payload.get("events"), list) else []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            for raw in ev.get("markets") or []:
                if not isinstance(raw, dict):
                    continue
                rec, hay = _normalize_polymarket(raw, ev)
                if not rec["id"] or rec["id"] in seen_ids:
                    continue
                if active_only and rec["status"] != "active":
                    continue
                if not _matches_query(hay, needle, tokens) or not _passes_volume(rec, min_volume_usd):
                    continue
                seen_ids.add(rec["id"])
                rows.append(rec)
        return rows

    max_pages = 3 if (limit > 50 or min_volume_usd > 0) else 1
    for page in range(max_pages):
        params = {
            "order": "volume24hr",
            "ascending": "false",
            "limit": 100,
            "offset": page * 100,
        }
        if active_only:
            params["active"] = "true"
            params["closed"] = "false"
        resp = await client.get(f"{POLY_BASE}/markets", params=params)
        resp.raise_for_status()
        batch = resp.json()
        if not isinstance(batch, list) or not batch:
            break
        for raw in batch:
            if not isinstance(raw, dict):
                continue
            rec, _ = _normalize_polymarket(raw)
            if not rec["id"] or rec["id"] in seen_ids:
                continue
            if active_only and rec["status"] != "active":
                continue
            if not _passes_volume(rec, min_volume_usd):
                continue
            seen_ids.add(rec["id"])
            rows.append(rec)
        if len(batch) < 100 or len(rows) >= limit * 2:
            break
    return rows


async def _query_sources(
    sources: tuple[str, ...],
    *,
    query: str = "",
    limit: int = 20,
    active_only: bool = True,
    min_volume_usd: float = 0.0,
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    async def one(client: httpx.AsyncClient, src: str) -> tuple[str, list[dict[str, Any]], str | None]:
        try:
            if src == "kalshi":
                data, warn = await _fetch_kalshi(client, query=query, active_only=active_only, min_volume_usd=min_volume_usd)
                return src, data, warn
            else:
                data = await _fetch_polymarket(
                    client, query=query, limit=limit, active_only=active_only, min_volume_usd=min_volume_usd
                )
            return src, data, None
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
            return src, [], f"{src} upstream failed ({_format_error(exc)})."

    async with _client() as client:
        results = await asyncio.gather(*(one(client, src) for src in sources))

    by_source: dict[str, list[dict[str, Any]]] = {}
    warnings: list[str] = []
    for src, data, err in results:
        by_source[src] = data
        if err:
            warnings.append(err)
    return by_source, warnings


def _title_signature(title: str) -> tuple[frozenset[str], str]:
    tokens = [
        _ALIASES.get(tok, tok)
        for tok in _TOKEN_RE.findall(title.lower())
        if tok not in _STOPWORDS
    ]
    return frozenset(tokens), " ".join(tokens)


@mcp.tool(annotations=READ_ONLY)
async def search_prediction_markets(
    query: str = "",
    source: str = "all",
    limit: int = 20,
    min_volume_usd: float = 0.0,
    active_only: bool = True,
) -> str:
    """Search and filter Kalshi and/or Polymarket prediction markets. min_volume_usd filters total USD volume."""
    sources, err = _resolve_sources(source)
    if err or sources is None:
        return _json({"error": err})
    cap = _clamp(limit, 1, MAX_LIMIT)
    min_vol = max(0.0, float(min_volume_usd or 0.0))

    by_source, warnings = await _query_sources(
        sources, query=query, limit=cap, active_only=active_only, min_volume_usd=min_vol
    )
    merged = [rec for src in sources for rec in by_source.get(src, ())]
    merged.sort(key=_volume_sort_key, reverse=True)
    shown = merged[:cap]

    return _json({
        "query": query.strip() or None,
        "count": len(shown),
        "sources_queried": list(sources),
        "warnings": warnings,
        "markets": shown,
    })


@mcp.tool(annotations=READ_ONLY)
async def get_market_details(source: str, market_id: str) -> str:
    """Fetch live details and pricing for a single Kalshi ticker or Polymarket market slug/ID."""
    norm_source = source.strip().lower()
    if norm_source not in SOURCES:
        return _json({"error": f"Invalid source: {source}. Expected 'kalshi' or 'polymarket'."})
    ident = _validate_id(market_id)
    if not ident:
        return _json({"error": f"Invalid market_id: {market_id}."})

    async with _client() as client:
        try:
            if norm_source == "kalshi":
                ticker = ident.upper()
                resp = await client.get(f"{KALSHI_BASE}/markets/{quote(ticker, safe='')}")
                if resp.status_code == 404:
                    return _json({"error": f"Kalshi market not found: {ticker}."})
                resp.raise_for_status()
                payload = resp.json()
                market = payload.get("market") if isinstance(payload, dict) else None
                if not isinstance(market, dict):
                    return _json({"error": "Kalshi returned an invalid market payload."})

                event: dict[str, Any] | None = None
                if ev_ticker := _clean(market.get("event_ticker")):
                    try:
                        ev_resp = await client.get(f"{KALSHI_BASE}/events/{quote(ev_ticker, safe='')}")
                        if ev_resp.status_code == 200:
                            ev_data = ev_resp.json()
                            if isinstance(ev_data, dict) and isinstance(ev_data.get("event"), dict):
                                event = ev_data["event"]
                    except (httpx.RequestError, ValueError):
                        pass

                record, _ = _normalize_kalshi(market, event)
                record.update({
                    "subtitle": _clean(market.get("yes_sub_title") or market.get("subtitle")),
                    "slug": None,
                    "event_ticker": _clean(market.get("event_ticker")),
                    "last_price": _kalshi_price(market, "last_price_dollars", "last_price"),
                    "open_interest_usd": round(_first_num(market, "open_interest_fp", "open_interest"), 2),
                    "outcomes": ["Yes", "No"],
                    "description": _clean(market.get("rules_primary")),
                })
                return _json({"market": record})

            urls = (
                [f"{POLY_BASE}/markets/{quote(ident, safe='')}", f"{POLY_BASE}/markets/slug/{quote(ident, safe='')}"]
                if ident.isdigit()
                else [f"{POLY_BASE}/markets/slug/{quote(ident, safe='')}", f"{POLY_BASE}/markets/{quote(ident, safe='')}"]
            )
            raw: dict[str, Any] | None = None
            for url in urls:
                resp = await client.get(url)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                payload = resp.json()
                if isinstance(payload, dict) and (payload.get("id") or payload.get("slug")):
                    raw = payload
                    break
            if raw is None:
                return _json({"error": f"Polymarket market not found: {ident}."})

            record, _ = _normalize_polymarket(raw)
            record.update({
                "subtitle": _clean(raw.get("groupItemTitle")),
                "slug": _clean(raw.get("slug")),
                "event_ticker": None,
                "last_price": _prob(raw.get("lastTradePrice")),
                "open_interest_usd": None,
                "outcomes": [str(o) for o in _parse_json_list(raw.get("outcomes"))],
                "description": _clean(raw.get("description")),
            })
            return _json({"market": record})
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
            return _json({"error": f"{norm_source} upstream failed ({_format_error(exc)})."})


@mcp.tool(annotations=READ_ONLY)
async def get_top_markets_by_volume(source: str = "all", limit: int = 20) -> str:
    """Return active Kalshi and/or Polymarket markets sorted descending by 24h volume (falling back to total volume)."""
    sources, err = _resolve_sources(source)
    if err or sources is None:
        return _json({"error": err})
    cap = _clamp(limit, 1, MAX_LIMIT)

    by_source, warnings = await _query_sources(sources, query="", limit=cap, active_only=True)
    merged = [rec for src in sources for rec in by_source.get(src, ())]
    merged.sort(key=_volume_sort_key, reverse=True)
    shown = merged[:cap]

    return _json({
        "count": len(shown),
        "sources_queried": list(sources),
        "warnings": warnings,
        "markets": shown,
    })


@mcp.tool(annotations=READ_ONLY)
async def compare_cross_platform_odds(query: str, limit: int = 10) -> str:
    """Compare closest-matching active Kalshi and Polymarket markets for a topic query."""
    cleaned_query = query.strip()
    if not cleaned_query:
        return _json({"error": "Provide a non-empty query to compare markets across platforms."})
    cap = _clamp(limit, 1, MAX_COMPARE_LIMIT)

    by_source, warnings = await _query_sources(SOURCES, query=cleaned_query, limit=MAX_LIMIT, active_only=True)
    k_rows = sorted(by_source.get("kalshi", ()), key=_volume_sort_key, reverse=True)[:150]
    p_rows = sorted(by_source.get("polymarket", ()), key=_volume_sort_key, reverse=True)[:150]

    k_sigs = [_title_signature(r["title"]) for r in k_rows]
    p_sigs = [_title_signature(r["title"]) for r in p_rows]

    candidates: list[tuple[float, float, int, int]] = []
    for ki, (ktok, knorm) in enumerate(k_sigs):
        if not ktok:
            continue
        for pi, (ptok, pnorm) in enumerate(p_sigs):
            if not ptok:
                continue
            overlap = len(ktok & ptok)
            if overlap == 0:
                continue
            jaccard = overlap / len(ktok | ptok)
            if jaccard < 0.15 or (overlap == 1 and jaccard < 0.25):
                continue
            seq = SequenceMatcher(None, knorm, pnorm).ratio()
            candidates.append((jaccard, seq, ki, pi))

    candidates.sort(key=lambda item: (-item[0], -item[1]))
    used_k: set[int] = set()
    used_p: set[int] = set()
    pairs: list[dict[str, Any]] = []

    for jaccard, seq, ki, pi in candidates:
        if ki in used_k or pi in used_p:
            continue
        used_k.add(ki)
        used_p.add(pi)
        k_rec = k_rows[ki]
        p_rec = p_rows[pi]
        ky = k_rec["yes_probability"]
        py = p_rec["yes_probability"]
        diff_pct = round((ky - py) * 100.0, 2) if (ky is not None and py is not None) else None
        pairs.append({
            "similarity_score": round(jaccard * 0.8 + seq * 0.2, 4),
            "kalshi": k_rec,
            "polymarket": p_rec,
            "yes_prob_diff_pct": diff_pct,
        })
        if len(pairs) >= cap:
            break

    return _json({
        "query": cleaned_query,
        "count": len(pairs),
        "kalshi_count": len(by_source.get("kalshi", ())),
        "polymarket_count": len(by_source.get("polymarket", ())),
        "warnings": warnings,
        "note": RESEARCH_NOTE,
        "pairs": pairs,
    })


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
