"""Experiment 02b: parse odds replies. Standard library only.

parse_odds(text) returns (odds, comment, ok). odds maps a column name to a chance from 0 to 100:
  p_BK1 ... p_S16_a   chance the answer is Yes (10 yes/no questions)
  p_A6_very, p_A6_somewhat, p_A6_not, p_A6_dk   the four Q7 chances, rescaled to add to 100
ok is True only if all 11 questions have valid values and Q7's four chances add to 90 to 110 before rescaling.
"""
import re

YN = ["BK1", "BK2_a", "BK2_b", "BK2_c", "BK47_a", "BK47_b", None, "A0", "C2A", "BNPL1", "S16_a"]  # None = Q7 (A6)
A6_COLS = ["p_A6_very", "p_A6_somewhat", "p_A6_not", "p_A6_dk"]
COLUMNS = [f"p_{v}" for v in YN if v] + A6_COLS
LINE = re.compile(r"^\W*Q\s*(\d{1,2})\s*[:.)\-]\s*\**\s*(.+)$", re.IGNORECASE | re.MULTILINE)
NUM = re.compile(r"(\d+(?:\.\d+)?)\s*%?")
LABELED = re.compile(r"\b([1-4])\s*[:=)]\s*(\d+(?:\.\d+)?)")
COMMENT = re.compile(r"COMMENT:\s*\**\s*(.+)", re.IGNORECASE | re.DOTALL)


def parse_odds(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    odds, seen = {}, set()
    for num, rest in LINE.findall(text):
        i = int(num) - 1
        if not 0 <= i < len(YN) or i in seen:
            continue
        nums = [float(x) for x in NUM.findall(rest)]
        if YN[i] is None:  # Q7: four chances, plain ("60, 25, 10, 5") or labeled ("1: 60%, 2: 25%, ...")
            labeled = LABELED.findall(rest)
            if len(labeled) == 4 and [k for k, _ in labeled] == ["1", "2", "3", "4"]:
                nums = [float(x) for _, x in labeled]
            if len(nums) >= 4 and all(0 <= x <= 100 for x in nums[:4]) and 90 <= sum(nums[:4]) <= 110:
                total = sum(nums[:4])
                for col, x in zip(A6_COLS, nums[:4]):
                    odds[col] = round(100 * x / total, 2)
                seen.add(i)
        elif nums and 0 <= nums[0] <= 100:
            odds[f"p_{YN[i]}"] = nums[0]
            seen.add(i)
    m = COMMENT.search(text)
    comment = " ".join(m.group(1).split()) if m else ""
    return odds, comment, len(seen) == len(YN)
