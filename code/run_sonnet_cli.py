"""Experiment 02: send each survey prompt to Claude Sonnet through Claude Code's non-interactive mode
(claude -p), one independent single-turn call per prompt, on your Claude subscription.

Same setup as experiment 01's run_sonnet_cli.py: Claude Code's system prompt replaced by one neutral
line, all tools, skills and MCP servers off, run from an empty folder, no session saved, token usage
recorded, resumable. No seed or temperature control (Claude Code doesn't expose them).
Change for experiment 02: the reply has 11 answers plus a comment, parsed by shed_parse.py.

Usage (PowerShell, from this folder):
  python run_sonnet_cli.py --personas 20 --out pilot_sonnet.csv        # pilot: 40 calls
  python run_sonnet_cli.py --out results_sonnet.csv                    # full: 1,000 calls
  add --conditions basic   (or rich) to run one condition only
  python run_sonnet_cli.py --prompts prompts_odds.json --mode odds --out results_odds_sonnet.csv   # 02b odds
  python run_sonnet_cli.py --prompts prompts_nice.json --out results_nice_sonnet.csv              # 02b ask nicely
"""
import argparse, csv, json, os, shutil, subprocess, sys, time
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # find shed_parse.py next to this script
from shed_parse import parse, QVARS  # noqa: E402
from odds_parse import parse_odds, COLUMNS as ODDS_COLUMNS  # noqa: E402

SYSTEM = "Respond to the user's message."
FIELDS = (["cell", "persona_id", "condition"] + QVARS +
          ["comment", "attempts", "parse_ok", "model_requested", "models_used", "input_tokens",
           "cache_creation_tokens", "cache_read_tokens", "output_tokens", "cost_estimate_usd",
           "raw_reply", "seconds", "timestamp_utc"])
ODDS_FIELDS = ["cell", "persona_id", "condition"] + ODDS_COLUMNS + FIELDS[3 + len(QVARS):]


def ask(claude, prompt, model, workdir):
    cmd = [claude, "-p", "--model", model, "--system-prompt", SYSTEM, "--tools", "",
           "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
           "--max-turns", "1", "--output-format", "json"]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                       cwd=workdir, timeout=300)
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude returned non-JSON output (exit {r.returncode}):\n{r.stdout[:500]}\n{r.stderr[:500]}")
    if out.get("is_error"):
        raise RuntimeError(f"claude reported an error: {str(out.get('result'))[:500]}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompts", default="prompts.json")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--personas", type=int, default=0, help="only the first N personas (0 = all 500)")
    ap.add_argument("--conditions", default="", help="basic, rich, or basic,rich (default both)")
    ap.add_argument("--mode", default="answers", choices=["answers", "odds"],
                    help="answers = single answers (experiment 02); odds = chances 0 to 100 (02b)")
    ap.add_argument("--max_attempts", type=int, default=3)
    a = ap.parse_args()

    claude = shutil.which("claude")
    if not claude:
        sys.exit("Can't find the 'claude' command. Is Claude Code installed, and does 'claude --version' work in this window?")
    workdir = os.path.abspath("_empty_cwd")
    os.makedirs(workdir, exist_ok=True)

    prompts = json.load(open(a.prompts, encoding="utf-8"))
    if a.personas:
        keep = {f"S{i:03d}" for i in range(1, a.personas + 1)}
        prompts = [p for p in prompts if p["persona_id"] in keep]
    if a.conditions:
        wanted = set(a.conditions.split(","))
        prompts = [p for p in prompts if p["condition"] in wanted]
    if prompts and (a.mode == "odds") != (prompts[0]["condition"] == "odds"):
        sys.exit("Mode and prompts don't match: use --mode odds with prompts_odds.json, and only with it.")

    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8", newline="") as f:
            done = {r["cell"] for r in csv.DictReader(f)}
    todo = [p for p in prompts if p["cell"] not in done]
    print(f"Model {a.model} via {claude}. {len(done)} already done, {len(todo)} to run.")

    new_file = not os.path.exists(a.out)
    with open(a.out, "a", encoding="utf-8", newline="") as f:
        parse_fn, cols, fields = ((parse_odds, ODDS_COLUMNS, ODDS_FIELDS) if a.mode == "odds"
                                  else (parse, QVARS, FIELDS))
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()
        for i, p in enumerate(todo, 1):
            t0 = time.time()
            for attempt in range(1, a.max_attempts + 1):
                out = ask(claude, p["prompt"], a.model, workdir)
                text = (out.get("result") or "").strip()
                answers, comment, ok = parse_fn(text)
                if ok:
                    break
            u = out.get("usage", {}) or {}
            w.writerow(dict(cell=p["cell"], persona_id=p["persona_id"], condition=p["condition"],
                            **{v: answers.get(v, "") for v in cols}, comment=comment, attempts=attempt,
                            parse_ok=ok, model_requested=a.model,
                            models_used=";".join((out.get("modelUsage") or {}).keys()),
                            input_tokens=u.get("input_tokens", ""),
                            cache_creation_tokens=u.get("cache_creation_input_tokens", ""),
                            cache_read_tokens=u.get("cache_read_input_tokens", ""),
                            output_tokens=u.get("output_tokens", ""),
                            cost_estimate_usd=out.get("total_cost_usd", ""), raw_reply=text,
                            seconds=round(time.time() - t0, 2),
                            timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds")))
            f.flush()
            if i == 1 or i % 10 == 0 or i == len(todo):
                tok = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                print(f"  {i}/{len(todo)} done; last call used {tok} input tokens, {u.get('output_tokens', '?')} output")
    print(f"Finished. Results in {a.out}")


if __name__ == "__main__":
    main()
