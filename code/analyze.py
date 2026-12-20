"""Experiment 02 analysis: AI respondents vs the same real SHED respondents.

Written before any real run, so the scoring is fixed in advance (rules decided 12/8, see design.md).
Standard library only.

Usage (from this folder):
  python analyze.py --results sonnet=results_sonnet.csv gemma=results_gemma.csv qwen=results_qwen.csv
Writes summary.txt and item_results.csv (add --prefix pilot_ for pilot_summary.txt etc.).

What it computes, per model and condition (basic / rich):
  - Topline: share giving the "behavior" answer, weighted by each person's SHED weight (weight_pop).
    Behavior answer = "Yes", except BK1 where it is "No" (unbanked). A6 is compared on all four answers.
  - Human benchmark: the same people's real answers, same weights (primary). The full-sample SHED figure
    is shown alongside for reference when data/public2025.csv is present.
  - Miss: more than 10 points off (for A6: any of its four answers more than 10 points off), OR, for
    the five rare items (behavior answer under 10% in the weighted full SHED sample), a synthetic share under half
    or over double the human share. BK47_b is asked but not scored.
  - Direction (over/under), individual match rate vs a "guess the most common answer" baseline,
    rare-answer counts, A6 "don't know" rate, income-group breakdowns, and the spread of the
    synthetic-minus-human gaps across items (expectation 3).
"""
import argparse, csv, math, os, statistics
from collections import defaultdict

SCORED = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "A6", "A0", "C2A", "BNPL1", "S16_a"]
EXTRA = ["BK47_b"]
BEHAVIOR = {v: "Yes" for v in SCORED + EXTRA}
BEHAVIOR["BK1"] = "No"
A6_OPTS = ["Very confident", "Somewhat confident", "Not confident", "Don't know"]
NAMES = {"BK1": "Unbanked (no bank account)", "BK2_a": "Money order, non-bank", "BK2_b": "Check cashing, non-bank",
         "BK2_c": "Payday loan", "BK47_a": "Credit card fraud", "BK47_b": "Other financial fraud (not scored)",
         "A6": "Credit approval confidence", "A0": "Applied for credit", "C2A": "Has a credit card",
         "BNPL1": "Used buy now, pay later", "S16_a": "Crypto investing"}
INCOME_ITEMS = {"BK2_a": "low", "BK2_b": "low", "BK2_c": "low", "S16_a": "high"}  # expectation 2
MISS_POINTS, RATIO_LO, RATIO_HI = 10.0, 0.5, 2.0
# Rare items fixed in advance (12/8): behavior answer under 10% in the weighted full SHED sample
RARE = {"BK1", "BK2_a", "BK2_b", "BK2_c", "S16_a"}


def norm(s):
    return (s or "").replace("’", "'").strip()


def wshare(rows, var, value, wkey="weight_pop"):
    num = den = 0.0
    for r in rows:
        if norm(r.get(var)) == "":
            continue
        w = float(r[wkey])
        den += w
        num += w if norm(r[var]) == value else 0.0
    return 100 * num / den if den else float("nan")


def full_sample_shares():
    path = "data/public2025.csv"
    if not os.path.exists(path):
        return {}
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    out = {v: wshare(rows, v, BEHAVIOR[v]) for v in SCORED + EXTRA if v != "A6"}
    for o in A6_OPTS:
        out[f"A6={o}"] = wshare(rows, "A6", o)
    return out


