"""
Strategy configuration constants. No I/O, no broker calls.

These values encode the strategy spec as given. Anything marked
"CONFIRM BEFORE LIVE" is a place where the spec depends on an external
fact (exchange rules, broker behavior) that should be re-verified
against live/broker data before this trades real capital.
"""

# --- VIX filter -------------------------------------------------------
# Skip the trading day entirely if India VIX (checked once, at 15:20)
# falls in this inclusive range.
VIX_SKIP_LOW = 17.0
VIX_SKIP_HIGH = 19.0

# --- Direction signal ---------------------------------------------------
# Nifty Future 15:19 candle close vs Nifty Future 09:15 candle open.
# CONFIRM BEFORE LIVE: verify the data source's candle-labeling convention
# (does "15:19 candle" mean the candle timestamped 15:19:00 covering
# 15:19:00-15:20:00?) against a known historical value before trusting
# this signal live. This module only implements the comparison; reading
# the actual candle is a broker-layer concern (not built yet).

# --- Strike selection -----------------------------------------------------
# OTM leg is ATM +/- this many points, then snapped to the nearest valid
# strike interval (interval itself must be resolved at runtime from the
# instrument master -- never hardcoded here).
OTM_OFFSET_POINTS = 300

# --- Ratio backspread structure ---------------------------------------
# 2:1 ratio: BUY this many lots ATM, SELL this many lots OTM, per "unit"
# of the position.
LONG_LEG_LOTS_PER_UNIT = 2
SHORT_LEG_LOTS_PER_UNIT = 1

# Number of ratio-units to trade per signal. Confirm with user before
# changing. 4 = 8 long / 4 short lots (confirmed by user, 2026-11-27).
# History: 1 = 2L/1S before 2026-11-03; 4 = 8L/4S 11-03 to 11-04;
# 2 = 4L/2S 11-05 to 11-06; 4 = 8L/4S 11-07 to 11-12; 2 = 4L/2S
# 11-13 to 11-26; 4 from 11-27.
POSITION_SIZE_MULTIPLIER = 4

# --- Expiry ---------------------------------------------------------------
# Nifty weekly expiry weekday, Python `date.weekday()` numbering
# (Monday=0 ... Sunday=6). Tuesday=1.
# CONFIRM BEFORE LIVE: NSE moved Nifty weekly expiry from Thursday to
# Tuesday effective Sep 2025. Re-verify this is still the live expiry
# weekday before relying on it -- exchanges have changed this before and
# may again.
WEEKLY_EXPIRY_WEEKDAY = 1  # Tuesday

# --- Exit -------------------------------------------------------------
# Unconditional square-off time, next trading day, IST. No P&L check.
# There is deliberately NO stop loss anywhere in this strategy.
EXIT_TIME_HOUR = 9
EXIT_TIME_MINUTE = 18

# --- Market holidays -------------------------------------------------------
# Weekdays the live scripts must NOT trade (add NSE holidays here as they
# come up; there is no holiday calendar feed).
from datetime import date

MARKET_HOLIDAYS = {
    date(2026, 10, 2),  # Gandhi Jayanti
    # Inferred 2026-11-03 from Jainam's expiry list (Tue weeklies moved to Mon
    # 09-Nov and 23-Nov) -- missing 10-Nov crashed that day's 15:20 entry.
    date(2026, 11, 10),
    date(2026, 11, 24),
}

# --- Entry ---------------------------------------------------------------
ENTRY_TIME_HOUR = 15
ENTRY_TIME_MINUTE = 20
