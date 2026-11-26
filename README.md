# Nifty BTST Ratio Backspread

Live NIFTY weekly-options strategy, trading through Jainam Broking
(Symphony XTS Connect API). A 2:1 long/short ratio backspread entered
once a day and held overnight (Buy Today, Sell Tomorrow — hence
"BTST"). Trading live in production since 2026-10-28.

## Strategy summary

- **VIX filter (checked once, at 15:20)**: skip the entire day if
  India VIX falls in `[VIX_SKIP_LOW, VIX_SKIP_HIGH]` inclusive
  (`config.py`, currently `[17, 19]`).
- **Direction signal**: the NIFTY **futures** contract's 09:15 candle
  open vs its 15:19 candle close. Close > open → GREEN (call side);
  close < open → RED (put side); exactly equal → FLAT, no trade.
- **Strike selection**: ATM is snapped from a **synthetic future
  price** (put-call parity: `K + CE − PE`, where `K` is the strike
  nearest spot and CE/PE are their own 15:19 closes at that strike) —
  not raw spot (`strategy/strikes.py:synthetic_future_price`, user
  decision 2026-11-02). OTM leg is ATM ± `OTM_OFFSET_POINTS` (300),
  snapped to the live strike grid, on the same option-type side as the
  direction signal.
- **Structure**: BUY `LONG_LEG_LOTS_PER_UNIT` (2) lots ATM, SELL
  `SHORT_LEG_LOTS_PER_UNIT` (1) lot OTM, scaled by
  `POSITION_SIZE_MULTIPLIER` — this has been tuned live several times
  (see the history note in `config.py`); confirm the current value
  there before assuming a size.
- **Expiry**: nearest weekly Tuesday on/after entry
  (`config.WEEKLY_EXPIRY_WEEKDAY`); rolls a full week forward if today
  *is* expiry day itself (a position entered today must survive
  overnight), and shifts for any date in `config.MARKET_HOLIDAYS` (a
  manually maintained list — there is no live NSE holiday calendar;
  a missing holiday surfaces as a crashed entry, not a silent wrong
  date).
- **Exit**: unconditional square-off the next trading day at 09:18 IST
  — no stop loss, no profit target, no P&L check anywhere in this
  strategy. Do not add one implicitly.
- **Execution sequencing**: entry BUYs the long leg first, then SELLs
  the short (a failure partway through never leaves a naked short);
  exit BUYs the short back first, then SELLs the long.
