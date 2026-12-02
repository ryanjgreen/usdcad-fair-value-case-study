# USDCAD fair value: an asset manager's case study

Case: estimate USDCAD fair value from public data, explain its drivers, and test whether a
signal based on it makes money.

**Headline.** A rolling three-driver model (the US–Canada 2-year spread, WTI oil and EURUSD
as a broad-dollar factor) explains where USDCAD trades, but the gap to fair value does not
make money. Both value strategies lost in the 2023–26 holdout (Sharpe −0.45 and −0.44,
against +0.53 for buy-and-hold). Gaps close mainly because fair value moves toward spot,
not the reverse. One short-horizon signal showed promise but failed a pre-registered
stability test, so it was never run out of sample. The two-page write-up is
[`output/note/Ryan_Green_USDCAD_Case_Study.pdf`](output/note/Ryan_Green_USDCAD_Case_Study.pdf)
(see [Clarifications](#clarifications) below).

## Setup

Python 3.13 (other recent versions should work).

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

Rebuilding the note's PDF also needs [Tectonic](https://tectonic-typesetting.github.io/), a
LaTeX engine. Its first run downloads the LaTeX packages and fonts it needs (internet access
required; it can take a few minutes); later runs use the local cache.

## Data

Market data is **not** in this repository (Dukascopy and Interactive Brokers data can't be
redistributed). The only data tracked is `data/events/`: date-only calendars of FOMC and Bank
of Canada decisions, US CPI, US payrolls, Canada CPI and the Canadian Labour Force Survey.
Rebuild the rest locally:

| Step | Command | Source | Login? |
|---|---|---|---|
| 1. Public macro and market series | `python data.py` | FRED, Bank of Canada Valet, CFTC, Yahoo Finance, policy-uncertainty indices | no (no API keys) |
| 2. FX bid/ask, hourly, 9 pairs, 2011+ | `python intraday.py pairs`, then `python intraday.py build_pairs` | Dukascopy public datafeed | no |
| 3. *Optional:* IBKR daily bars | `python ib_fetch.py head`, then `python ib_fetch.py fetch` | Interactive Brokers (TWS running locally with the API enabled on port 7497) | **yes, IBKR account** |

- `data.py` stops with a clear error if an event calendar is missing.
  `python build_events.py` re-downloads the FOMC, BoC and Canadian calendars. The US CPI and
  payroll calendars can't be re-downloaded (bls.gov blocks scripts); restore them from the repo.
- Step 3 is optional. `head` checks how much history IBKR has for each instrument; `fetch`
  saves daily bars to `data/raw/ib_*.csv`. Without them, two things change and nothing in the
  note does:
  - `intraday.py validate_hourly` skips the IBKR comparison;
  - `signal_lab.py candidates` skips the volume and EWC/SPY families (C5, C10a, C10b), so its
    Bonferroni count differs from the published table.

**Research lock.** 2011–2022 is the research window. Data from 2023 on is read only by the
one-time holdout (`backtest.py --holdout`) or with an explicit `--final` flag.

## Run order

| # | Command | What it does | Main outputs |
|---|---|---|---|
| 1 | `python model.py` | Rolling 260-week fair value, out of sample; diagnostics; spec comparison | `output/fair_value.csv`, `rolling_coefficients.csv`, `model_summary.md` |
| 2 | `python backtest.py` | Value strategy on the gap, with costs and carry, on train and validation data (`--holdout` scores 2023–26 once; `--dry-run` tests that code path on 2017–22) | `output/bt_*.csv` |
| 3 | `python h0_test.py` | Fair value vs a random walk: does it forecast, or only explain? | `output/h0_test.csv` |
| 4 | `python diagnostics.py` | Does the gap mean-revert? (cointegration, error correction, partial cointegration) | `output/diag_*.csv` |
| 5 | `python event_study.py` | Drift after rate surprises (exploratory) | `output/ex_event_study*.csv` |
| 6 | `python ml_walkforward.py v1` | Walk-forward machine-learning benchmark (exploratory) | `output/ex_ml_*.csv` |
| 7 | `python exhaustion.py` | DeMark TD-9 / RSI exhaustion in range regimes (exploratory) | `output/exh_*.csv`, `exhaustion_summary.md` |
| 8 | `python ml_walkforward.py wf2`, then `wf3` | Extended ML runs (exploratory) | `output/ex_ml_wf2_*`, `ex_ml_wf3_*` |
| 9 | `python intraday.py validate_hourly` | Data-quality report for the Dukascopy data | `output/validation_*.csv` (row-level tables go to the ignored `output/local/`) |
| 10 | `python signal_lab.py s1s3`, then `s1checks`, `followup`, `candidates`, `s1ledger` | Short-horizon signals on bid/ask data, including the fast-gap signal (`S1` in the code) | `output/signal_lab/` |
| 11 | `python s1_diagnostics.py` | Why the fast-gap signal weakened after 2016 | `output/signal_lab/s1_diagnostics_*` |
| 12 | `python accel_lab.py` | Gap-acceleration side test | `output/signal_lab/accel/` |
| 13 | `python writeup_figs.py` | The note's four figures (PDF for LaTeX, PNG for Word) | `output/note/fig*` |
| 14 | `cd output/note && python build_note.py` | Builds the note from `main.tex`: PDF with Tectonic, Word with `build_docx.py` | `output/note/main.pdf`, `main.docx` |

- **Trial ledger.** `notes/lab_log.csv` records all 57 strategy trials as they were run, and
  it is frozen. Re-running a logged batch reuses its trial numbers and writes its rows to
  `notes/lab_log_replays.csv` (gitignored) instead of appending.
- **Licensed rows.** Some scripts also write row-level Yahoo or Dukascopy tables (exhaustion
  trades, daily trial P&L). Those paths are gitignored.
- **Submitted note.** Steps 13–14 overwrite the figure files in `output/note/`. The note as
  submitted is `Ryan_Green_USDCAD_Case_Study.pdf` / `.docx`, and `main.tex` is its source.

## Where things are

- **Final note:** `output/note/` (PDF, Word, LaTeX source and figures).
- **Key results:** `output/model_summary.md`, `output/backtest_summary.md`,
  `output/exploratory_summary.md`, `output/exhaustion_summary.md`,
  `output/signal_lab/s1s3_summary.md`, and the CSVs next to them.
- **Research record:** `notes/hypotheses.md` (hypotheses fixed before testing),
  `notes/decisions.md` (modelling choices, written before each run), `notes/lab_log.csv`
  (the trial ledger), `notes/literature.md`, and an independent audit with responses
  (`notes/audit_chatgpt.md`, `notes/audit_response.md`).

## Clarifications

The note is left exactly as submitted. These points qualify it:

1. **The holdout protected the value-strategy rules, not model selection.** The model
   specification was chosen with data through 2026 visible, and 2023–24 was used in later
   exploratory work. Only the value strategy's trading rules were fixed before the 2023–26
   holdout was scored.
2. **The trial ledger was partly written after the fact.** The rules for each test were
   decided before running it. But the ledger's first 39 entries were written up afterwards,
   and comparable deflated Sharpes are missing for trials 1–12. Trials 13–39 have deflated
   Sharpes in their own result files, not in the ledger.
3. **The fast-gap signal's 2-week horizon was chosen after seeing its first results.**
4. **Gap closure has two versions.**
   - The 0.73 in the note is for the rolling fair-value estimate. With betas frozen, fair
     value's own move is 0.37 (t = 1.8) (`output/bt_engel_west.csv`, 26 weeks).
   - The "about a third mean-reverts" share is 37% for the static full-sample residual. For
     the rolling residual it is 62%.
5. **Two numbers have specific sources.**
   - USDCAD 1.432 is the New York noon rate (FRED DEXCAUS) for 20 November 2026.
   - The 0.37 Sharpe with fills delayed past the Fed's H.10 release came from the
     independent audit (`notes/audit_chatgpt.md`, C2), not from a script in this repository.

Built with AI coding tools under my direction; `CLAUDE.md` and `notes/decisions.md` are the
record of how.
