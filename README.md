# SSi MCP Server

A thin, secure MCP (Model Context Protocol) adapter that exposes three
existing SSi REST APIs as MCP tools, per the SSi MCP Server HLD (v3.0).

This server performs **no analytics or business logic** of its own. It
validates input, calls the existing SSi REST APIs, and translates the
results into MCP-compliant tool responses. All sentiment/price calculation
continues to live in the SSi platform.

## Tools published

| MCP Tool | Existing REST Endpoint | Purpose |
| --- | --- | --- |
| `get_daily_graphs` | `GET /daily-graphs` | Daily sentiment/buzz data and alerts. Args: `date`, optional `tickers`. |
| `get_daily_graphs_60_90_days` | `GET /daily-graphs-60-90-days` | 60- or 90-day historical sentiment. Args: `period`, optional `tickers`. |
| `get_stock_price` | `GET /daily-graphs-stockprice` | Historical daily OHLCV prices. Args: `start_date`, `end_date`, optional `tickers`. |
| `list_available_tickers` | both of the above | The tickers SSi covers (`sentiment_tickers`, `price_tickers`), so assistants can map sector questions to tickers. |

### Ticker filtering

The SSi REST APIs return every tracked stock (~110) on every call and ignore
their `ticker` parameter. The MCP server therefore filters the response
itself (`app/services/ticker_filter.py`):

- **`tickers` given** (e.g. `["NVDA", "AMD"]`): only those stocks are kept in
  every section, including alerts. The response adds `tickers_requested`, and
  `tickers_not_found` + `available_tickers` when a symbol isn't covered.
  Values are never changed.
- **`tickers` omitted**: the downstream response is returned unchanged.

The `/chatgpt` bridge accepts `tickers` as a list or comma-separated string,
and still accepts the older single `ticker` argument.

## Project layout

```
ssi-mcp-server/
├── app/
│   ├── main.py                  # Entry point (chooses stdio vs HTTP transport)
│   ├── server.py                # FastMCP server construction + tool registration
│   ├── config/
│   │   ├── settings.py          # Environment-driven configuration (pydantic-settings)
│   │   ├── startup.py           # Fail-fast deployment configuration checks
│   │   └── constants.py         # Endpoint paths, validation rules, tool names
│   ├── tools/                   # One MCP tool per file
│   ├── services/
│   │   ├── api_client.py        # Async HTTP client for the downstream SSi REST APIs
│   │   ├── auth.py               # Client (inbound) and downstream (outbound) auth
│   │   └── response_formatter.py # Parses downstream JSON into typed response models
│   ├── validators/               # Ticker / date / per-tool request validation
│   ├── models/                   # Pydantic request + response models
│   ├── utils/                    # Exceptions, structured logging, small helpers
│   └── middleware/
│       ├── authentication.py     # Bearer-token ASGI middleware (HTTP transport only)
│       └── error_handler.py      # Per-tool logging + exception normalization
├── tests/
├── .github/workflows/ci.yml      # pytest + Docker build smoke test
├── Dockerfile                    # Production image (streamable-http on :8080)
├── docker-compose.yml            # Local HTTP smoke test
├── .env.example                  # Config template (copy to .env, git-ignored)
├── requirements.txt              # Production/runtime dependencies
├── requirements-dev.txt          # pytest, respx, etc.
├── run.py
└── README.md
```

## Setup

Requires **Python 3.12+** (see `.python-version`, Dockerfile, and CI).

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in the values
```

Set the required environment variables (see `.env.example` for the full
list and defaults):

| Variable | Required | Description |
| --- | --- | --- |
| `SSI_API_BASE_URL` | No (defaults to the SSi production host) | Base URL of the existing SSi REST API. |
| `SSI_API_KEY` | Yes | Downstream service credential sent to the SSi REST API. |
| `MCP_AUTH_TOKEN` | Yes (HTTP transport) | Bearer token MCP clients must present. |
| `REQUIRE_CLIENT_AUTH` | No (default `true`) | Set `false` to disable auth for local stdio dev. |
| `TRANSPORT` | No (default `stdio`) | `stdio` or `streamable-http`. |
| `HOST` / `PORT` | No | Bind address for `streamable-http`. |
| `LOG_LEVEL` | No (default `INFO`) | Standard Python log level name. |
| `ENVIRONMENT` | No (default `development`) | `development` \| `staging` \| `production`. |

Secrets are never hard-coded; see `app/config/settings.py`.

## Running

**Local development (stdio)** — the mode an MCP client typically spawns as a
subprocess:

```bash
python run.py
```

**Deployed / HTTP** — "a publicly reachable HTTPS MCP endpoint" per the
HLD's ChatGPT Integration section (put a reverse proxy / TLS terminator in
front of this in production):

```bash
TRANSPORT=streamable-http python run.py
```

The MCP endpoint is served at `/mcp`. A plain REST bridge for ChatGPT
Custom Actions (which cannot speak the MCP wire protocol) is served at
`POST /chatgpt`, behind the same bearer-token auth. A health check for load
balancers / orchestrators is served at `/health` (unauthenticated).

## Authentication

- **Client → this server**: bearer token, checked in
  `app/middleware/authentication.py` for the HTTP transport (stdio is
  invoked by a locally trusted process and is not authenticated the same
  way). The HLD leaves the client-auth mechanism as an open decision
  ("Bearer token or OAuth"); this implementation ships the bearer-token
  option and isolates it so OAuth can be swapped in later without touching
  tool or transport code.
- **This server → SSi REST API**: internal API key / service credential,
  attached in `app/services/auth.py`.

## Error handling

Tool functions raise typed exceptions from `app/utils/exceptions.py`
(`ValidationError`, `AuthenticationError`, `DownstreamAPIError`,
`DownstreamTimeoutError`, `DownstreamUnavailableError`). The MCP SDK
converts any exception raised out of a tool into a `CallToolResult(isError=
True, ...)` automatically; `app/middleware/error_handler.py` adds structured
logging around every call and ensures unexpected bugs never leak internal
details to the client. See the comments in `app/utils/exceptions.py` for the
exact text shape a client receives on failure.

## Deployment

The production image runs **streamable-http** on port **8080**, exposes
`/health` for probes, and expects secrets via environment variables (never
baked into the image).

### Docker

Build and run locally (set real credentials via `-e` or an env file):

```bash
docker build -t ssi-mcp-server .
docker run --rm -p 8080:8080 \
  -e SSI_API_KEY='…' \
  -e MCP_AUTH_TOKEN='…' \
  -e ENVIRONMENT=production \
  ssi-mcp-server
