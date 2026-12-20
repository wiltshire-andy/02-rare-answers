"""Experiment 02b follow-up checks (12/17), run after the full results. Needs pandas, numpy, scikit-learn.

Run from this folder:  python extra_02b.py   (writes extra_02b_summary.txt)
1. Ranking score of each model's odds minus the yardstick's, with a 95% paired bootstrap interval
   (1,000 resamples of the 500 people, seed 1), for the five rare items and card fraud.
2. Card fraud by age: the real rate (full SHED sample, weighted) vs each model's average stated odds.
3. Money order odds by how people say they are managing (B2): average odds, and share of twins at 50% or more.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

MODELS = ["sonnet", "gemma", "qwen"]
RARE = ["BK1", "BK2_a", "BK2_b", "BK2_c", "S16_a", "BK47_a"]
B2 = ["Finding it difficult to get by", "Just getting by", "Doing okay", "Living comfortably"]
AGES = [0, 34, 54, 74, 120]
AGE_LABELS = ["18-34", "35-54", "55-74", "75+"]


def main():
    h = pd.read_csv("human_answers.csv")
    y = pd.read_csv("yardstick_predictions.csv")
    p = pd.read_csv("personas.csv")
    out = []
    P = out.append
    rng = np.random.default_rng(1)
    P("1. Ranking score: AI odds minus yardstick, in points, with 95% bootstrap interval")
    for m in MODELS:
        o = pd.read_csv(f"results_odds_{m}.csv")
        o = o[o.parse_ok == True]  # noqa: E712
        d = o.merge(h, on="persona_id").merge(y[["persona_id"] + [c for c in y.columns if c.startswith("p_")]],
                                              on="persona_id", suffixes=("", "_y"))
        parts = []
        for v in RARE:
            yy = (d[v] == ("No" if v == "BK1" else "Yes")).values
            ai = d["p_" + v].values
            ai = 100 - ai if v == "BK1" else ai
            ys = d["p_" + v + "_y"].values
            a1, a2 = roc_auc_score(yy, ai), roc_auc_score(yy, ys)
            diffs = []
            for _ in range(1000):
                idx = rng.integers(0, len(d), len(d))
                if yy[idx].sum() in (0, len(idx)):
                    continue
                diffs.append(roc_auc_score(yy[idx], ai[idx]) - roc_auc_score(yy[idx], ys[idx]))
            lo, hi = np.percentile(diffs, [2.5, 97.5])
            parts.append(f"{v} {100 * a1:.0f} vs {100 * a2:.0f} ({100 * (a1 - a2):+.0f}, {100 * lo:+.0f} to {100 * hi:+.0f})")
        P(f"  {m}: " + "; ".join(parts))

    P("\n2. Card fraud by age: real % (full SHED sample, weighted) vs average stated odds")
    f = pd.read_csv("data/public2025.csv", low_memory=False)
    f["ag"] = pd.cut(f["ppage"], AGES, labels=AGE_LABELS)
    real = {g: 100 * np.average(f.loc[f.ag == g, "BK47_a"] == "Yes", weights=f.loc[f.ag == g, "weight_pop"]) for g in AGE_LABELS}
    P("  real:   " + ", ".join(f"{g} {real[g]:.1f}" for g in AGE_LABELS))
    for m in MODELS:
        o = pd.read_csv(f"results_odds_{m}.csv").merge(p[["persona_id", "age"]], on="persona_id")
        o["ag"] = pd.cut(o["age"], AGES, labels=AGE_LABELS)
        P(f"  {m}: " + ", ".join(f"{g} {o.loc[o.ag == g, 'p_BK47_a'].mean():.1f}" for g in AGE_LABELS))

    P("\n3. Money order odds by B2 (" + " / ".join(B2) + ")")
    for m in MODELS:
        o = pd.read_csv(f"results_odds_{m}.csv").merge(p[["persona_id", "fin_wellbeing"]], on="persona_id")
        avg = [o.loc[o.fin_wellbeing == g, "p_BK2_a"].mean() for g in B2]
        hi = [100 * (o.loc[o.fin_wellbeing == g, "p_BK2_a"] >= 50).mean() for g in B2]
        P(f"  {m}: average " + " / ".join(f"{x:.1f}" for x in avg) + "; 50% or more: " + " / ".join(f"{x:.0f}%" for x in hi))
    open("extra_02b_summary.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
