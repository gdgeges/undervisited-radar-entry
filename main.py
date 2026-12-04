#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one JSON snapshot of Roblox game records and writes a ranked
shortlist (at most 10) of the eligible games (< 25,000 total visits)
most likely to pass 100,000 visits within the following 30 days.

I/O: the grader runs the program with no arguments and mounts one case
at a time: the input directory comes from MAKEFUN_INPUT_DIR (default
/input) and the answer goes to MAKEFUN_OUTPUT_DIR (default /output),
one <id>.out per <id>.in found. The program also accepts explicit
input/output paths as argv[1]/argv[2], and falls back to stdin/stdout
when neither is present. It is deterministic, offline, and uses only
the standard library.

Method (fitted on the 12 public practice snapshots):
  1. Clean one-day spikes out of each game's daily series: a spike is
     a day jumping >3x over the previous day and >4x over the recent
     baseline; the days after it stay excluded while they remain
     >2.5x that baseline. A spike fades within days, so it must not
     count as growth.
  2. Project each game's next 30 days: recent level L (mean of the
     last 3 clean days) growing at the log-linear rate r fitted on the
     last 10 clean days, for D=14 more days, then flat. A shrinking
     game decays exponentially instead. D=14 is the median growth
     duration implied by the practice breakouts.
  3. Turn the projection into a breakout probability with a logistic
     curve fitted on the practice data, times a smooth quality factor
     from the favorites share and the session length (the staying-power
     signals). Young launches (released <= 4 days ago) have too little
     history for a fitted rate, so they use an empirical launch table
     keyed on their recent level, blended with a discounted projection.
  4. Read the week type from the established games' drift (mean daily
     visits of the last 3 days over the first 3): below 0.93 the week
     is dead and the answer is empty (any pick scores 0 there); above
     1.18 the week is viral and up to 10 picks go out; otherwise the
     expected number of breakouts is small, so picks are added greedily
     only while each new pick raises the expected score under the
     contest's rank-weighted scoring.
