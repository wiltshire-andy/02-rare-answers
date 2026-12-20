"""Experiment 02b yardstick: what a plain statistical model predicts from the same facts the twins get.

Needs pandas and scikit-learn (not used by the run scripts; Claude ran this in its workspace, 12/16).
Run from this folder:  python yardstick.py
Reads data/public2025.csv and personas.csv / human_answers.csv. Writes yardstick_predictions.csv and
yardstick_summary.txt.

Method: for each yes/no item, a logistic regression (scikit-learn defaults: L2, C=1.0) is trained on all
SHED 2025 respondents EXCEPT our 500, weighted by weight_pop. Inputs are exactly the rich twin's facts:
age (linear, plus age bands), gender, region, metro/non-metro, the 7 income bands, household type
(built the same way as make_personas.py), B2, EF1, pprent, ppeduc5, ppemploy, K21_a. It then predicts
a chance of the behavior answer for each of our 500. No AI output is used.

Outputs, per item:
  - ranking score (AUC): across all pairs of a real user and a real non-user among the 500, how often
    the user gets the higher predicted chance (50% = coin flip; ties count half)
  - total: weighted average predicted chance vs the real weighted share
  - expected individual match: a chance of p matches a real Yes with probability p and a real No with 1 - p
"""
import csv
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from make_personas import household

ITEMS = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "A0", "C2A", "BNPL1", "S16_a"]
BEH = {v: ("No" if v == "BK1" else "Yes") for v in ITEMS}
CATS = ["ppgender", "ppreg4", "ppmsacat", "ppinc7", "hh", "B2", "EF1", "pprent", "ppeduc5", "ppemploy", "K21_a", "ageband"]


def auc(y, p):
    """Probability a random positive scores above a random negative (ties count half)."""
    y = np.asarray(y, bool); p = np.asarray(p, float)
    pos, neg = p[y], p[~y]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order)); allv = np.concatenate([pos, neg])[order]
    # average ranks for ties
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def features(df):
    d = pd.DataFrame(index=df.index)
    age = df["ppage"].astype(float)
    d["age"] = (age - 50) / 15
    x = df.copy()
    x["ageband"] = pd.cut(age, [0, 29, 44, 59, 74, 200], labels=["18-29", "30-44", "45-59", "60-74", "75+"]).astype(str)
    x["hh"] = [household(r) for r in df.to_dict("records")]
    dummies = pd.get_dummies(x[CATS].fillna("missing").astype(str), prefix=CATS)
    return pd.concat([d, dummies], axis=1).astype(float)


def main():
    full = pd.read_csv("data/public2025.csv", low_memory=False)
    for c in ["A6", "ppeduc5"] + ITEMS:
        if c in full:
            full[c] = full[c].astype(str).str.replace("’", "'")
    ours = pd.read_csv("human_answers.csv")
    ids = dict(zip(ours["shedid"].astype(str), ours["persona_id"]))
    full["shedid"] = full["shedid"].astype(str)
    X = features(full)
    test = full["shedid"].isin(ids)
    train = ~test
    w = full["weight_pop"].astype(float)
    preds = pd.DataFrame({"shedid": full.loc[test, "shedid"].values})
    preds["persona_id"] = preds["shedid"].map(ids)
    lines = ["Yardstick: logistic regression on the twins' facts, trained on the other "
             f"{int(train.sum())} SHED respondents, predicting our {int(test.sum())}.",
             f"{'Item':8} {'Real %':>7} {'Pred %':>7} {'Ranking':>8} {'Match':>6} {'Lazy':>6}"]
    for v in ITEMS:
        y = (full[v] == BEH[v]).values
        m = LogisticRegression(max_iter=2000)
        m.fit(X[train], y[train], sample_weight=w[train])
        p = m.predict_proba(X[test])[:, 1]
        preds[f"p_{v}"] = np.round(100 * p, 3)
        yt, wt = y[test], w[test].values
        real = 100 * np.average(yt, weights=wt)
        pred = 100 * np.average(p, weights=wt)
        match = 100 * np.mean(np.where(yt, p, 1 - p))
        lazy = 100 * max(yt.mean(), 1 - yt.mean())
        lines.append(f"{v:8} {real:7.1f} {pred:7.1f} {100 * auc(yt, p):7.0f}% {match:6.1f} {lazy:6.1f}")
    lines.append("Ranking: 50% = coin flip. Match = expected share of the 500 matched; Lazy = always the most common answer.")
    preds.sort_values("persona_id").to_csv("yardstick_predictions.csv", index=False)
    open("yardstick_summary.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
