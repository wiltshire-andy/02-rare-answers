"""Experiment 02: draw 500 real SHED 2025 respondents and turn each into a persona.

Standard library only. Run from this folder:  python make_personas.py
Reads data/public2025.csv. Writes:
  personas.csv       what the AI respondents are told (basic fields + rich-condition fields)
  human_answers.csv  the same people's real answers to the target items, plus their SHED weight
                     (kept in a separate file so the prompt builder never touches real answers)

Sampling: simple random draw of 500 respondents without replacement, fixed seed, unweighted.
Every comparison then applies each person's SHED weight (weight_pop) to both their real answers
and their AI twin's answers, so the 500 stand for U.S. adults.
"""
import csv, random

SEED = 20261208
N = 500
DATA = "data/public2025.csv"

TARGET = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "BK47_b", "A6", "A0", "C2A", "BNPL1", "S16_a"]

GENDER = {"Male": "man", "Female": "woman"}
AREA = {"Metro": "a metropolitan area", "Non-Metro": "a non-metropolitan area"}
# Income: SHED's own 7 bands, kept as asked (piece one used 4 bands drawn from rough marginals)
INCOME_GROUP = {  # 3 groups for the income analysis only; never shown to the model
    "Less than $10,000": "low", "$10,000 to $24,999": "low", "$25,000 to $49,999": "low",
    "$50,000 to $74,999": "middle", "$75,000 to $99,999": "middle",
    "$100,000 to $149,999": "high", "$150,000 or more": "high",
}
# Rich condition: plain-language versions of SHED's own answer labels
HOME = {
    "Owned or being bought by you or someone in your household": "owned or being bought by you or someone in your household",
    "Rented for cash": "rented",
    "Occupied without payment of cash rent": "lived in without paying rent",
}


def household(r):
    """Piece one's five household types, rebuilt from SHED's L0 items (who lives with you)."""
    partner, kids = r["L0_a"] == "Yes", r["L0_b"] == "Yes"
    others = any(r[k] == "Yes" for k in ("L0_c", "L0_d", "L0_e"))
    if partner and kids:
        return "lives with a spouse or partner and children under 18"
    if partner:
        return "lives with a spouse or partner, no children under 18 at home"
    if kids:
        return "single parent living with children under 18"
    if others:
        return "lives with adult family members or other people"
    return "lives alone"


def main():
    rows = list(csv.DictReader(open(DATA, encoding="utf-8")))
    rng = random.Random(SEED)
    sample = rng.sample(rows, N)
    personas, humans = [], []
    for i, r in enumerate(sample, 1):
        pid = f"S{i:03d}"
        personas.append(dict(
            persona_id=pid, shedid=r["shedid"],
            age=int(float(r["ppage"])), gender=GENDER[r["ppgender"]], region=r["ppreg4"],
            area=AREA[r["ppmsacat"]], income=r["ppinc7"], household=household(r),
            partner="yes" if r["L0_a"] == "Yes" else "no",
            # rich-condition fields (none of them are target items; see design.md for the leakage check)
            fin_wellbeing=r["B2"], emergency_fund=r["EF1"], home=HOME[r["pprent"]],
            education=r["ppeduc5"].replace("’", "'"), employment=r["ppemploy"], retirement_acct=r["K21_a"],
        ))
        humans.append(dict(persona_id=pid, shedid=r["shedid"], weight_pop=r["weight_pop"],
                           income_group=INCOME_GROUP[r["ppinc7"]],
                           **{k: r[k].replace("’", "'") for k in TARGET}))
    for name, out in (("personas.csv", personas), ("human_answers.csv", humans)):
        with open(name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=out[0].keys())
            w.writeheader()
            w.writerows(out)
    print(f"{len(personas)} personas written (seed {SEED}).")


if __name__ == "__main__":
    main()
