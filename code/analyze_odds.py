"""Experiment 02b analysis: odds + dice vs single answers vs "ask nicely" vs the yardstick.

Written before any 02b run (12/16). Standard library only. Run from this folder, e.g.:
  python analyze_odds.py --odds sonnet=results_odds_sonnet.csv gemma=results_odds_gemma.csv qwen=results_odds_qwen.csv
                         --single sonnet=results_sonnet.csv gemma=results_gemma.csv qwen=results_qwen.csv
                         --nice sonnet=results_nice_sonnet.csv gemma=results_nice_gemma.csv qwen=results_nice_qwen.csv
(--single uses the rich condition of experiment 02; --single and --nice are optional.)
Writes odds_summary.txt, odds_item_results.csv and one rolled panel per model (rolled_panel_<model>.csv).

Scoring follows design-odds.md:
  - Totals: weighted (weight_pop) average of the stated chances = where the dice converge. BK1's behavior
    is "No" (unbanked), so its chance is 100 minus the stated chance of Yes. Same miss rules as experiment 02:
    more than 10 points off, or for the five rare items, under half or over double the real share;
    A6 misses if any of its four answers is more than 10 points off.
  - Ranking score: across all pairs of a real user and a real non-user among the 500, how often the user's
    twin gives the higher chance (ties count half). 50% = coin flip. Compared with yardstick_predictions.csv.
  - Individual match, exact: a chance p matches a real Yes with probability p and a real No with 1 - p
    (unweighted, as in experiment 02), against the lazy guess.
  - Luck range: 200 rolled panels (seed 20261216), middle 95% of the weighted totals.
"""
import argparse, csv, os, random, statistics

ITEMS = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "A0", "C2A", "BNPL1", "S16_a"]
RARE = {"BK1", "BK2_a", "BK2_b", "BK2_c", "S16_a"}
BEH = {v: ("No" if v == "BK1" else "Yes") for v in ITEMS}
A6O = ["Very confident", "Somewhat confident", "Not confident", "Don't know"]
A6C = ["p_A6_very", "p_A6_somewhat", "p_A6_not", "p_A6_dk"]
NAMES = {"BK1": "Unbanked", "BK2_a": "Money order", "BK2_b": "Check cashing", "BK2_c": "Payday loan",
         "BK47_a": "Card fraud", "A0": "Applied for credit", "C2A": "Has credit card", "BNPL1": "Used BNPL",
         "S16_a": "Crypto investing", "A6": "Credit confidence"}
SEED, ROLLS = 20261216, 200


def norm(s):
    return (s or "").replace("’", "'").strip()


def chance(r, v):
    """Chance (0 to 1) of the behavior answer for item v from an odds row."""
    p = float(r[f"p_{v}"]) / 100
    return 1 - p if v == "BK1" else p


def wavg(vals, ws):
    return 100 * sum(v * w for v, w in zip(vals, ws)) / sum(ws)


