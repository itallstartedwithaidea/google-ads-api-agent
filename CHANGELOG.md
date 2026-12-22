# Changelog

## v2.2.1 — 2026-12-21 (Claude 5.6)

### Changed
- Default model is `claude-opus-5-6`; Creative Innovate and the key check in `validate.py` use `claude-sonnet-5-6`. Prices per token are the same as 5.5.
- Claude Opus 5.6 needs 30-day data retention on your Anthropic account. If yours has zero data retention, use `claude-opus-5-5`.

## v2.2.0 — 2026-12-10 (Works with the current Google Ads API)

Most of the Google Ads tools were built for API versions Google has since removed. Every tool now
runs against the newest version the installed `google-ads` package supports.

### Fixed
- **Retired API versions** — 22 tools asked for v18, v19 or v22 and failed at once. They no longer name a version.
- **Campaign Creator, Ad Schedule Manager, Bidding Strategy Manager** — a stray line stopped all three from loading.
- **Date ranges** — `LAST_90_DAYS`, `THIS_QUARTER`, `THIS_YEAR` and similar names are not valid in GAQL. The tools turn them into dates, and also take `YYYY-MM-DD,YYYY-MM-DD`.
- **Campaign status changes by name** — a partial name changed the first campaign that matched. Now it needs an exact name or a single match, and otherwise lists the matches.
- **Paging** — GAQL has no `OFFSET`, so the paged viewers failed on every call.
- **Tool list** — 11 tools offered Claude actions or parameters the code does not have, or left out ones it needs. All four recommendation actions were affected.
- **Auction insights, change history, experiments, conversion totals, PMax reports, Demand Gen ads** — rewritten for the current tables and fields.
- **New campaigns** — use unshared budgets, the new start and end time fields, and the EU political advertising statement Google now requires. The statement defaults to "does not contain"; change it in the code if that is wrong for you.
- **Bid strategy changes** — name the exact field being changed, as the API requires.
- **Agent loop** — handles refusals and cut-off replies without breaking the conversation.

### Changed
- Default model is `claude-opus-5-5`; Creative Innovate uses `claude-sonnet-5-5`.
- Video generation uses Gemini Omni Flash. Google shut down the Veo preview models on October 22, 2026.
- Image generation uses the current Nano Banana models.
- `GOOGLE_AI_API_KEY`, the name in `.env.example`, now works for the Gemini tool.
- `validate.py` no longer prints parts of your keys.
- The Google asset performance label (BEST, GOOD, LOW) is gone from the API. PMax reports now give clicks, cost and conversions per asset.

### Added
- `remove_label` in the Label Manager.
- 177 tests that run every Google Ads tool against Google's own definitions, offline.

### Known limits
- Auction insights need a developer token Google has approved for that data.
- Sub-agents called through `SubAgent.execute_task()` answer from their prompts. Their own action files are not offered to them as tools yet.
- `create_asset_group` makes an empty group. Google rejects that for campaigns that are not retail.

## v2.1.0 — 2026-03-05 (Comprehensive Wiki + Capability Documentation)

### Wiki (15 pages)
- **Home** — Navigation hub with full capability comparison (Repo vs MCP vs Buddy)
- **Quick Start** — Install, configure, run in 5 minutes
- **Credentials Setup** — Google Ads, Anthropic, Cloudinary, SearchAPI, Gemini
- **Architecture Overview** — System design, data flow, ReAct loop, CEP protocol
- **Buddy Architecture** — Cloudflare production: Durable Objects, Agents SDK, D1, R2, Vectorize
- **Tool Reference** — All 21 tools overview with parameters
- **Read Tools** — All 47 GAQL query types documented
- **Write Tools** — All 62 mutation operations with CEP safety
- **AI Tools** — Web search, keyword research, URL scanning, PageSpeed, creative builder
- **Sub-Agents** — 6 specialists: Simba, Nemo, Elsa, Aladdin, Moana, Baymax
- **GAQL Query Reference** — Full SQL for all 47 queries
- **Mutation Reference** — Detailed parameter tables for all 62 writes
- **Security** — CORS, rate limiting, AES-256-GCM encryption, CEP protocol, SSRF, XSS
- **API Endpoints** — Python REST API + Cloudflare Pages Functions reference
- **Troubleshooting** — Common issues, debugging tips, getting help

### Documentation Updates
- Updated `BUDDY_ARCHITECTURE.md` with accurate tool count (21 tools, 47 reads, 62 writes)
- Added complete tool inventory table replacing abbreviated 22-tool list
- Updated Python-to-Buddy mapping table with Merchant Center, URL scanning, PageSpeed, creative builder
- Fixed GAQL query count from "65" to accurate "47"
- Fixed write operations count from "35+" to accurate "62"

### Capability Audit Results
Full audit confirmed Buddy production system covers all 23 MCP tools plus:
- 24 additional GAQL read queries
- 51 additional write operations
- 12 AI-powered tools (search, keywords, URL scan, PageSpeed, creative, planning, export)
- Semantic memory (Vectorize)
- Real-time WebSocket (Agents SDK)
- Credit billing (D1 + Stripe)
- Encrypted BYOK storage (AES-256-GCM)
- Merchant Center integration (5 operations)
- Automated monitoring (daily health, weekly reports, outcome tracking)

## v2.0.0 — 2026-03-05 (Buddy Security Hardening Release)

### Security Fixes
- **CORS hardening**: Server no longer uses wildcard `*` origins. Defaults to localhost; configure via `ALLOWED_ORIGINS` env var
- **Rate limiting**: Built-in IP-based rate limiter (30 req/min default, configurable via `RATE_LIMIT_MAX`)
- **Error message sanitization**: Server returns generic errors to clients, logs full details internally
- **Input validation**: GAQL period values whitelisted to prevent injection
- **Write safety protocol**: All mutations require explicit user confirmation (CEP Protocol)

### New Files
- `LICENSE` — MIT license (previously missing)
- `SECURITY.md` — Security policy, vulnerability reporting, best practices
- `CONTRIBUTING.md` — Contributor guide with priority areas and code style
- `.env.example` — Environment variable template with placeholders
- `.gitignore` — Comprehensive ignore rules for Python projects
- `pyproject.toml` — Modern Python packaging configuration
- `setup.py` — PyPI-compatible package setup
- `CHANGELOG.md` — This file
- `docs/BUDDY_ARCHITECTURE.md` — Cloudflare Buddy agent architecture reference

### Improvements
- Updated `deploy/server.py` with security middleware
- Added `ALLOWED_ORIGINS` environment variable support
- Added rate limiting middleware
- Package now installable via `pip install google-ads-agent`
- CLI entry point: `gads-agent` command
- Version bumped to 2.0.0

### Architecture Documentation
- Added Buddy (Cloudflare) architecture reference showing the production deployment
- Documents the full Cloudflare stack: Workers, Durable Objects, D1, KV, R2, Vectorize
- Includes ReAct loop, semantic memory, monitoring, and billing system details
- Serves as a reference for contributors building the equivalent in Python

## v1.0.0 — 2026-02-10 (Initial Release)

- 28 custom Google Ads API actions
- 6 specialized sub-agents (Reporting, Research, Optimization, Shopping, Creative, Creative Innovate)
- Programmatic deployment via Anthropic API (Path A)
- Agent platform deployment guide (Path B)
- FastAPI REST server with session management
- Docker support
- Interactive CLI