- **Cron** (Asia/Kolkata, matches the system timezone): entry Tue–Fri
  15:20, exit Mon,Wed–Fri 09:18. Monday has **no entry** (a deliberate
  strategy rule, not a self-guard in the scripts themselves — it only
  lives in cron's day-of-week field) and Tuesday has **no exit**,
  since Monday never enters anything for Tuesday to close. See the
  crontab's own comments next to these two lines for the full
  reasoning.

## Project layout

| Path | Purpose |
|---|---|
| `config.py` | Every tunable constant (VIX band, OTM offset, lot ratio/multiplier, expiry weekday, entry/exit time, market holidays). |
| `strategy/vix_filter.py` | `should_skip_day(vix_value)`. |
| `strategy/direction.py` | `determine_direction(close_1519, open_0915)` → GREEN/RED/FLAT. |
| `strategy/strikes.py` | `synthetic_future_price`, `calculate_atm_strike`, `calculate_otm_strike`, `snap_to_strike`. |
| `strategy/expiry.py` | `compute_entry_expiry` — nearest weekly expiry, same-day rollover, holiday shift. |
| `strategy/plan.py` | `build_entry_plan` — assembles the leg plan (roles, strikes, lots, quantities). |
| `jainam/broker/xts_client.py` | REST client for Jainam/XTS: market data, VIX, candles, instrument resolution, Interactive orders/positions. Handles session-invalid errors with re-login + retry, coordinated through the shared session cache below. |
| `jainam/broker/order_exec.py` | Order placement with fill tracking: escalating limit prices, market fallback, never double-sends. |
| `jainam/entry_signal.py` | `compute_entry_signal` — wires VIX → direction → synthetic ATM/OTM → leg plan into one call. |
| `jainam/scripts/live_entry.py` | 15:20 entry. Places real orders. Refuses unless `JAINAM_LIVE=true`. |
| `jainam/scripts/live_exit.py` | 09:18 exit. Places real orders; archives the closed trade and regenerates the PnL sheet. |
| `jainam/scripts/dry_run_entry.py`, `dry_run_exit.py` | Same signal logic against real market data, no orders placed. |
| `position_store.py` | `positions.json` — current position only (gitignored, local run state). |
| `results/trade_history.py` | `results/trade_history.json` — permanent append-only ledger of every closed trade (tracked in git). |
| `results/build_pnl.py` | Regenerates the Gross P&L Google Sheet from trade history and pushes it to Drive via `rclone`. |
| `notify.py` | Best-effort Telegram alerts for entry/exit outcomes (order confirmation only — no P&L in the message). |
| `tests/` | Unit tests for everything above; `.venv/bin/python -m pytest -v`. |

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp jainam/.env.example jainam/.env   # fill in real Jainam/Telegram values
.venv/bin/python -m pytest -v
```

`jainam/.env` is gitignored — never commit it. Key variables (see
`jainam/.env.example` for the full annotated list):

- `JAINAM_BASE_URL`, `JAINAM_MARKET_API_KEY/SECRET`,
  `JAINAM_INTERACTIVE_API_KEY/SECRET` — from Jainam's own API
  dashboard, not Symphony's dev sandbox.
- `JAINAM_CLIENT_ID` / `JAINAM_LOGIN_ID` — the trading account and
  this project's own API login under it. The account is shared with
  other logins (see below), so exit cross-checks a position against
  only this login's own trades, not the whole client ID.
- `JAINAM_LIVE` — must be `"true"` for either live script to place a
  real order; defaults to off.
- `JAINAM_SESSION_FILE` — see "Shared Jainam session" below.
- `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` — see `.env.example` for
  how to pull a chat ID via `getUpdates`.

## Running

```
.venv/bin/python jainam/scripts/dry_run_entry.py   # read-only, real data, no orders
.venv/bin/python jainam/scripts/dry_run_exit.py
.venv/bin/python jainam/scripts/live_entry.py      # places real orders (JAINAM_LIVE=true required)
.venv/bin/python jainam/scripts/live_exit.py
```

Scheduled via cron, not left running — see "Strategy summary" above
for the exact schedule.

## Shared Jainam login session

This API key/account is shared with two other live strategies on this
box (`nifty-option-weekly-credit`, `nifty-strangle-options`). XTS
allows only one live token per key, so an uncoordinated login from any
one project silently invalidates the others' sessions. Fix: every
project reads/writes the same cache file (`JAINAM_SESSION_FILE`,
default `/root/shared_jainam/.jainam_session.json`) under a file lock
via `/root/shared_jainam/session_cache.py`, so at most one real login
happens account-wide at a time. `xts_client.py`'s `from_env()` and its
retry paths go through this module — see `tests/test_xts_client_session_cache.py`
and that module's own docstring for the full mechanics, including
which XTS error codes (`e-session-0005/0006/0007`) trigger a re-login.

## PnL tracking

Every closed trade is archived to `results/trade_history.json`
(permanent, tracked in git) with its Gross P&L (no charges API exists
for Jainam in this codebase, so Net P&L isn't tracked). `live_exit.py`
then regenerates `results/build_pnl.py`'s 2-sheet workbook (Total PnL
dashboard + Trade Log) and pushes it to the same Google Drive folder
(`gdrive:Strategy PnL/`) the other projects on this box use. The sheet
filters out any trade entered before `build_pnl.py`'s `TRACK_SINCE`
constant, so a past position-size change doesn't distort the running
Gross P&L/Win Rate/Profit Factor figures — bump that constant forward
if sizing changes again and the old trades should no longer count.

## Known gaps / open items

- **No stop loss, anywhere, by design.** Confirmed in `strategy/plan.py`
  and the exit logic. Do not add one implicitly.
- **`MARKET_HOLIDAYS` is manually maintained**, not a live exchange
  calendar. A missing holiday surfaces as a crashed 15:20 entry (an
  expiry date that doesn't actually exist on the exchange), which is
  the signal to add it, not a bug in the expiry logic itself.
- **`get_open_nifty_option_positions()`** in `xts_client.py` is
  currently broken (missing `clientID` param, and mis-parses the
  response shape) — not on the critical path for either live script,
  but don't rely on it without fixing it first.
- **Manual trades on the shared account** happen from time to time
  (other logins, or the user trading directly). When that touches this
  strategy's own position, `positions.json` needs reconciling by hand
  against the broker's real order book (filtered to this project's own
  login/tag) before the next scheduled exit runs against it.
- **Position sizing multiplier** has changed several times in
  production — always confirm with the user before changing it, and
  update the history note in `config.py` when you do.
