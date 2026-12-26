# prediction-markets-mcp-server

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP Registry](https://img.shields.io/badge/MCP%20Registry-io.github.bergvictor%2Fprediction--markets--mcp--server-blue)](https://registry.modelcontextprotocol.io/v0/servers?search=prediction-markets-mcp-server)
[![CI](https://github.com/bergvictor/prediction-markets-mcp-server/actions/workflows/ci.yml/badge.svg)](https://github.com/bergvictor/prediction-markets-mcp-server/actions/workflows/ci.yml)

Standalone, MIT-licensed Model Context Protocol (MCP) server for querying live public [Kalshi](https://kalshi.com) and [Polymarket](https://polymarket.com) prediction markets over `stdio`. No API keys or accounts are required.

All tools return read-only market quotes for research only — not trade execution or financial advice.

## Instant Hosted Cloud Access (Zero Local Setup)

Skip local `uvx`/Python setup — query Kalshi & Polymarket odds directly over hosted MCP, pay per call in Base USDC with no API key, or run scheduled cross-venue spread monitors with Card/PayPal:

| Access Mode | Pricing & Billing | Direct Live Endpoints |
| --- | --- | --- |
| **Free Preview Remote MCP** | **`$0`** (zero auth, zero install) | [`vimplement-tools.pages.dev/api/mcp`](https://vimplement-tools.pages.dev/api/mcp) — `15` zero-auth tools + `x402_bulk_data_query` |
| **Pure Pay-Per-Call x402 MCP / REST** | **`$0.005–$0.01 / call`** (Base USDC, no API key) | [`vimplement-tools.pages.dev/api/x402/mcp`](https://vimplement-tools.pages.dev/api/x402/mcp) · [`vimplement-tools.pages.dev/x402/`](https://vimplement-tools.pages.dev/x402/) (25 PaidByBots-verified Base USDC endpoints incl. [`/api/x402/markets`](https://vimplement-tools.pages.dev/api/x402/markets)) |
| **Managed Bulk API on Apify Store** | **`$2.50 / 1k`** (`$1–$4/1k` suite, Card/PayPal live) | [Kalshi & Polymarket Prediction Markets API](https://apify.com/vimplement/kalshi-polymarket-prediction-markets-api) (Gold `$1.50/1k`, volume/liquidity filters, cron schedules & webhooks) |

## Tools

| Tool | Parameters | Defaults | Purpose |
| --- | --- | --- | --- |
| `search_prediction_markets` | `query`, `source`, `limit`, `min_volume_usd`, `active_only` | `""`, `"all"`, `20`, `0.0`, `True` | Search and filter Kalshi and/or Polymarket contracts with graceful degradation if one upstream fails |
| `get_market_details` | `source`, `market_id` | required, required | Fetch live pricing and metadata for a single Kalshi ticker or Polymarket slug/ID |
| `get_top_markets_by_volume` | `source`, `limit` | `"all"`, `20` | Return active markets sorted descending by 24h volume (falling back to total volume when 24h is zero) |
| `compare_cross_platform_odds` | `query`, `limit` | required, `10` | Match closest active Kalshi and Polymarket contracts and report implied Yes probability differences in percentage points |

`limit` is clamped to `1..100` for `search_prediction_markets` and `get_top_markets_by_volume`, and `1..50` for `compare_cross_platform_odds`. `source` accepts `"all"`, `"kalshi"`, or `"polymarket"`.

Each normalized market record includes: `source`, `id`, `title`, `category`, `status`, `yes_probability` (`0.0..1.0`), `no_probability`, `yes_bid`, `yes_ask`, `spread`, `volume_24h_usd`, `volume_total_usd`, `liquidity_usd`, `close_time`, and `url`. `get_market_details` adds `subtitle`, `slug`, `last_price`, `open_interest_usd`, `outcomes`, and `description` when present.

## Local `stdio` vs Hosted Remote MCP, x402, Apify & Automation Packages

Use this free MIT server for interactive Kalshi and Polymarket quote lookups in Claude or Cursor. When you need unattended scheduled polling, stateful `onlyNew` / delta alerting on odds shifts and cross-venue spreads, bulk CSV/JSON exports, or Slack/Teams/Discord/n8n webhook alerts:

| Option | Pricing | What You Get |
| --- | --- | --- |
| **Local `stdio` MCP (this repo)** | `$0` (MIT, zero keys) | Interactive Kalshi & Polymarket search, market details, top volume, and cross-platform odds comparison inside Claude Desktop or Cursor |
| **Zero-Auth Instant Remote MCP & x402 (Base USDC)** | `$0` MCP preview · `$0.005–$0.01/call` Base USDC (`eip155:8453`, zero API key) | **15 live hosted tools** (Healthy on Glama & Official MCP Registry `v1.24.0`) at [vimplement-tools.pages.dev/api/mcp](https://vimplement-tools.pages.dev/api/mcp) ([Quickstart](https://vimplement-tools.pages.dev/mcp-server/)) · **15 x402 endpoints** (OpenAPI 3.0.3): [`/api/x402/markets`](https://vimplement-tools.pages.dev/api/x402/markets) (`$0.005`, up to 60 markets) · [x402 Docs](https://vimplement-tools.pages.dev/x402/) · [OpenAPI 3.0.3](https://vimplement-tools.pages.dev/api/x402/openapi.json) · [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402) |
| **Hosted Apify PPE Actor** | `$2.50 / 1,000` markets (Gold `$1.50/1k` · `$0.00005` start · `$5/mo` free credit, `$0` idle) | [Kalshi & Polymarket Prediction Markets API](https://apify.com/vimplement/kalshi-polymarket-prediction-markets-api) — scheduled cron runs, pre-billing volume/liquidity filters (`$0` filtered), bulk CSV/JSON datasets & webhooks |
| **Live Browser Checker, Guide & n8n** | `$0` (no signup / MIT JSON) | [Live Kalshi vs Polymarket Odds Comparator](https://vimplement-tools.pages.dev/prediction-markets/) · [Guide: Arbitrage & Spread Scanner API (Python)](https://vimplement-tools.pages.dev/guides/kalshi-polymarket-arbitrage-api-python/) · [n8n Workflow #08](https://vimplement-tools.pages.dev/n8n-templates/) |
| **Done-For-You 48-Hour Automation Packages** | `$499–$1,499` fixed (`$299` single-pipeline starter, `$0` retainer) | [Done-For-You 48-Hour n8n / Slack / CRM Automation Packages](https://vimplement-tools.pages.dev/automation-packages/) · [Prediction-market quick setup (`$299`) into Slack, Teams, Discord, Sheets, or n8n](https://vimplement-tools.pages.dev/dfy-setup/?preset=kalshi) |

### Zero-Auth Instant Remote MCP (`15` Live Tools) & x402 Base USDC Pay-Per-Call

Skip local `uvx`/Python installs by connecting directly to our hosted **15-tool Streamable HTTP Remote MCP** (Healthy on Glama & Official MCP Registry `v1.24.0`, zero API key required — see [MCP Server Quickstart](https://vimplement-tools.pages.dev/mcp-server/)):

```bash
claude mcp add --transport http vimplement-live https://vimplement-tools.pages.dev/api/mcp
```

Cursor / Claude Desktop `mcp.json`: `{"mcpServers": {"vimplement-live": {"url": "https://vimplement-tools.pages.dev/api/mcp"}}}`

For direct pay-per-call bulk JSON on Base Mainnet USDC (`eip155:8453`, **15 endpoints**, `$0.005–$0.01/call`, zero accounts or API keys): [`/api/x402/markets`](https://vimplement-tools.pages.dev/api/x402/markets) (`$0.005`, up to 60 markets) — see [x402 Docs](https://vimplement-tools.pages.dev/x402/), [OpenAPI 3.0.3 Spec](https://vimplement-tools.pages.dev/api/x402/openapi.json), and [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402).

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
- Done-For-You 48-Hour n8n / Slack / CRM Automation Packages (`$499–$1,499`): [vimplement-tools.pages.dev/automation-packages](https://vimplement-tools.pages.dev/automation-packages/)
- Zero-Auth 15-tool Remote MCP Quickstart & 22-tool hosted MCP toolkit (`v1.24.0` on Official MCP Registry & Glama): [vimplement-tools.pages.dev/mcp-server](https://vimplement-tools.pages.dev/mcp-server/) · [github.com/bergvictor/vimplement-mcp-toolkit](https://github.com/bergvictor/vimplement-mcp-toolkit)

## License

[MIT](LICENSE)
