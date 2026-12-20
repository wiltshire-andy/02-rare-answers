"""Experiment 02: send each survey prompt to a local Ollama model as an independent, single-turn request.

Same setup as experiment 01's run_local.py (standard library only, no system prompt or chat history,
temperature 1.0 / top_p 1.0, a fixed seed per call, thinking off, resumable). Changes for experiment 02:
the reply has 11 answers plus a comment (parsed by shed_parse.py), a longer reply limit, and a larger
context window because the rich prompts are about 550 tokens.

Usage (PowerShell, from this folder):
  python run_local.py --model qwen3.5:9b --personas 20 --out pilot_qwen.csv        # pilot: 40 calls
  python run_local.py --model qwen3.5:9b --out results_qwen.csv                    # full: 1,000 calls
  add --conditions basic   (or rich) to run one condition only
  python run_local.py --model qwen3.5:9b --prompts prompts_odds.json --mode odds --out results_odds_qwen.csv   # 02b odds
  python run_local.py --model qwen3.5:9b --prompts prompts_nice.json --out results_nice_qwen.csv              # 02b ask nicely
"""
import argparse, csv, hashlib, json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # find shed_parse.py next to this script
from shed_parse import parse, QVARS  # noqa: E402
from odds_parse import parse_odds, COLUMNS as ODDS_COLUMNS  # noqa: E402

OLLAMA = "http://localhost:11434"
FIELDS = (["cell", "persona_id", "condition"] + QVARS +
          ["comment", "attempts", "parse_ok", "seed", "model", "model_digest", "temperature", "top_p",
           "raw_reply", "eval_tokens", "seconds", "timestamp_utc"])
ODDS_FIELDS = ["cell", "persona_id", "condition"] + ODDS_COLUMNS + FIELDS[3 + len(QVARS):]


def post(path, payload, timeout=300):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def model_digest(model):
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=10) as r:
            for m in json.loads(r.read().decode("utf-8")).get("models", []):
                if m.get("name") == model or m.get("model") == model:
                    return m.get("digest", "")[:16]
    except Exception:
        pass
    return ""


def seed_for(cell, attempt):
    return int(hashlib.sha256(f"{cell}|{attempt}".encode()).hexdigest()[:8], 16)


def ask(model, prompt, seed, temperature, top_p):
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
               "think": False,
               "options": {"temperature": temperature, "top_p": top_p, "seed": seed, "num_predict": 300,
                           "num_ctx": 2048}}
    try:
        resp = post("/api/chat", payload)
    except urllib.error.HTTPError as e:
        if e.code == 400:  # older Ollama or a model without a thinking mode
            payload.pop("think")
            resp = post("/api/chat", payload)
        else:
            raise
    text = resp.get("message", {}).get("content", "")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    return text, resp.get("eval_count", "")


def select(prompts, n_personas, conditions):
    if n_personas:
        keep = {f"S{i:03d}" for i in range(1, n_personas + 1)}
        prompts = [p for p in prompts if p["persona_id"] in keep]
    if conditions:
        wanted = set(conditions.split(","))
        prompts = [p for p in prompts if p["condition"] in wanted]
    return prompts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompts", default="prompts.json")
    ap.add_argument("--personas", type=int, default=0, help="only the first N personas (0 = all 500)")
    ap.add_argument("--conditions", default="", help="basic, rich, or basic,rich (default both)")
    ap.add_argument("--mode", default="answers", choices=["answers", "odds"],
                    help="answers = single answers (experiment 02); odds = chances 0 to 100 (02b)")
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--top_p", type=float, default=1.0)
    ap.add_argument("--max_attempts", type=int, default=3)
    a = ap.parse_args()

    try:
        urllib.request.urlopen(OLLAMA + "/api/tags", timeout=5)
    except Exception:
        sys.exit("Can't reach Ollama at localhost:11434. Is the Ollama app running?")

    prompts = select(json.load(open(a.prompts, encoding="utf-8")), a.personas, a.conditions)
    if prompts and (a.mode == "odds") != (prompts[0]["condition"] == "odds"):
        sys.exit("Mode and prompts don't match: use --mode odds with prompts_odds.json, and only with it.")
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8", newline="") as f:
            done = {r["cell"] for r in csv.DictReader(f)}
    todo = [p for p in prompts if p["cell"] not in done]
    digest = model_digest(a.model)
    print(f"Model {a.model} (digest {digest or 'unknown'}). {len(done)} already done, {len(todo)} to run.")

    new_file = not os.path.exists(a.out)
    with open(a.out, "a", encoding="utf-8", newline="") as f:
        parse_fn, cols, fields = ((parse_odds, ODDS_COLUMNS, ODDS_FIELDS) if a.mode == "odds"
                                  else (parse, QVARS, FIELDS))
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()
        durations = []
        for i, p in enumerate(todo, 1):
            t0 = time.time()
            for attempt in range(1, a.max_attempts + 1):
                seed = seed_for(p["cell"], attempt)
                text, toks = ask(a.model, p["prompt"], seed, a.temperature, a.top_p)
                answers, comment, ok = parse_fn(text)
                if ok:
                    break
            w.writerow(dict(cell=p["cell"], persona_id=p["persona_id"], condition=p["condition"],
                            **{v: answers.get(v, "") for v in cols}, comment=comment, attempts=attempt,
                            parse_ok=ok, seed=seed, model=a.model, model_digest=digest,
                            temperature=a.temperature, top_p=a.top_p, raw_reply=text, eval_tokens=toks,
                            seconds=round(time.time() - t0, 2),
                            timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds")))
            f.flush()
            durations.append(time.time() - t0)
            if i % 10 == 0 or i == len(todo):
                recent = sorted(durations[1:][-20:] or durations)
                rate = recent[len(recent) // 2]
                print(f"  {i}/{len(todo)} done, ~{rate:.1f}s each, ~{rate * (len(todo) - i) / 60:.0f} min left")
    print(f"Finished. Results in {a.out}")


if __name__ == "__main__":
    main()
