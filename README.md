# Soylent Stock Tracker

Stock tracker for Soylent products on soylent.ca and Amazon.ca. Sends SMS notifications via Twilio when products come back in stock.

## Tech Stack

Python 3.14, uv, FastAPI, Jinja2, HTMX + Alpine.js, wafer-py, Twilio SMS, JSON files for state, Docker Compose for deployment.

## Project Structure

```
app.py                      FastAPI web app (routes)
lib/
  auth.py                    sessions, CSRF, OTP, rate limiting
  products.py                product grouping + sort logic
  config.py                  centralized config + env var overrides
  http_client.py             wafer-py HTTP client wrapper
  notifications.py           Twilio SMS sending + stock alert formatting
  state.py                   state.json read/write with file locking
  users.py                   users.json management
  soylent_checker.py         Shopify stock checker (soylent.ca)
  rebuy.py                   soylent.ca stock counts (Rebuy feed)
  amazon_checker.py          Amazon.ca stock checker
  scheduler.py               background checker scheduler
  registry.py                product classification + display names
  products.json              product registry (manual overrides)
  history.py                 stock change history
  helpers.py                 shared utilities
  file_lock.py               file-based locking
templates/                   Jinja2 templates
  partials/                  HTMX fragments
static/
  css/style.css              all styles
  js/wallpaper.js            animated bottle wallpaper
  js/otp.js                  OTP input handler
```

## Routes

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Login page |
| POST | `/send-code` | Send SMS verification code |
| POST | `/verify` | Submit verification code |
| GET | `/tracker` | Stock status + subscription toggles |
| GET | `/buy` | Where to buy links |
| POST | `/subscribe` | Toggle product subscription (HTMX) |
| POST | `/toggle-notifications` | Toggle notifications (HTMX) |
| POST | `/logout` | Clear session |
| GET | `/admin` | Admin login page |
| GET | `/admin/dashboard` | Admin dashboard (users, SMS stats, history) |
| POST | `/admin/add-user` | Add user (HTMX) |
| POST | `/admin/remove-user` | Remove user (HTMX) |
| POST | `/admin/rename-user` | Rename user (HTMX) |
| POST | `/admin/test-sms` | Send test SMS to admin |
| POST | `/admin/test-notify` | Send test notification to admin |
| GET | `/health` | Liveness check (static 200) |
| GET | `/health/checkers` | Checker-freshness readiness probe (503 if a checker has stalled) |

## Commands

```bash
uv sync                                                       # install deps
uv run uvicorn app:app --host 0.0.0.0 --port 8745 --reload   # dev server
uv run python -m lib.soylent_checker                          # run shopify checker
uv run python -m lib.amazon_checker                           # run amazon checker
uv run pytest                                                 # run tests
```

Dev login bypass (requires `DEV_MODE=1`): phone `5555555555`, code `5555`.

## Deployment

Docker Compose runs a single container. The web server runs both stock checkers as background threads (soylent every 60s, amazon every 20min). CI/CD via GitHub Actions builds and deploys on push to main.

```bash
docker compose up -d        # start
docker compose logs -f      # follow logs
docker compose pull && docker compose up -d   # update
```

Requires a `.env` with `ADMIN_PHONE`, `TWILIO_ACCOUNT_SID`, `TWILIO_API_KEY`, `TWILIO_API_SECRET`, and `TWILIO_FROM`.

Checker intervals are configurable via env vars: `SOYLENT_CHECK_INTERVAL` (default 60s) and `AMAZON_CHECK_INTERVAL` (default 1200s). Set to 0 to disable. `SOYLENT_FULL_CHECK_INTERVAL` (default 600s) bounds how often the soylent checker bypasses its ETag to re-run product-page waitlist detection and refresh stock counts from the Rebuy feed, which the conditional `products.json` fetch would otherwise skip on a 304.

### How soylent.ca stock is decided

1. `products.json` says whether a product is available.
2. Each available product's page is checked for the email-signup block that replaces the buy button. If it's there, the product shows as "Subscribers Only" and no alert is sent.
3. Unit counts come from the Rebuy feed. They appear on the site and in SMS alerts, and an alert for more than `UNSUB_STOCK_THRESHOLD` units (default 100) unsubscribes the recipient from that product. Counts never decide availability: if one is missing, the alert still goes out and says "quantity unknown".

If a page can't be read, or first shows the signup block on an available product, it is rechecked on the next cycles (up to 3) before waiting for the next full check.

### Security Hardening

**.env permissions** -- restrict access to the secrets file:
```bash
chmod 600 .env
```

**SSH deploy keys** -- if using SSH-based deployment, restrict the deploy key to only the commands it needs. In `~/.ssh/authorized_keys` on your VPS:
```
command="cd /opt/soylent-tracker && docker compose pull && docker compose up -d",no-port-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAA... deploy@ci
```

**Data files** live on a Docker volume mounted at `/app/data`. Back up `state.json`, `users.json`, and `history.json` regularly.
