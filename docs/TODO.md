# TODO

## Switch soylent.ca stock counts to the Rebuy feed

**Status:** implemented 2026-12-22 in `lib/rebuy.py`. The feed
also listed sold-out products (12 products, 21 variants), so its coverage is
wider than described below.

The page-scrape approach for soylent.ca inventory counts is **deprecated**.
`_parse_page_qty()` in `lib/soylent_checker.py` (the `gsf_conversion_data` /
`inventoryQty` scrape) now returns `None` for every product because the store's
current theme no longer embeds a per-variant quantity in the product page HTML,
so the dashboard, SMS qty, and stock-threshold auto-unsubscribe all lost their
number.

**New source: the Rebuy feed** (Rebuy is an app installed on the store, so its
public feed carries the real per-variant inventory).

- Endpoint: `https://rebuyengine.com/api/v1/products/top_sellers?key=<KEY>&limit=50`
- Key: read from the store's own script,
  `https://cdn.rebuyengine.com/onsite/js/rebuy.js?shop=soylent-ca-prod.myshopify.com`
  (JSON field `"api_key"`). Re-read it from there if a hardcoded key stops working.
- Response: `data[].variants[].{id, inventory_quantity, inventory_policy}`. Match
  `inventory_quantity` onto our variant keys by Shopify variant id.

Integration requirements:

- **soylent.ca availability stays the source of truth** for in/out-of-stock;
  Rebuy supplies only the numeric count. If a variant is absent from the feed or
  the fetch fails, leave the count blank and still emit alerts. Do NOT treat
  "absent from feed" as out of stock.
- The feed is a "top sellers" ranking and currently returns only the ~12
  products that have an available variant; coverage is not guaranteed.
- Ignore counts `<= 0` for bundles and gift cards (they report available with
  zero/negative inventory).
- Observed freshness lag ~8 min behind Shopify, fine for the check cadence.
- Restores: dashboard unit counts, qty in SMS alerts, and the `>` threshold
  auto-unsubscribe in `lib/notifications.py`.

## Wallpaper engine regression harness in CI

The Node harness that caught the double-engine flashing bug and locks in
the vacancy-pool/reduced-motion behavior lives outside the repo (Claude
session scratchpad) and CI only runs pytest — the wallpaper engine has
zero regression coverage. It's a single dependency-free Node script
(stubs DOM/canvas, loads the vendored anime.js, exercises
init/draw/tick/tween/set/destroy + double-init ownership + reduced
motion + vacancy-pool equilibrium). Move it to `tests/wallpaper_harness.js`
and add a `node tests/wallpaper_harness.js` step to the `test` job in
`.github/workflows/deploy.yml`. No build step, honors CLAUDE.md rules.

## External monitoring on /health/checkers

The checker failure mode is silent: the site stays up while stock alerts
quietly stop (`last_checked` freezes, readiness 503s — but nobody is
watching). The 2026-07-04 WAF wobble was only noticed because someone
happened to be watching a deploy. Point a free uptime monitor
(healthchecks.io / UptimeRobot) at `https://soylent.dev/health/checkers`
every ~5 min, alerting on non-200. Needs a service choice + account.

## Automated backups of /app/data

README says to back up `state.json`, `users.json`, `history.json`
"regularly" — if that isn't automated on the VPS yet, a dead disk loses
every subscriber. Nightly cron on the VPS (restic/rclone to object
storage, or even scp to another box) + a documented restore test.
Exclude `wafer-cache/` (WAF tokens, not data — see item below).

## Clamp wallpaper settings loaded from localStorage

`loadSettings()` in `templates/base.html` only validates age, not
ranges. Hand-edited `wallpaper_settings` (e.g. `cycleInterval: 1`,
`spacing: 1`) becomes `setInterval(tick, 1)` or a ~100k-bottle grid —
self-DoS of the user's own tab only, but trivial to prevent: clamp each
value to its slider's min/max on load, and/or floor `cycleInterval`
(>=100ms) and `spacing` (>=20px) in the engine's `set()`.