"""

import json
import math
import os
import statistics
import sys

VISIT_CAP = 25000
BREAKOUT_TARGET = 100000
MAX_PICKS = 10
GROWTH_DAYS = 14.0
RATE_CAP = 0.30
DEAD_DRIFT = 0.93
VIRAL_DRIFT = 1.18
EXPECTED_BREAKOUTS = 3
LOGIT_A = -0.45
LOGIT_B = 2.0
YOUNG_PROJECTION_WEIGHT = 0.3
MIN_PROBABILITY = 0.002

RANK_WEIGHTS = [1.0 / math.log2(i + 2) for i in range(MAX_PICKS)]


def log_linear_rate(days):
    """Log-linear growth rate over (index, value) pairs; returns (r, r2)."""
    if len(days) < 3:
        return 0.0, 0.0
    xs = [i for i, _ in days]
    ys = [math.log(v) for _, v in days]
    mx = statistics.mean(xs)
    my = statistics.mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den <= 0:
        return 0.0, 0.0
    r = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    ss = sum((y - my) ** 2 for y in ys)
    r2 = 1.0 - sum((y - (my + r * (x - mx))) ** 2 for x, y in zip(xs, ys)) / ss if ss > 0 else 0.0
    return r, r2


def spike_clean(daily):
    """Mark one-day spikes (and their decaying tails) as unusable.

    Returns a list with spike days replaced by None.
    """
    n = len(daily)
    spike = [False] * n
    for i in range(n):
        if daily[i] <= 0 or i == 0:
            continue
        prev = daily[i - 1]
        prior = [daily[j] for j in range(max(0, i - 5), i) if daily[j] > 0]
        base = statistics.median(prior) if prior else daily[i]
        if prev > 0 and daily[i] > 3.0 * prev and daily[i] > 4.0 * base:
            spike[i] = True
    for i in range(n):
        if spike[i]:
            prior = [daily[j] for j in range(max(0, i - 5), i) if daily[j] > 0]
            base = statistics.median(prior) if prior else daily[i]
            j = i + 1
            while j < n and daily[j] > 2.5 * max(base, 1):
                spike[j] = True
                j += 1
    return [None if spike[i] else daily[i] for i in range(n)]


def game_features(game):
    daily = [float(v or 0) for v in game.get("daily_visits") or []]
    clean = spike_clean(daily)
    nonzero = [(i, v) for i, v in enumerate(clean) if v is not None and v > 0]
    last_vals = [v for _, v in nonzero[-3:]]
    level = statistics.mean(last_vals) if last_vals else 0.0
    recent = [(i, v) for i, v in nonzero if i >= len(daily) - 10]
    rate, _r2 = log_linear_rate(recent)
    rate = max(-0.10, min(RATE_CAP, rate))
    visits = float(game.get("visits") or 0)
    favorites = float(game.get("favorites") or 0)
    return {
        "level": level,
        "rate": rate,
        "fav": favorites / visits if visits > 0 else 0.0,
        "sess": float(game.get("avg_session_min") or 0),
        "age": int(game.get("days_since_release") or 1),
        "visits": visits,
    }


def project_total(feat):
    """Projected total visits 30 days after the snapshot."""
    level = feat["level"]
    rate = feat["rate"]
    if level <= 0:
        return feat["visits"]
    if rate <= 0.005:
        if rate < -0.005:
            future = level * (math.exp(30.0 * rate) - 1.0) / rate
        else:
            future = 30.0 * level
    else:
        d = GROWTH_DAYS
        future = level * ((math.exp(rate * d) - 1.0) / rate + (30.0 - d) * math.exp(rate * d))
    return feat["visits"] + future


def quality_factor(feat):
    """Smooth staying-power factor from favorites share and session length."""
    q = 1.0
    fav = feat["fav"]
    sess = feat["sess"]
    if fav < 0.05:
        q *= 0.45 + 0.55 * (fav / 0.05)
    if sess < 10.0:
        q *= 0.35 + 0.65 * (sess / 10.0)
    return q


def young_launch_rate(feat):
    """Empirical breakout rate of a <=4-day-old launch by recent level."""
    level = feat["level"]
    if level < 200:
        return 0.01
    if level < 400:
        return 0.05
    if level < 700:
        return 0.10
    if level < 1000:
        return 0.28
    if level < 1500:
        return 0.18
    return 0.03


def breakout_probability(feat):
    projected = project_total(feat)
    x = math.log(max(projected, 1.0) / BREAKOUT_TARGET)
    logistic = 1.0 / (1.0 + math.exp(-(LOGIT_A + LOGIT_B * x)))
    if feat["age"] <= 4:
        prob = max(young_launch_rate(feat), logistic * YOUNG_PROJECTION_WEIGHT)
    else:
        prob = logistic
    return prob * quality_factor(feat)


def week_drift(games):
    """Platform drift from established games: last-3-days over first-3-days mean."""
    established = [g for g in games if float(g.get("visits") or 0) >= VISIT_CAP]
    pool = established if established else games
    if not pool:
        return 1.0
    series = [g.get("daily_visits") or [] for g in pool]
    n = min(len(s) for s in series)
    if n < 2:
        return 1.0
    totals = [sum(float(s[d] or 0) for s in series) for d in range(n)]
    first = statistics.mean(totals[:3])
    last = statistics.mean(totals[-3:])
    return last / first if first > 0 else 1.0


def expected_score(probs, expected_breakouts):
    gain = sum(p * RANK_WEIGHTS[i] for i, p in enumerate(probs))
    denom = sum(RANK_WEIGHTS[: max(len(probs), min(expected_breakouts, MAX_PICKS))])
    return gain / denom if denom > 0 else 0.0


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    drift = week_drift(games)
    if drift < DEAD_DRIFT:
        return []
    expected = MAX_PICKS + 2 if drift > VIRAL_DRIFT else EXPECTED_BREAKOUTS
    candidates = []
    for game in games:
        if float(game.get("visits") or 0) >= VISIT_CAP:
            continue
        feat = game_features(game)
        prob = breakout_probability(feat)
        candidates.append((prob, str(game.get("id"))))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    picks = []
    probs = []
    for prob, gid in candidates:
        if len(picks) >= MAX_PICKS or prob <= MIN_PROBABILITY:
            break
        if expected_score(probs + [prob], expected) > expected_score(probs, expected) + 1e-9:
            picks.append(gid)
            probs.append(prob)
        elif not picks:
            continue
        else:
            break
    return picks


def process_file(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = {"ranked": rank_snapshot(snapshot)}
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(answer, fh)
        fh.write("\n")


def main(argv):
    if len(argv) >= 3:
        process_file(argv[1], argv[2])
        return 0
    # The grader sets these; inside its container they are /input and /output.
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if os.path.isdir(input_dir):
        names = sorted(n for n in os.listdir(input_dir) if n.endswith(".in"))
        if names:
            for name in names:
                process_file(
                    os.path.join(input_dir, name),
                    os.path.join(output_dir, name[:-3] + ".out"),
                )
            return 0
    text = sys.stdin.read()
    snapshot = json.loads(text) if text.strip() else {"games": []}
    sys.stdout.write(json.dumps({"ranked": rank_snapshot(snapshot)}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