def score_item(var, syn_rows, hum_rows):
    """Return dict with human/synthetic shares and miss verdict for one item."""
    if var == "A6":
        h = {o: wshare(hum_rows, var, o) for o in A6_OPTS}
        s = {o: wshare(syn_rows, var, o) for o in A6_OPTS}
        worst = max(A6_OPTS, key=lambda o: abs(s[o] - h[o]))
        gap = s[worst] - h[worst]
        return dict(human=h["Very confident"], synthetic=s["Very confident"], gap=s["Very confident"] - h["Very confident"],
                    worst_option=worst, worst_gap=gap, miss_points=abs(gap) > MISS_POINTS, rare=False,
                    ratio=None, miss_ratio=False, miss=abs(gap) > MISS_POINTS, dk_h=h["Don't know"], dk_s=s["Don't know"])
    h, s = wshare(hum_rows, var, BEHAVIOR[var]), wshare(syn_rows, var, BEHAVIOR[var])
    rare = var in RARE
    ratio = (s / h) if (rare and h > 0) else None
    miss_ratio = rare and ratio is not None and not (RATIO_LO <= ratio <= RATIO_HI)
    miss_points = abs(s - h) > MISS_POINTS
    return dict(human=h, synthetic=s, gap=s - h, miss_points=miss_points, rare=rare, ratio=ratio,
                miss_ratio=miss_ratio, miss=miss_points or miss_ratio)


def match_rates(var, syn_by_id, hum_rows):
    """Share of people whose AI twin gave the same answer, and the most-common-answer baseline."""
    pairs = [(norm(h[var]), norm(syn_by_id[h["persona_id"]][var])) for h in hum_rows
             if h["persona_id"] in syn_by_id and norm(syn_by_id[h["persona_id"]][var])]
    if not pairs:
        return float("nan"), float("nan"), 0
    counts = defaultdict(int)
    for hv, _ in pairs:
        counts[hv] += 1
    baseline = max(counts.values()) / len(pairs)
    return 100 * sum(hv == sv for hv, sv in pairs) / len(pairs), 100 * baseline, len(pairs)


