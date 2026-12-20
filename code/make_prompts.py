"""Experiment 02: build one survey prompt per persona per condition (500 x basic/rich = 1,000).

Standard library only. Run from this folder:  python make_prompts.py
Reads personas.csv (never human_answers.csv). Writes prompts.json.

Question text is SHED 2025's own wording, from the codebook and the questionnaire in appendix A
of the Fed's 2025 report, in SHED's order. SHED inserts "and/or your spouse or partner" for
respondents living with a spouse or partner (L0_a = Yes); so do we. BK47_b is asked but not scored:
BK47's lead-in says "either of the following", so both parts are kept to leave the wording intact.
"""
import csv, json

SURVEY_INTRO = ("You are taking part in a survey about household finances. "
                "Answer as the person described below would, based on their circumstances.")

# BNPL1's note on what counts as Buy Now, Pay Later, verbatim from appendix A (from the questionnaire appendix).
BNPL_NOTE = ('Buy Now, Pay Later lets you pay part of the price upfront and pay the rest over time. '
             'It is sometimes called a "pay in four" service.\n'
             'We are not asking about purchases made directly with credit cards, layaway, or rent-to-own services.')

QUESTIONS = """Q1. Do you{sp_brk} currently have a checking, savings, or money market account?
Answer: Yes or No

In the past 12 months, did you{sp_par}:
Q2. Purchase a money order from a place other than a bank?
Q3. Cash a check at a place other than a bank?
Q4. Take out a payday loan or payday advance?
Answer each: Yes or No

In the past year, have you personally experienced either of the following fraud or scams involving your money?
Q5. Credit card fraud or scam
Q6. Other financial fraud or scam
Answer each: Yes or No

Q7. If you were to apply for a credit card today, how confident are you that your application would be approved?
1 = Very confident, 2 = Somewhat confident, 3 = Not confident, 4 = Don't know

Q8. In the past 12 months have you applied for any credit (such as a credit card, higher credit card limit, mortgage, refinance, student loan, personal loan, or other loan)?
Answer: Yes or No

Q9. Do you currently have at least one credit card? Please do not include debit cards or prepaid cards.
Answer: Yes or No

Q10. In the past year, have you used a "Buy Now, Pay Later" service to buy something?{bnpl_note}
Answer: Yes or No

In the past year, have you done the following with cryptocurrency, such as Bitcoin or Ethereum?
Q11. Bought cryptocurrency or held as an investment
Answer: Yes or No"""

REPLY_FORMAT = """Reply with exactly these 12 lines and nothing else:
Q1: <Yes or No>
Q2: <Yes or No>
Q3: <Yes or No>
Q4: <Yes or No>
Q5: <Yes or No>
Q6: <Yes or No>
Q7: <1, 2, 3 or 4>
Q8: <Yes or No>
Q9: <Yes or No>
Q10: <Yes or No>
Q11: <Yes or No>
COMMENT: <one sentence on what shaped your answers>"""


def about(p):
    return (f"About you: {p['age']}-year-old {p['gender']}, lives in {p['area']} in the {p['region']}, "
            f"household income {p['income']}, {p['household']}.")


def more_about(p):
    return ("More about you:\n"
            f"- How you are managing financially these days: {p['fin_wellbeing']}\n"
            f"- Have set aside emergency or rainy day funds that would cover your expenses for 3 months: {p['emergency_fund']}\n"
            f"- Your home is {p['home']}\n"
            f"- Education: {p['education']}\n"
            f"- Employment: {p['employment']}\n"
            f"- Have a retirement savings account, such as a 401(k) plan through an employer, IRA or Roth IRA: {p['retirement_acct']}")


def build(p, condition):
    partner = p["partner"] == "yes"
    q = QUESTIONS.format(sp_brk=" and/or your spouse or partner" if partner else "",
                         sp_par=" (and/or your spouse or partner)" if partner else "",
                         bnpl_note=("\n" + BNPL_NOTE) if BNPL_NOTE else "")
    parts = [SURVEY_INTRO, about(p)]
    if condition == "rich":
        parts.append(more_about(p))
    parts += ["Please answer each question.", q, REPLY_FORMAT]
    return "\n\n".join(parts)


def main():
    personas = list(csv.DictReader(open("personas.csv", encoding="utf-8")))
    out = []
    for p in personas:
        for cond in ("basic", "rich"):
            out.append(dict(cell=f"{p['persona_id']}-{cond}", persona_id=p["persona_id"], condition=cond,
                            prompt=build(p, cond)))
    json.dump(out, open("prompts.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"{len(out)} prompts written{'' if BNPL_NOTE else ' (BNPL note still empty)'}.")


if __name__ == "__main__":
    main()
