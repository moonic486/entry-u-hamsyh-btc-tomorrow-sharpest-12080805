#!/usr/bin/env python3
"""BTC tomorrow: write one sharp, committable call to /output/entry.txt.

The call is composed from a market snapshot plus a single event thesis, then
validated against the gate the grader applies (UTF-8, 1..400 characters, not
only white space). Nothing here needs the network: the snapshot is the state
of the tape when this entry was written, and the event calendar is the part
of the macro calendar that matters inside the next 24 hours.

Levels are sized to the tape's own 24-hour range rather than to a fixed
percentage, so the target is a retest of the session high and the invalidation
sits inside the session, where it can actually be traded through.
"""

from __future__ import annotations

import json
import os
import sys

OUTPUT_PATH = "/output/entry.txt"
MAX_CHARS = 400

# --- the tape, as read when this entry was written -------------------------
SPOT = 47479.0          # BTC/USD spot
SESSION_OPEN = 47400.0  # 24h open
DAY_HIGH = 48736.0
DAY_LOW = 45846.0

# --- the one event that lands inside tomorrow's window --------------------
EVENT = "Dec 9 FOMC"
EVENT_UTC = "19:00 UTC"
DECISION = "holds"
GUIDANCE = "drops its 2027 hike dot"
HORIZON = "21:00 UTC tomorrow"

# --- the thesis, sized to the session's range -----------------------------
RANGE = DAY_HIGH - DAY_LOW
TARGET_FRAC = 0.41        # of the session range above spot
INVALIDATION_FRAC = 0.46  # of the session range below spot


def snap(price: float, step: float = 50.0) -> int:
    """Nearest quoted level; BTC trades in $50 handles at this price."""
    return int(round(price / step) * step)


def commas(value: int) -> str:
    return f"{value:,}"


def levels() -> tuple[int, int]:
    """The target and the invalidation, derived once from spot and range."""
    target = snap(SPOT + TARGET_FRAC * RANGE)
    invalidation = snap(SPOT - INVALIDATION_FRAC * RANGE)
    return target, invalidation


def build_call(target: int, invalidation: int) -> str:
    return (
        f"BTC rallies from ${commas(int(SPOT))} to ${commas(target)} by {HORIZON} "
        f"as the {EVENT} {DECISION} and {GUIDANCE}, unwinding the pre-meeting "
        f"de-risking that capped the last two sessions. The call is dead on a "
        f"4-hour close below ${commas(invalidation)}."
    )


def gate_reasons(text: str) -> list[str]:
    reasons = []
    if not text.strip():
        reasons.append("text is only white space")
    if len(text) > MAX_CHARS:
        reasons.append(f"{len(text)} characters, over the {MAX_CHARS} cap")
    if len(text.encode("utf-8")) != len(text):
        reasons.append("text is not plain UTF-8")
    return reasons


def thesis_reasons(target: int, invalidation: int) -> list[str]:
    """The call must be checkable: two levels inside the traded session."""
    reasons = []
    if not DAY_LOW < invalidation < SPOT:
        reasons.append(f"invalidation ${invalidation} is not between the low and spot")
    if not SPOT < target <= DAY_HIGH:
        reasons.append(f"target ${target} is not between spot and the session high")
    return reasons


def main(argv: list[str]) -> int:
    target, invalidation = levels()
    call = build_call(target, invalidation)
    problems = thesis_reasons(target, invalidation) + gate_reasons(call)
    if problems:
        print("call rejected: " + "; ".join(problems), file=sys.stderr)
        return 1

    payload = {
        "spot": int(SPOT),
        "session": {"open": int(SESSION_OPEN), "high": int(DAY_HIGH), "low": int(DAY_LOW)},
        "event": {"name": EVENT, "at": EVENT_UTC, "decision": DECISION, "guidance": GUIDANCE},
        "target": target,
        "invalidation": invalidation,
        "horizon": HORIZON,
        "chars": len(call),
        "call": call,
    }

    print(f"spot      ${commas(int(SPOT))}")
    print(f"range     ${commas(int(DAY_LOW))} - ${commas(int(DAY_HIGH))} (open ${commas(int(SESSION_OPEN))})")
    print(f"event     {EVENT}, {EVENT_UTC}")
    print(f"target    ${commas(target)} ({(target - SPOT) / SPOT * 10_000:+.0f} bps)")
    print(f"invalidate ${commas(invalidation)} ({(invalidation - SPOT) / SPOT * 10_000:+.0f} bps)")
    print(f"chars     {len(call)} / {MAX_CHARS}")
    print()

    if "--json" in argv:
        print(json.dumps(payload, indent=2))
        return 0
    if "--dry-run" in argv:
        print(call)
        return 0

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        handle.write(call)
    print(call)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
