# Why AI panels miss on uncommon answers, and how to fix it

Piece two of [The Test Cell](https://thetestcell.substack.com) by Andy Wiltshire.
Live page: https://wiltshire-andy.github.io/02-rare-answers/

I drew 500 real respondents from the Federal Reserve's 2025 Survey of Household Economics and Decisionmaking (SHED), gave each an AI twin, and asked the twins ten of the survey's questions. Asked for one answer each, Claude Sonnet's twins almost never reported the less common behaviors (payday loans, card fraud, crypto). Asked for a likelihood instead, with the yes/no answer then rolled from it, they came back close to the real totals. Of the two small local models, Gemma improved but had more misses than Sonnet, and qwen did not improve.

## Files

| Path | What it is |
| --- | --- |
| `index.html` | The page: one file, charts drawn in plain JavaScript, no libraries |
| `assets/` | Logo and favicons |
| `og-image.png` | Link-preview image |
| `code/` | Every script used, in run order below |
| `data/personas.csv` | The 500 twins' persona facts (core and rich), from each real person's SHED answers |
| `data/human_answers.csv` | The same 500 people's real answers to the ten questions, with survey weights |
| `data/prompts*.json` | Every prompt sent: single answer (`prompts.json`), elicit variation (`prompts_nice.json`), likelihood (`prompts_odds.json`) |
| `data/results_*.csv` | Raw model replies, one row per call: `results_{model}.csv` (single answer, core and rich), `results_nice_{model}.csv`, `results_odds_{model}.csv` |
| `data/rolled_panel_*.csv` | One seeded dice roll of each model's likelihoods into yes/no answers |
| `data/yardstick_predictions.csv` | The basic statistical model's predictions for the 500 people |
| `data/*item_results.csv`, `data/*summary.txt` | Scored results, as quoted in the piece |

The SHED public file itself is not included. Download `public2025.csv` from the [Federal Reserve's SHED data page](https://www.federalreserve.gov/consumerscommunities/shed_data.htm) and put it at `data/public2025.csv`.

## Reproducing

Run the scripts from one folder that holds the data files (the scripts read and write files like `personas.csv` in the working folder, and the SHED file at `data/public2025.csv`).

1. `make_personas.py`: draw the 500 people from the SHED file (fixed seed) and write `personas.csv` and `human_answers.csv`
2. `make_prompts.py`, `make_prompts_02b.py`: build the prompts
3. `run_sonnet_cli.py` (Claude Sonnet through Claude Code's non-interactive mode) and `run_local.py` (Gemma 4 E4B and qwen3.5 9B through Ollama): collect replies
4. `analyze.py`, `extra_analysis.py`: score the single-answer and elicit-variation runs
5. `yardstick.py`: fit the basic statistical model on the other 12,434 SHED respondents
6. `odds_parse.py`, `analyze_odds.py`, `extra_02b.py`: score the likelihood runs, roll the dice, rank people, and break fraud down by age

`shed_parse.py` is the shared reply parser the run and analysis scripts import.

Model replies vary from run to run, so a rerun will give close but not identical numbers.

## License
Code (everything in `code/`, and the scripts inside `index.html`): MIT. Text, charts and data (the page, `data/`): CC BY 4.0. See `LICENSE`. SHED data are published by the Board of Governors of the Federal Reserve System.
