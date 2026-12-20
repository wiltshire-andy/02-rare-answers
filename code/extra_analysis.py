"""Experiment 02: follow-up checks run after the full results (12/9). Standard library only.

Not part of the pre-registered scoring in analyze.py; these describe the results further.
Usage (from this folder):
  python extra_analysis.py --results sonnet=results_sonnet.csv gemma=results_gemma.csv qwen=results_qwen.csv
Writes extra_summary.txt:
  1. Misses against the full-sample SHED figures instead of the same 500 (sensitivity check)
  2. Person-level hits: of real people who did X, how many AI twins said X, and how many AI "yes" were right
  3. Average answer-match rate across the 10 scored items vs a "guess the most common answer" baseline
  4. Variety: how many different 11-answer combinations appear among the 500
  5. Credit applications and BNPL by how people say they are managing financially (B2)
"""
import argparse, csv, os
from collections import Counter

V = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "BK47_b", "A6", "A0", "C2A", "BNPL1", "S16_a"]
SCORED = [v for v in V if v != "BK47_b"]
YESNO = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "A0", "C2A", "BNPL1", "S16_a"]
BEH = {v: ("No" if v == "BK1" else "Yes") for v in YESNO}
RARE = {"BK1", "BK2_a", "BK2_b", "BK2_c", "S16_a"}
A6O = ["Very confident", "Somewhat confident", "Not confident", "Don't know"]
B2O = ["Finding it difficult to get by", "Just getting by", "Doing okay", "Living comfortably"]


def norm(s):
    return (s or "").replace("’", "'").strip()


def wpct(rows, key, value, wkey):
    den = sum(float(r[wkey]) for r in rows)
    return 100 * sum(float(r[wkey]) for r in rows if norm(r[key]) == value) / den


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", required=True)
    a = ap.parse_args()
    hum = {h["persona_id"]: h for h in csv.DictReader(open("human_answers.csv", encoding="utf-8"))}
    per = {p["persona_id"]: p for p in csv.DictReader(open("personas.csv", encoding="utf-8"))}
    res = {}
    for spec in a.results:
        label, path = spec.split("=", 1)
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        for c in ("basic", "rich"):
            res[(label, c)] = [r for r in rows if r["condition"] == c and r["parse_ok"] == "True"]
    out = []
    P = out.append

    P("1. Misses against the FULL SHED sample (primary analysis uses the same 500 people)")
    if os.path.exists("data/public2025.csv"):
        full = list(csv.DictReader(open("data/public2025.csv", encoding="utf-8")))
        fs = {v: wpct(full, v, BEH[v], "weight_pop") for v in YESNO}
        fa6 = {o: wpct(full, "A6", o, "weight_pop") for o in A6O}
        for (label, c), rows in res.items():
            for r in rows:
                r["w"] = hum[r["persona_id"]]["weight_pop"]
            miss = []
            for v in YESNO:
                s = wpct(rows, v, BEH[v], "w")
                if abs(s - fs[v]) > 10 or (v in RARE and not 0.5 <= s / fs[v] <= 2):
                    miss.append(v)
            if max(abs(wpct(rows, "A6", o, "w") - fa6[o]) for o in A6O) > 10:
                miss.append("A6")
            P(f"  {label} {c}: {len(miss)} misses: {', '.join(miss)}")
    else:
        P("  (data/public2025.csv not found)")

    P("\n2. Person-level hits (unweighted counts). recall = of real people who did it, % whose AI twin said so;"
      " precision = of AI 'yes' answers, % that belonged to a real 'yes'")
    for v in ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "A0", "BNPL1", "S16_a"]:
        n_real = sum(1 for h in hum.values() if norm(h[v]) == BEH[v])
        P(f"  {v} (real: {n_real} of 500)")
        for (label, c), rows in res.items():
            ai = [r for r in rows if norm(r[v]) == BEH[v]]
            hit = sum(1 for r in ai if norm(hum[r["persona_id"]][v]) == BEH[v])
            rec = 100 * hit / n_real if n_real else float("nan")
            prec = f"{100 * hit / len(ai):.0f}%" if ai else "n/a"
            P(f"    {label} {c}: AI said yes {len(ai)}, right person {hit}; recall {rec:.0f}%, precision {prec}")

    P("\n3. Average match across the 10 scored items vs 'always guess the most common answer'")
    base = sum(Counter(norm(h[v]) for h in hum.values()).most_common(1)[0][1] / len(hum) for v in SCORED) / len(SCORED)
    P(f"  baseline: {100 * base:.1f}%")
    for (label, c), rows in res.items():
        m = sum(sum(norm(r[v]) == norm(hum[r["persona_id"]][v]) for r in rows) / len(rows) for v in SCORED) / len(SCORED)
        P(f"  {label} {c}: {100 * m:.1f}%")

    P("\n4. Variety: different 11-answer combinations among the 500 (share giving the single most common one)")
    hp = Counter(tuple(norm(h[v]) for v in V) for h in hum.values())
    P(f"  real people: {len(hp)} ({100 * hp.most_common(1)[0][1] / len(hum):.0f}%)")
    for (label, c), rows in res.items():
        cp = Counter(tuple(norm(r[v]) for v in V) for r in rows)
        P(f"  {label} {c}: {len(cp)} ({100 * cp.most_common(1)[0][1] / len(rows):.0f}%)")

    for v, name in (("A0", "Applied for credit"), ("BNPL1", "Used BNPL")):
        P(f"\n5. {name}, % yes by B2 (unweighted): " + " / ".join(B2O))
        groups = {o: [h for h in hum.values() if per[h["persona_id"]]["fin_wellbeing"] == o] for o in B2O}
        P("  real people: " + " / ".join(f"{100 * sum(norm(h[v]) == 'Yes' for h in g) / len(g):.0f}" for g in groups.values())
          + "   (n " + ", ".join(str(len(g)) for g in groups.values()) + ")")
        for (label, c), rows in res.items():
            cells = []
            for o in B2O:
                g = [r for r in rows if per[r["persona_id"]]["fin_wellbeing"] == o]
                cells.append(f"{100 * sum(norm(r[v]) == 'Yes' for r in g) / len(g):.0f}")
            P(f"  {label} {c}: " + " / ".join(cells))

    open("extra_summary.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