def ranking(y, p):
    pos = [pi for yi, pi in zip(y, p) if yi]
    neg = [pi for yi, pi in zip(y, p) if not yi]
    if not pos or not neg:
        return float("nan")
    allv = sorted((v, i < len(pos)) for i, v in enumerate(pos + neg))
    ranks, i = {}, 0
    rank_sum_pos = 0.0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        rank_sum_pos += avg * sum(1 for k in range(i, j + 1) if allv[k][1])
        i = j + 1
    return 100 * (rank_sum_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def miss(v, s, h):
    off = abs(s - h) > 10
    ratio = (s / h) if (v in RARE and h > 0) else None
    bad_ratio = ratio is not None and not (0.5 <= ratio <= 2)
    return off or bad_ratio, ratio


def load(spec):
    out = {}
    for x in spec or []:
        label, path = x.split("=", 1)
        if os.path.exists(path):
            out[label] = list(csv.DictReader(open(path, encoding="utf-8")))
        else:
            print(f"(skipping {label}: {path} not found)")
    return out


def single_share(rows, hum, v, ids):
    """Share giving the behavior answer, on the same people as the odds replies (ids)."""
    rows = [r for r in rows if r["persona_id"] in ids and r["parse_ok"] == "True"]
    return wavg([1.0 if norm(r[v]) == BEH[v] else 0.0 for r in rows], [float(hum[r["persona_id"]]["weight_pop"]) for r in rows])


def single_a6(rows, hum, o, ids):
    rows = [r for r in rows if r["persona_id"] in ids and r["parse_ok"] == "True"]
    return wavg([1.0 if norm(r["A6"]) == o else 0.0 for r in rows], [float(hum[r["persona_id"]]["weight_pop"]) for r in rows])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--odds", nargs="+", required=True)
    ap.add_argument("--single", nargs="*")
    ap.add_argument("--nice", nargs="*")
    a = ap.parse_args()
    hum = {h["persona_id"]: h for h in csv.DictReader(open("human_answers.csv", encoding="utf-8"))}
    yard = {r["persona_id"]: r for r in csv.DictReader(open("yardstick_predictions.csv", encoding="utf-8"))} \
        if os.path.exists("yardstick_predictions.csv") else {}
    odds, single, nice = load(a.odds), load(a.single), load(a.nice)
    for k in single:
        single[k] = [r for r in single[k] if r["condition"] == "rich"]
    lines, table = [], []
    P = lines.append
    P("Experiment 02b: odds + dice (rich twins). Shares weighted (weight_pop); human = the same 500 real people.")
    P("Miss = >10 points off, or (rare items) under half / over double. Ranking: 50% = coin flip.\n")

    for model, rows in odds.items():
        ok = [r for r in rows if r["parse_ok"] == "True" and r["persona_id"] in hum]
        H = [hum[r["persona_id"]] for r in ok]
        W = [float(h["weight_pop"]) for h in H]
        ids = {r["persona_id"] for r in ok}
        P(f"=== {model}: {len(ok)} usable odds replies of {len(rows)} ===")
        P(f"{'Item':20} {'Real':>5} {'Odds':>5} {'Luck range':>11} {'Verdict':>8} | {'Single':>6} {'Nice':>5} {'Yard':>5} | "
          f"{'Rank':>5} {'YardRk':>6} | {'Match':>5} {'Lazy':>5} | {'Found':>5} {'Right':>5} | {'<1%':>4} {'Round':>5}")
        rng = random.Random(SEED)
        rolls = {v: [] for v in ITEMS}
        for _ in range(ROLLS):
            for v in ITEMS:
                rolls[v].append(wavg([1.0 if rng.random() < chance(r, v) else 0.0 for r in ok], W))
        n_miss, over, under = 0, 0, 0
        for v in ITEMS:
            p = [chance(r, v) for r in ok]
            y = [norm(h[v]) == BEH[v] for h in H]
            real = wavg([1.0 if yi else 0.0 for yi in y], W)
            tot = wavg(p, W)
            m, ratio = miss(v, tot, real)
            n_miss += m
            if m:
                over += tot > real
                under += tot < real
            lo, hi = sorted(rolls[v])[int(0.025 * ROLLS)], sorted(rolls[v])[int(0.975 * ROLLS) - 1]
            rk = ranking(y, p)
            yrk = ranking([norm(hum[pid][v]) == BEH[v] for pid in yard], [float(yard[pid][f"p_{v}"]) for pid in yard]) if yard else float("nan")
            ytot = wavg([float(yard[pid][f"p_{v}"]) / 100 for pid in yard], [float(hum[pid]["weight_pop"]) for pid in yard]) if yard else float("nan")
            match = 100 * statistics.mean(pi if yi else 1 - pi for yi, pi in zip(y, p))
            lazy = 100 * max(sum(y), len(y) - sum(y)) / len(y)
            found = 100 * sum(pi for yi, pi in zip(y, p) if yi) / max(sum(y), 1)
            right = 100 * sum(pi for yi, pi in zip(y, p) if yi) / sum(p) if sum(p) else float("nan")
            raw = [float(r[f"p_{v}"]) for r in ok]
            under1 = 100 * sum(1 for x in (100 - z if v == "BK1" else z for z in raw) if x < 1) / len(raw)
            roundn = 100 * sum(1 for x in raw if x % 5 == 0) / len(raw)
            s1 = single_share(single[model], hum, v, ids) if model in single else float("nan")
            sn = single_share(nice[model], hum, v, ids) if model in nice else float("nan")
            verdict = "MISS" if m else "ok"
            P(f"{NAMES[v]:20} {real:5.1f} {tot:5.1f} {lo:5.1f}-{hi:<5.1f} {verdict:>8} | {s1:6.1f} {sn:5.1f} {ytot:5.1f} | "
              f"{rk:4.0f}% {yrk:5.0f}% | {match:5.1f} {lazy:5.1f} | {found:4.0f}% {right:4.0f}% | {under1:3.0f}% {roundn:4.0f}%")
            table.append(dict(model=model, item=v, name=NAMES[v], real=round(real, 2), odds_total=round(tot, 2),
                              luck_lo=round(lo, 2), luck_hi=round(hi, 2), ratio="" if ratio is None else round(ratio, 3),
                              miss=m, single_rich=round(s1, 2), nice=round(sn, 2), yardstick_total=round(ytot, 2),
                              ranking=round(rk, 1), yardstick_ranking=round(yrk, 1), match=round(match, 1),
                              lazy=round(lazy, 1), found=round(found, 1), right=round(right, 1),
                              pct_under_1=round(under1, 1), pct_round=round(roundn, 1)))
        # A6
        hA6 = {o: wavg([1.0 if norm(h["A6"]) == o else 0.0 for h in H], W) for o in A6O}
        sA6 = {o: wavg([float(r[c]) / 100 for r in ok], W) for o, c in zip(A6O, A6C)}
        worst = max(A6O, key=lambda o: abs(sA6[o] - hA6[o]))
        a6miss = abs(sA6[worst] - hA6[worst]) > 10
        n_miss += a6miss
        a6match = 100 * statistics.mean(float(r[A6C[A6O.index(norm(h["A6"]))]]) / 100 for r, h in zip(ok, H))
        P(f"{'Credit confidence':20} real/odds: " + ", ".join(f"{o.split()[0]} {hA6[o]:.0f}/{sA6[o]:.0f}" for o in A6O)
          + f"  {'MISS' if a6miss else 'ok'} (worst: {worst}); match {a6match:.1f}")
        single_misses = ""
        if model in single:
            sm = sum(miss(v, single_share(single[model], hum, v, ids), wavg([1.0 if norm(h[v]) == BEH[v] else 0.0 for h in H], W))[0] for v in ITEMS)
            sm += max(abs(single_a6(single[model], hum, o, ids) - hA6[o]) for o in A6O) > 10
            single_misses = f"; single answers (exp 02 rich) on the same people: {sm}"
        if model in nice:
            nm = sum(miss(v, single_share(nice[model], hum, v, ids), wavg([1.0 if norm(h[v]) == BEH[v] else 0.0 for h in H], W))[0] for v in ITEMS)
            nm += max(abs(single_a6(nice[model], hum, o, ids) - hA6[o]) for o in A6O) > 10
            single_misses += f"; ask nicely: {nm}"
        P(f"Misses with odds: {n_miss} of 10 ({over} over, {under} under, plus A6 if it missed){single_misses}")
        P("Columns: Single/Nice = share from single answers; Yard = yardstick total; Rank/YardRk = ranking score for the twins'"
          " odds / the yardstick; Match = expected individual match; Found = expected % of real users whose twin says yes;"
          " Right = expected % of twin yeses that are real users; <1% = twins giving under 1%; Round = chances on a multiple of 5.\n")
        # one rolled panel for the interactive
        prng = random.Random(f"{SEED}-{model}")
        with open(f"rolled_panel_{model}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["persona_id"] + ITEMS + ["A6"])
            for r in ok:
                row = [r["persona_id"]]
                for v in ITEMS:
                    yes = prng.random() < float(r[f"p_{v}"]) / 100
                    row.append("Yes" if yes else "No")
                x, acc = prng.random() * 100, 0.0
                pick = A6O[-1]
                for o, c in zip(A6O, A6C):
                    acc += float(r[c])
                    if x < acc:
                        pick = o
                        break
                row.append(pick)
                w.writerow(row)

    open("odds_summary.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    with open("odds_item_results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=table[0].keys())
        w.writeheader()
        w.writerows(table)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