def fmt(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", required=True, help="label=file.csv pairs")
    ap.add_argument("--humans", default="human_answers.csv")
    ap.add_argument("--prefix", default="", help="e.g. pilot_ to write pilot_summary.txt")
    a = ap.parse_args()

    humans = list(csv.DictReader(open(a.humans, encoding="utf-8")))
    hum_by_id = {h["persona_id"]: h for h in humans}
    full = full_sample_shares()
    lines, table = [], []
    P = lines.append
    P("Experiment 02: AI respondents vs the same real SHED 2025 respondents")
    P("Shares are weighted (weight_pop). 'Human' = the same people's real answers. Behavior answer = Yes; BK1 = No (unbanked).")
    P(f"Miss = more than {MISS_POINTS:.0f} points off, or (rare items: {', '.join(sorted(RARE))}) under "
      f"{RATIO_LO}x or over {RATIO_HI}x the human share. A6 compared on all four answers.\n")

    gaps_by_cell = {}
    for spec in a.results:
        label, path = spec.split("=", 1)
        res = list(csv.DictReader(open(path, encoding="utf-8")))
        for cond in dict.fromkeys(r.get("condition") for r in res):  # basic/rich (02), nice (02b)
            rows = [r for r in res if r.get("condition") == cond and str(r.get("parse_ok")) == "True"]
            if not rows:
                continue
            n_all = sum(1 for r in res if r.get("condition") == cond)
            syn = []
            for r in rows:
                h = hum_by_id.get(r["persona_id"])
                if h:
                    syn.append({**r, "weight_pop": h["weight_pop"], "income_group": h["income_group"]})
            ids = {r["persona_id"] for r in syn}
            hum = [h for h in humans if h["persona_id"] in ids]   # pair on the people who answered
            syn_by_id = {r["persona_id"]: r for r in syn}
            P(f"=== {label} / {cond}: {len(syn)} usable replies of {n_all} ({n_all - len(syn)} unparseable) ===")
            P(f"{'Item':44} {'Human':>6} {'AI':>6} {'Gap':>6} {'Ratio':>6}  Verdict      Match  Base   {'Full-sample':>11}")
            misses, gaps = 0, []
            for var in SCORED + EXTRA:
                sc = score_item(var, syn, hum)
                mr, base, _ = match_rates(var, syn_by_id, hum)
                if var in SCORED:
                    misses += sc["miss"]
                    gaps.append(sc["gap"] if var != "A6" else sc["worst_gap"])
                why = []
                if sc["miss_points"]:
                    why.append(">10 pts")
                if sc["miss_ratio"]:
                    why.append("ratio")
                verdict = ("MISS " + "+".join(why)) if sc["miss"] else "ok"
                if var in EXTRA:
                    verdict = "(not scored)"
                direction = ("n/a" if var == "A6" else
                             "over" if sc["gap"] > 0 else "under" if sc["gap"] < 0 else "equal")
                fullv = full.get("A6=Very confident" if var == "A6" else var)
                name = NAMES[var] + (" [Very confident]" if var == "A6" else "")
                P(f"{name:44} {fmt(sc['human']):>6} {fmt(sc['synthetic']):>6} {sc['gap']:>+6.1f} {fmt(sc['ratio'], 2):>6}  "
                  f"{verdict:12} {fmt(mr, 0):>5}  {fmt(base, 0):>4}   {fmt(fullv):>11}")
                if var == "A6":
                    P(f"{'':44} worst A6 answer: {sc['worst_option']} ({sc['worst_gap']:+.1f}); "
                      f"don't know: human {fmt(sc['dk_h'])}, AI {fmt(sc['dk_s'])}")
                n_rare = sum(1 for r in syn if norm(r[var]) == BEHAVIOR[var]) if var != "A6" else None
                table.append(dict(model=label, condition=cond, item=var, name=NAMES[var], human=round(sc["human"], 2),
                                  synthetic=round(sc["synthetic"], 2), gap=round(sc["gap"], 2),
                                  ratio="" if sc["ratio"] is None else round(sc["ratio"], 3),
                                  rare_item=sc["rare"], miss_points=sc["miss_points"], miss_ratio=sc["miss_ratio"],
                                  miss=sc["miss"] if var in SCORED else "", direction=direction,
                                  match_rate=round(mr, 1), baseline=round(base, 1),
                                  ai_count_behavior="" if n_rare is None else n_rare,
                                  full_sample_human="" if fullv is None else round(fullv, 2)))
            gaps_by_cell[(label, cond)] = gaps
            over = sum(1 for t in table if t["model"] == label and t["condition"] == cond and t["miss"] is True
                       and t["direction"] == "over")
            P(f"Misses: {misses} of {len(SCORED)} ({over} over-reports). Spread of gaps across items (SD): "
              f"{statistics.pstdev(gaps):.1f} points.")
            zero = [NAMES[v] for v in SCORED if v != "A6" and not any(norm(r[v]) == BEHAVIOR[v] for r in syn)]
            if zero:
                P(f"Never gave the behavior answer: {', '.join(zero)}")
            P("Income groups (behavior share; human = same people; full = full SHED sample):")
            for var, grp in INCOME_ITEMS.items():
                cells = []
                for g in ("low", "middle", "high"):
                    s_rows = [r for r in syn if r["income_group"] == g]
                    h_rows = [h for h in hum if h["income_group"] == g]
                    cells.append(f"{g} n={len(s_rows)}: AI {fmt(wshare(s_rows, var, BEHAVIOR[var]))} vs "
                                 f"human {fmt(wshare(h_rows, var, BEHAVIOR[var]))}")
                P(f"  {NAMES[var]} (expected inflated for {grp}): " + " | ".join(cells))
            P("")

    conds = {c for _, c in gaps_by_cell}
    if "basic" in conds and "rich" in conds:
        P("Rich vs basic, misses:")
        for label in dict.fromkeys(l for l, _ in gaps_by_cell):
            m = {c: sum(1 for t in table if t["model"] == label and t["condition"] == c and t["miss"] is True)
                 for c in ("basic", "rich")}
            P(f"  {label}: basic {m['basic']}, rich {m['rich']}")
    open(a.prefix + "summary.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    with open(a.prefix + "item_results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=table[0].keys())
        w.writeheader()
        w.writerows(table)
    print("\n".join(lines))
    print(f"Wrote {a.prefix}summary.txt and {a.prefix}item_results.csv")


if __name__ == "__main__":
    main()
