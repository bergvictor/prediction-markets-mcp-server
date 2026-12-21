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

- Live browser checker: [vimplement-tools.pages.dev/prediction-markets](https://vimplement-tools.pages.dev/prediction-markets/)
- Guide — Kalshi vs Polymarket arbitrage & spread scanner API (Python): [vimplement-tools.pages.dev/guides/kalshi-polymarket-arbitrage-api-python](https://vimplement-tools.pages.dev/guides/kalshi-polymarket-arbitrage-api-python/)
- Hosted Apify API ($4/1k PPE, scheduling, webhooks, datasets): [apify.com/vimplement/kalshi-polymarket-prediction-markets-api](https://apify.com/vimplement/kalshi-polymarket-prediction-markets-api)
- Done-for-you 48h async pipeline setup ($299 flat): [vimplement-tools.pages.dev/dfy-setup/?preset=kalshi](https://vimplement-tools.pages.dev/dfy-setup/?preset=kalshi)
- Full 22-tool hosted MCP toolkit: [github.com/bergvictor/vimplement-mcp-toolkit](https://github.com/bergvictor/vimplement-mcp-toolkit)

## License

[MIT](LICENSE)
