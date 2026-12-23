# prediction-markets-mcp-server

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP Registry](https://img.shields.io/badge/MCP%20Registry-io.github.bergvictor%2Fprediction--markets--mcp--server-blue)](https://registry.modelcontextprotocol.io/v0/servers?search=prediction-markets-mcp-server)
[![CI](https://github.com/bergvictor/prediction-markets-mcp-server/actions/workflows/ci.yml/badge.svg)](https://github.com/bergvictor/prediction-markets-mcp-server/actions/workflows/ci.yml)

Standalone, MIT-licensed Model Context Protocol (MCP) server for querying live public [Kalshi](https://kalshi.com) and [Polymarket](https://polymarket.com) prediction markets over `stdio`. No API keys or accounts are required.

All tools return read-only market quotes for research only — not trade execution or financial advice.

## Tools

| Tool | Parameters | Defaults | Purpose |
| --- | --- | --- | --- |
| `search_prediction_markets` | `query`, `source`, `limit`, `min_volume_usd`, `active_only` | `""`, `"all"`, `20`, `0.0`, `True` | Search and filter Kalshi and/or Polymarket contracts with graceful degradation if one upstream fails |
| `get_market_details` | `source`, `market_id` | required, required | Fetch live pricing and metadata for a single Kalshi ticker or Polymarket slug/ID |
| `get_top_markets_by_volume` | `source`, `limit` | `"all"`, `20` | Return active markets sorted descending by 24h volume (falling back to total volume when 24h is zero) |
| `compare_cross_platform_odds` | `query`, `limit` | required, `10` | Match closest active Kalshi and Polymarket contracts and report implied Yes probability differences in percentage points |

`limit` is clamped to `1..100` for `search_prediction_markets` and `get_top_markets_by_volume`, and `1..50` for `compare_cross_platform_odds`. `source` accepts `"all"`, `"kalshi"`, or `"polymarket"`.

Each normalized market record includes: `source`, `id`, `title`, `category`, `status`, `yes_probability` (`0.0..1.0`), `no_probability`, `yes_bid`, `yes_ask`, `spread`, `volume_24h_usd`, `volume_total_usd`, `liquidity_usd`, `close_time`, and `url`. `get_market_details` adds `subtitle`, `slug`, `last_price`, `open_interest_usd`, `outcomes`, and `description` when present.

## Local `stdio` vs Hosted Cloud (Apify PPE) vs `$299` Turnkey Setup

Use this free MIT server for interactive Kalshi and Polymarket quote lookups in Claude or Cursor. When you need unattended scheduled polling, stateful `onlyNew` / delta alerting on odds shifts and cross-venue spreads, bulk CSV/JSON exports, or Slack/Teams/Discord/n8n webhook alerts:

| Option | Pricing | What You Get |
| --- | --- | --- |
| **Local `stdio` MCP (this repo)** | `$0` (MIT, zero keys) | Interactive Kalshi & Polymarket search, market details, top volume, and cross-platform odds comparison inside Claude Desktop or Cursor |
| **Zero-Install Remote MCP & x402 (Base USDC)** | `$0` MCP preview · `$0.005/call` Base USDC (`eip155:8453`, zero API key) | Streamable HTTP MCP at [vimplement-tools.pages.dev/api/mcp](https://vimplement-tools.pages.dev/api/mcp) · Pay-per-call bulk JSON: [`/api/x402/markets`](https://vimplement-tools.pages.dev/api/x402/markets) (`$0.005`, up to 60 markets) · [x402 Docs](https://vimplement-tools.pages.dev/x402/) · [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402) |
| **Hosted Apify PPE Actor** | `$4 / 1,000` markets (`$5/mo` free Apify credit, `$0` idle) | [Kalshi & Polymarket Prediction Markets API](https://apify.com/vimplement/kalshi-polymarket-prediction-markets-api) — scheduled cron runs, pre-billing volume/liquidity filters (`$0` filtered), bulk CSV/JSON datasets & webhooks |
| **Live Browser Checker, Guide & n8n** | `$0` (no signup / MIT JSON) | [Live Kalshi vs Polymarket Odds Comparator](https://vimplement-tools.pages.dev/prediction-markets/) · [Guide: Arbitrage & Spread Scanner API (Python)](https://vimplement-tools.pages.dev/guides/kalshi-polymarket-arbitrage-api-python/) · [n8n Workflow #08](https://vimplement-tools.pages.dev/n8n-templates/) |
| **Done-For-You 48h Async Setup** | `$299` flat (`$0` retainer) | [Wire scheduled Kalshi/Polymarket spread, volume & odds alerts into Slack, Teams, Discord, Sheets, or n8n in 48h](https://vimplement-tools.pages.dev/dfy-setup/?preset=kalshi) |

### Zero-Install Remote MCP & x402 Base USDC Pay-Per-Call

Skip local `uvx`/Python installs by connecting directly to the hosted Streamable HTTP MCP server (zero API key required):

```bash
claude mcp add --transport http vimplement-live https://vimplement-tools.pages.dev/api/mcp
```

Cursor / Claude Desktop `mcp.json`: `{"mcpServers": {"vimplement-live": {"url": "https://vimplement-tools.pages.dev/api/mcp"}}}`

For direct pay-per-call bulk JSON on Base Mainnet USDC (`eip155:8453`, zero accounts or API keys): [`/api/x402/markets`](https://vimplement-tools.pages.dev/api/x402/markets) (`$0.005`, up to 60 markets) — see [x402 Docs](https://vimplement-tools.pages.dev/x402/) and [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402).

## Installation

Run directly with `uvx`:

```bash
uvx --from git+https://github.com/bergvictor/prediction-markets-mcp-server prediction-markets-mcp
```

Or install with `pip` inside a virtual environment (Python 3.10+):

```bash
python -m venv .venv
.venv/bin/pip install git+https://github.com/bergvictor/prediction-markets-mcp-server.git
```

Or run with Docker:

```bash
docker run -i --rm ghcr.io/bergvictor/prediction-markets-mcp-server:0.1.0
```

## Client Configuration

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "prediction-markets": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/bergvictor/prediction-markets-mcp-server", "prediction-markets-mcp"]
    }
  }
}
```

### Cursor

Add to `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "prediction-markets": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/bergvictor/prediction-markets-mcp-server", "prediction-markets-mcp"]
    }
  }
}
```

### Docker (Claude Desktop / Cursor)

```json
{
  "mcpServers": {
    "prediction-markets": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "ghcr.io/bergvictor/prediction-markets-mcp-server:0.1.0"]
    }
  }
}
```

## Development

```bash
git clone https://github.com/bergvictor/prediction-markets-mcp-server.git
cd prediction-markets-mcp-server
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
```

## Related Tools & Guides

- Guide — Connecting Claude Code & Cursor to live public data APIs via MCP: [vimplement-tools.pages.dev/guides/claude-code-mcp-data-apis](https://vimplement-tools.pages.dev/guides/claude-code-mcp-data-apis/)
- Full 22-tool hosted MCP toolkit: [github.com/bergvictor/vimplement-mcp-toolkit](https://github.com/bergvictor/vimplement-mcp-toolkit)

## License

[MIT](LICENSE)
