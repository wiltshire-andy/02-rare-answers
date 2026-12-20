"""Shared parsing for experiment 02 replies. Standard library only.

parse(text) returns (answers, comment, ok). answers maps SHED variable -> answer in SHED's labels
("Yes"/"No"; A6 as "Very confident" etc.). ok is True only if all 11 questions have a valid answer.
"""
import re

QVARS = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "BK47_b", "A6", "A0", "C2A", "BNPL1", "S16_a"]
A6_LABELS = {"1": "Very confident", "2": "Somewhat confident", "3": "Not confident", "4": "Don't know"}
LINE = re.compile(r"^\W*Q\s*(\d{1,2})\s*[:.)\-]\s*\**\s*(yes|no|[1-4])\b", re.IGNORECASE | re.MULTILINE)
COMMENT = re.compile(r"COMMENT:\s*\**\s*(.+)", re.IGNORECASE | re.DOTALL)


def parse(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    answers = {}
    for num, val in LINE.findall(text):
        i = int(num) - 1
        if not 0 <= i < len(QVARS) or QVARS[i] in answers:
            continue  # out of range, or a repeat: keep the first answer given
        var, val = QVARS[i], val.lower()
        if var == "A6":
            if val in A6_LABELS:
                answers[var] = A6_LABELS[val]
        elif val in ("yes", "no"):
            answers[var] = val.capitalize()
    m = COMMENT.search(text)
    comment = " ".join(m.group(1).split()) if m else ""
    return answers, comment, len(answers) == len(QVARS)
