"""Experiment 02b: build the prompts for the two follow-up conditions (rich personas only).

Standard library only. Run from this folder:  python make_prompts_02b.py
Reuses make_prompts.py (same intro, persona text, SHED questions and BNPL note), changing one thing each:

  odds  -> the twin gives the chance (0 to 100) that its answer is Yes, instead of a single answer.
           Writes prompts_odds.json (500 prompts).
  nice  -> single answers as in experiment 02, plus one line saying real people don't always fit their
           profile (the "ask nicely" fix). Writes prompts_nice.json (500 prompts).
"""
import csv, json
from make_prompts import SURVEY_INTRO, QUESTIONS, BNPL_NOTE, REPLY_FORMAT, about, more_about

ODDS_INSTRUCTION = ("We only know a little about you, so for each question give the chance (0 to 100) "
                    "that your answer is Yes. For Q7, give the chance of each of the four answers instead.")

ODDS_FORMAT = """Reply with exactly these 12 lines and nothing else:
Q1: <chance of Yes, 0 to 100>
Q2: <chance of Yes, 0 to 100>
Q3: <chance of Yes, 0 to 100>
Q4: <chance of Yes, 0 to 100>
Q5: <chance of Yes, 0 to 100>
Q6: <chance of Yes, 0 to 100>
Q7: <chances of answers 1, 2, 3 and 4, separated by commas, adding to 100>
Q8: <chance of Yes, 0 to 100>
Q9: <chance of Yes, 0 to 100>
Q10: <chance of Yes, 0 to 100>
Q11: <chance of Yes, 0 to 100>
COMMENT: <one sentence on what shaped your answers>"""

NICE_LINE = "Real people don't always fit their profile; some have unexpected circumstances."


def questions(p):
    partner = p["partner"] == "yes"
    return QUESTIONS.format(sp_brk=" and/or your spouse or partner" if partner else "",
                            sp_par=" (and/or your spouse or partner)" if partner else "",
                            bnpl_note=("\n" + BNPL_NOTE) if BNPL_NOTE else "")


def build(p, condition):
    parts = [SURVEY_INTRO, about(p), more_about(p)]
    if condition == "odds":
        parts += [ODDS_INSTRUCTION, questions(p), ODDS_FORMAT]
    else:  # nice
        parts += [NICE_LINE, "Please answer each question.", questions(p), REPLY_FORMAT]
    return "\n\n".join(parts)


def main():
    personas = list(csv.DictReader(open("personas.csv", encoding="utf-8")))
    for cond in ("odds", "nice"):
        out = [dict(cell=f"{p['persona_id']}-{cond}", persona_id=p["persona_id"], condition=cond,
                    prompt=build(p, cond)) for p in personas]
        json.dump(out, open(f"prompts_{cond}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(f"prompts_{cond}.json: {len(out)} prompts")


if __name__ == "__main__":
    main()