```

Or use Compose after copying and filling `.env`:

```bash
cp .env.example .env
docker compose up --build
```

### Production checklist

| Item | Notes |
| --- | --- |
| `TRANSPORT=streamable-http` | Default in the Docker image; required for remote MCP / ChatGPT. |
| `SSI_API_KEY` | Required when `ENVIRONMENT` is `staging` or `production`. |
| `MCP_AUTH_TOKEN` | Required when client auth is enabled (default) on HTTP transport. |
| TLS termination | Terminate HTTPS at a reverse proxy / load balancer in front of the container. |
| Health checks | Point probes at `GET /health` (no auth). |
| MCP clients | Connect to `https://<host>/mcp` with `Authorization: Bearer <MCP_AUTH_TOKEN>`. |
| ChatGPT Custom Actions | `POST https://<host>/chatgpt` with the same bearer token. |

On startup, `app/config/startup.py` validates required secrets and exits
with a non-zero status if configuration is invalid (so orchestrators can
surface misconfiguration early).

### Render (shared, always-on test endpoint)

`render.yaml` is a Render Blueprint for this branch: in the Render dashboard
choose **New → Blueprint**, select this repository, and apply. Render builds
with `pip install -r requirements.txt`, starts `python run.py`, injects
`PORT`, and checks `/health`. Connectors then use
`https://<service>.onrender.com/mcp` (no auth, as with ngrok).

The free plan sleeps after ~15 minutes without traffic; the first request
afterwards waits ~30–60 s while it wakes, which some connectors treat as a
failure. Use a paid instance type if it must answer instantly.

### ngrok (quick public test endpoint)

Expose a locally running server over HTTPS without any cloud setup. The URL
is only live while this machine, the server and ngrok are running.

```bash
# 1. Configure .env (copy from .env.example): TRANSPORT=streamable-http, PORT=8080.
#    Set REQUIRE_CLIENT_AUTH=true + MCP_AUTH_TOKEN for clients that can send a
#    bearer token; claude.ai / ChatGPT custom connectors need it false (no auth).
python run.py

# 2. In another terminal (needs a one-time `ngrok config add-authtoken ...`):
ngrok http 8080
```

Use the `https://<name>.ngrok-free.dev` URL that ngrok prints:

| Client | Setting |
| --- | --- |
| Claude custom connector | URL `https://<name>.ngrok-free.dev/mcp`, no auth |
| ChatGPT developer-mode connector / plugin | URL `https://<name>.ngrok-free.dev/mcp`, no auth |
| ChatGPT Custom GPT Action | Schema `docs/chatgpt-action-openapi.yaml` (update `servers.url`) |

ngrok's inspector at `http://localhost:4040` shows every request body, i.e.
exactly which tool and `tickers` an assistant sent.

### CI

GitHub Actions (`.github/workflows/ci.yml`) runs `pytest` on Python 3.12 and
builds the Docker image with a container health smoke test.

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

- `tests/test_validation.py` — ticker/date/request validators.
- `tests/test_api_client.py` — downstream HTTP client (success, retries,
  4xx/5xx mapping, timeouts), using `respx` to mock `httpx`.
- `tests/test_daily_graphs.py`, `tests/test_stock_price.py` — end-to-end
  tool tests via `mcp.call_tool(...)`, verifying both the `structuredContent`
  shape and error propagation.

## Notes on the MCP SDK version

This project pins `mcp==1.12.4`. `structuredContent` (used in every tool
response) requires `mcp>=1.10` — earlier 1.9.x builds do not include a
`structuredContent` field on `CallToolResult` at all. Tool functions return
typed Pydantic response models (not bare `dict`s) because FastMCP infers the
`structuredContent` shape from the function's return-type annotation: a
`BaseModel` subclass is used directly (flat structuredContent, matching the
HLD's worked example), whereas a bare `dict` return type gets silently
wrapped as `{"result": {...}}`.

## Out of scope (per the HLD)

Changes to SSi analytics or business rules, database changes, new
market-data calculations, trading/order-execution logic, and client-specific
UI design are explicitly out of scope for this server.