## Document the Alpine auto-init footgun in CLAUDE.md

One line in the Frontend Work section: Alpine v3 auto-calls a
component's `init()` method — never also add `x-init="init()"` (caused
the 2026-07-04 double-wallpaper-engine flashing bug). Currently only
documented in a base.html comment.

## Persist wafer solver-cookie cache across container restarts

**Status:** proposed — likely helps, not guaranteed to fix (see caveat).

**Problem.** Every deploy restarts the container, and all wafer state is
in-memory. Observed 2026-07-04 right after a deploy: Amazon pass 1
succeeded (13:00), pass 2 failed on all 5 ASINs (newest `last_checked`
frozen for ~50 min), pass 3 recovered via fingerprint rotation. The
`/health/checkers` threshold (3x interval = 60 min) absorbed it, but a
slightly longer wobble would flip the readiness probe to 503 and delay
stock alerts by an hour+.

**Caveat — read before implementing.** Per wafer docs
(`~/code/wafer/llms.txt`, "Cookie cache" section): `cache_dir` persists
**solver cookies only** (browser-solved WAF challenges + inline solvers
— ACW, Amazon CAPTCHA, TMD). Normal `Set-Cookie` jars stay in-memory *by
design* (WAFs bind cookies to TLS fingerprints) and are lost on every
session rebuild even without a restart. So this change only helps to the
extent the Amazon checker's clearances come from wafer's **inline**
Amazon-CAPTCHA solver (we do not install the `[browser]` extra). If prod
verification shows no improvement, don't keep chasing this — fall back to
the alternatives below.

**Implementation.**

1. `lib/http_client.py` (~line 43): `HttpClient.__init__` currently
   hardcodes `cache_dir=None`. Add a `cache_dir: str | None = None`
   passthrough param. Use an absolute path (wafer resolves relative
   paths against CWD).
2. `lib/config.py`: read a new `WAFER_CACHE_DIR` env var (default `None`
   = today's in-memory behavior). Create the directory if set (the
   volume starts empty; wafer chmods its own dirs 0o700 — cookie files
   hold WAF-clearance tokens, keep them out of git/backups dumps).
3. Both compose files: set `WAFER_CACHE_DIR: /app/data/wafer-cache` in
   the existing `x-data-env` anchor (same pattern as `STATE_FILE`).
4. `lib/amazon_checker.py`: pass `cache_dir=config.WAFER_CACHE_DIR` into
   its `HttpClient(...)`. Leave the soylent checker alone (unprotected
   Shopify JSON endpoint; nothing to persist).
5. Concurrency is fine as-is: wafer's cache is thread-safe within one
   process (per-domain locks, atomic writes); we run a single process.
   Do NOT share the dir across multiple processes.
6. Docs: add `WAFER_CACHE_DIR` to the env-var list in README's
   Deployment section; note the new `/app/data/wafer-cache` dir next to
   the data-files backup note (exclude it from backups — tokens, not
   data).
7. Tests: config test for the env-var default/override; extend the
   `HttpClient` param-passthrough coverage in
   `tests/test_checker_integration.py` if it asserts constructor args.

**Verify (prod only — local runs can't reproduce; residential IPs don't
get challenged, see CLAUDE.md).** Deploy, then `docker compose restart`
on the VPS and watch `/health/checkers` across the next two Amazon
cycles (~40 min): `last_checked` should advance every ~20 min with no
frozen pass. Also confirm `/app/data/wafer-cache/` gains cookie files
after a pass that hit a challenge.

**Alternatives if this doesn't fix the wobble:** widen the Amazon
interval (fewer, gentler crawls), raise `max_rotations` / grow the
`fingerprint_pool` (burns more identities — wafer docs warn this can
worsen IP reputation; last resort), or accept the wobble and rely on the
60-min health threshold + external monitoring.
