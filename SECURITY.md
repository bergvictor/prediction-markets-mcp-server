# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

This server only performs read-only HTTP GET requests to official public Kalshi (`api.elections.kalshi.com`) and Polymarket (`gamma-api.polymarket.com`) market data endpoints. It requires no authentication secrets, API keys, or wallet credentials and performs no trade execution. Market identifiers and slugs are strictly validated against an allowlist pattern before constructing request URLs.

If you discover a security vulnerability, please email victor.berg@vimplement.com with reproduction details instead of opening a public issue. Reports are acknowledged within 48 hours.
