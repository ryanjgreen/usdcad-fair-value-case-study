# Context for Claude (read first)

This project was started in a claude.ai chat and handed off to Claude Code.
Everything decided so far is below. Keep this file updated as decisions are
made (append to "Decisions log").

## The case
An asset manager's case study, completed by Ryan Green.

Case: estimate USDCAD fair value from public data, explain its drivers, and test
whether a signal based on it makes money.

## Working principles
- Ryan must be able to rerun and explain every line and every choice. Keep
  code simple, readable, commented where the reasoning isn't obvious.
- Insight > complexity. Few, economically motivated drivers. No
  kitchen-sink regressions, no ML for its own sake.
- No look-ahead: walk-forward / rolling estimation for anything used in the
  backtest. Respect publication lags for monthly data (CPI etc.).
- Backtest must include transaction costs and carry (T-bill differential).
- Benchmarks: random walk (Meese-Rogoff bar), buy-and-hold, simple momentum.
- "No profit, well explained" is an acceptable answer per the brief.

## Original plan (2026-11-25; the outcome of each step is under Status)
1. Research (Ryan running a Grok literature scan; output to paste into
   notes/literature.md). Topics: BoC exchange-rate equation (Amano & van
   Norden + updates), BEER/FEER/PPP, sell-side USDCAD fair-value models,
   Meese-Rogoff, Chen-Rogoff 2003, Ferraro-Rogoff-Rossi 2015, FX value
   strategies (Asness-Moskowitz-Pedersen 2013, Menkhoff et al.), regime
   shifts in oil-CAD, 2025-26 tariff risk premium, underused data
   (CFTC COT, Baker-Bloom-Davis EPU/trade uncertainty, WCS-WTI, BCPI).
   Verify citations — models sometimes invent papers.
2. Turn research into 3-5 testable hypotheses -> notes/hypotheses.md.
   Candidates:
   H1 Driver regimes: oil dominated pre-~2015, rate spreads dominate
      2022-26, trade policy 2025-26. Test with rolling betas.
   H2 Current CAD discount vs fair value = trade/CUSMA risk premium; test
      by adding a policy-uncertainty index.
   H3 Positioning (CFTC COT) / WCS-WTI explain the weakened oil-CAD link.
   H4 Fair-value deviations mean-revert enough to trade after costs, or
      not (and why: non-stationary residuals, regime breaks, drivers move
      with spot / endogeneity).
3. data.py — pull + align.
4. model.py — baseline: log USDCAD ~ US-CA 2y spread + log oil (or BCPI
   energy) + VIX + broad USD; rolling window (e.g. 2-3y) re-estimated
   monthly; residual = spot - fair value. Diagnostics: cointegration
   (Engle-Granger / Johansen), residual half-life (AR(1)/OU), rolling betas.
   PPP / relative CPI as a long-run anchor (context only).
5. backtest.py — signal on residual z-score (e.g. enter |z|>1, exit at 0,
   stop/time-out), weekly rebalance, costs ~1-2 bp, carry included.
   Stats: Sharpe, hit rate, max drawdown, turnover, by-regime breakdown.
   Robustness: window length, thresholds, daily vs weekly; show it isn't
   cherry-picked.
6. analysis.ipynb -> charts/tables in output/.
7. Deliverable: leaning 10 slides (charts carry the quant work). Suggested
   flow: exec summary -> drivers & mechanism -> model & fit -> rolling
   betas/regimes -> current fair value vs spot -> signal design ->
   backtest results -> why it works/fails -> risks & next steps -> appendix.
8. Friday: independent cold review (Ryan plans to use ChatGPT as a skeptical
   PM to find weak assumptions and likely interview questions).

## Current backdrop (Nov 2026; re-verify before using in the deck)
- BoC hiked 25bp to 2.50% in late Oct 2026 (first hike after cutting to
  2.25% in Oct 2025); hawkish tone; markets pricing ~50bp more by April.
- Fed ~4.00%, on hold.
- USDCAD ~1.40 (holding near 1.40 support into the Oct BoC meeting).
- Oil elevated (Middle East war); energy-driven inflation.
- Scotiabank (Nov 5, 2026) bearish USDCAD: Q4-26 1.39, Q4-27 1.34.
- US-Canada trade / CUSMA review is a live risk.
Interesting angle (ORIGINAL, now contradicted): rates and oil both point to a stronger CAD, yet USDCAD
is ~1.40 -> the model likely shows CAD cheap vs drivers; is the gap a
trade-policy risk premium?
UPDATE 2026-11-25: Fed hiked Sep 2026, US-CA 2y spread widened to ~144bp, EURUSD fell;
rolling FV = 1.431 vs spot 1.432 (z +0.1). CAD is NOT cheap vs this model.
UPDATE review round 1: after dropping BCNE/slope (wrong-sign noise), spec (b) 260w
FV = 1.417, gap +1.1%, z +0.9 -> CAD mildly cheap, not a 2-sigma extreme.

## Data (data.py)
FRED: DEXCAUS, DGS2, DGS10, DTB3, DCOILWTICO, DCOILBRENTEU, VIXCLS,
DTWEXBGS, DTWEXAFEGS, DEXUSEU, SP500, CPIAUCSL, CPILFESL.
BoC Valet: FXUSDCAD, BD.CDN.2YR.DQ.YLD, BD.CDN.10YR.DQ.YLD, groups
BCPI_MONTHLY and CPI_MONTHLY. Series IDs untested on first write — if a
BoC series fails, use `python data.py --find <keyword>`.
Added later: Canada 3m T-bill (carry), CFTC TFF CAD positioning, Baker-Bloom-Davis EPU,
trade-policy uncertainty, Yahoo series and Dukascopy bid/ask (see notes/decisions.md).
Note: the claude.ai cloud sandbox could not reach FRED/BoC (network
allowlist); run data pulls from this machine.

## Status (final)
- [x] Data: data.py (FRED, Bank of Canada Valet, CFTC, Yahoo, policy-uncertainty indices),
      event calendars (build_events.py; shipped in data/events/), Dukascopy hourly bid/ask for
      9 FX pairs (intraday.py), optional IBKR daily bars (ib_fetch.py).
- [x] Literature scan -> notes/literature.md (citations verified 2026-11-25).
- [x] Hypotheses frozen 2026-11-25 (notes/hypotheses.md; choices in notes/decisions.md).
- [x] model.py: spec (b) 2y spread + WTI + EURUSD, rolling 260w, chosen in review round 1.
- [x] backtest.py: train + validation, then the 2023-26 holdout run once: all value variants
      lost (Sharpe -0.45/-0.44, GO -0.33/-0.10; buy-and-hold +0.53). h0_test.py: fair value
      explains but does not forecast.
- [x] Exploratory rounds (event study, ML walk-forward, exhaustion, gap diagnostics): nothing
      survives multiple-testing adjustment.
- [x] signal_lab.py: the fast-gap signal (S1) has a significant IC, but its pre-registered
      final-test gate was NOT met (2017-22 t = 1.84), so the final test was never run.
- [x] accel_lab.py side test (trials 56-57): nothing beyond S1. 57 strategy trials in total.
- [x] Two-page note (output/note/), submitted 2026-11-28 as Word + PDF.
- Not done, by decision: slides (the two-page note was the deliverable), analysis.ipynb
  (the scripts write their outputs directly), the slide chart set.

## Decisions log
- 2026-11-25: Python project (not Excel). Research-first, then hypotheses,
  then model. Deliverable leaning slides. Build moved from claude.ai chat
  to Claude Code in VS Code (it can reach the data sources).
- 2026-11-25: First data.py run clean, no ID fixes needed. Notes for model.py:
  monthly series are stamped at the END of the reference month (Oct CPI ->
  2026-10-31) but are released mid-following-month, so lag them by 1 month
  in the backtest. Last few daily rows are forward-filled where FRED lags
  (WTI/Brent to Nov 17, DEXCAUS to Nov 20). DTWEXBGS starts 2006, SP500
  only 2016+, FXUSDCAD 2017+. Live data shows USDCAD ~1.43 (not ~1.40),
  US 2y 4.63, CA 2y 3.24: re-check the "Current backdrop" section.
- 2026-11-25: Literature verified (see bottom of notes/literature.md). One real
  misattribution (Scotia Apr 2026 "fully accounts" includes oil shock type). Ignore the
  Grok "23 prior tests" base rate (not this project). Hypotheses drafted: H1 regimes
  (descriptive), H2 rolling-FV value (main), H3 tariff premium + EPU-gated value,
  H4 CFTC positioning (stretch), H0 null. Dropped Grok's daily oil and standalone carry.
- 2026-11-25: Steps 1-3 done (see notes/decisions.md for the 19 detailed choices).
  HY OAS on FRED only from 2023-11 -> BAA10Y used for the risk-off filter.
  Model: spread + dollar factor dominate 2023-26, oil faded; the 1.47 tops were
  not 2-sigma extremes (2020: z ~ +4 *before* the top = value run over by risk-off).
- 2026-11-25 review round 1: drivers cut to 2y spread + WTI + EURUSD; recommended
  rolling 260w (most stable betas; expanding = stale oil betas; no-EUR hides USD driver).
  2019 2-sigma cluster = Fed insurance cuts collapsed the 2y spread, spot didn't follow.
  No visible 2025 tariff premium in this model (2025 gaps negative).
- 2026-11-25 backtest (train+validation only): no variant significant; primary 2-sigma
  Sharpe +0.34 / -0.31; 1-sigma no-filter -0.04 / +1.05 (combined 0.47, p 0.11);
  filters hurt (value trades fight trend by construction); RW beats gap forecast;
  Engel-West: gaps close via FV moving to spot (~3/4 in 26w, half mechanical beta
  drift, half drivers, borderline), spot ~0. 2017 spread beta 0.22/pp (10x NEMO) =
  model-instability loss. Any exit change now = new trial (validation seen).
- 2026-11-25/26: holdout run once -> H1 rejected, H0 confirmed (same-week fundamentals
  MSPE 0.58 vs RW; lagged 1.02). Original holdout now SEEN: everything after is
  EXPLORATORY. Fresh final test window = 2025-01..2026-11, untouched until a final test
  is chosen (outcome: never run).
- 2026-11-26 exploratory: no post-event drift (best Holm p 0.52; labour reports t~2.2
  only); walk-forward logistic/ridge/GBT Sharpe 0.09/0.12/-0.07, hit ~50%, DSR <=0.20
  with 15 trials. Caught and fixed a Canada CPI calendar bug (StatCan WDS
  releaseTime re-stamped). MOVE skipped (not free); HY OAS excluded (2023+ only).
- 2026-11-26 round 2: exhaustion (TD9/RSI div) no edge (best 7 trades, DSR 0.05; Yahoo
  daily opens unreliable, Stooq blocked -> Dukascopy intraday = next step). FV residual
  NOT cointegrated full-sample (EG p 0.22, Johansen); ECM 90% closure 2.4y; partial
  coint R2_mr 0.37. WF2/WF3 + combo + rel-equity + MOVE/daily copper: DSR <= 0.13;
  combo = diluted buy&hold; Hau-Rey sign reversed. 39 strategy trials total.
- 2026-11-26 data phase: hourly Dukascopy clean (FRED 0.8 pip, IB 0.4 pip median); Yahoo
  CAD=X CLOSE is off by 32 pips median (the Part A distortion). IB: ib_async IB.connect()
  always requests positions -> use client.connectAsync only. 6C/DX futures unusable pre-2023.
- 2026-11-26 signal_lab S1-S3: S1 partial-coint (filtered AR part of gap) IC 0.11-0.16,
  NW t up to 3.6 at 1-4w, but z scaling by stationary sd -> 4 trades; S2 slow value
  fails (short in uptrend); S3 blend < value (momentum lost). 51 strategy trials.
- 2026-11-26 S1 follow-up: Kalman state verified filtered (fixed 1-week param leak);
  S1 beats plain reversal (t 3.25); S1a Sharpe 0.83 / 0.12 / 0.47 (2011-16 / 2017-22 /
  all); gate fails on 2017-22 IC t=1.84. 176 candidate ICs: none Holm-significant.
  55 strategy trials. Final test NOT run.
- 2026-11-26 final: S1 IC by year uneven (2015 .48, 2017 -.14, 2018 .40, 2021 .03);
  excluding 2020 or 2020-21 does not restore it; works better when |US-CA 2y| < 0.5pp in
  both halves; first-half vs second-half IC gap is within noise (t 1.15). Write-up figures
  made. No 2023+ data used; final test never run.
- 2026-11-26 note built (Palatino/newpx, 10pt, two-column). Brief-vs-file mismatches
  resolved in favour of files: spread beta 5.9%/100bp (not 2.2%); S1 IC 0.11-0.18, t<=3.3
  (corrected leak-free version, not 0.16/3.6); DSR 0.26 computed with 52 trials; spread
  'widest since 1997' unverifiable (data from 2005) -> 'top 2% of days since 2005'.
- 2026-11-27 accel side test (accel_lab.py, decisions #72, trials 56-57; 57 trials total):
  gap a4 IC NEGATIVE (2w -0.16 t-2.5 in 2011-16, ~0 in 2017-22) = the reversal S1 already
  captures; it adds nothing beyond S1 (t -1.4). FV a4 IC ~0. Trial 56 Sharpe -1.10/-0.22/-0.66,
  trial 57 -0.31/+0.26/-0.03; DSR ~0. No changes to the note.
- 2026-11-27 note v2 (trader voice): main_v1.tex = previous version. New title; 4 one-line
  takeaways; spread "most stable" -> "sign most consistent (always positive since 2011)"
  (rolling beta <0 only in 13 weeks of early 2010); 57 trials; "Why the gap is a weak signal"
  paragraph with episode counts checked vs bt_episodes/bt_holdout_episodes (12 |z|>=2
  episodes 2011-26, not "about six"; spot came back 4/6 spot-built vs 2/6 driver-built).
- 2026-11-27 note v3 (final structure, 6 sections; v2 saved as main_v2.tex): market-puzzle open
  (WTI $87.59 on 20 Nov), table + holdout trades/net (bt_holdout_results.csv), 2019 episode
  (model_summary.md, fair_value.csv: spread -7.4%, FV -5.9%, spot -2.2%; Oct-19 peak gap 5.5%
  halved by Jan-20, spot and FV ~half each - NOT mainly via FV), DSR corrected 0.25 -> 0.26
  (followup_results.csv 0.2616). Footnote and Clegg-Krauss source removed.
- 2026-11-27 note v4 (v3 saved as main_v3.tex): "S1" renamed "the fast-gap signal" in the note
  and fig4 title (writeup_figs.py; file name fig4_s1_ic kept); new takeaway 4 (IC sample is
  2013-22, not 2011-22: S1 needs 104w training); DXY reason for EURUSD; watch sentence dropped;
  new Next steps (flows/positioning, breadth, gap -> rate spread, live tracking).
- 2026-11-27 note v5: fast-gap signal effective start 2013 (first z 2012-12-28, s1_state_checked.csv);
  its 0.47 Sharpe/0.26 DSR/0.37 are computed over 2011-22 INCLUDING flat 2011-12 (83% days in market),
  so the note says so rather than relabelling them 2013-22. 2019 numbers rounded (FV ~6%, spot ~2%, z 2.8).
  TD-9 paragraph forced to the right column (\newpage).
- 2026-11-28 Word version: the case asked for a 2-page Word doc or slides -> submit main.docx, attach
  main.pdf as the exact-layout copy. main.docx now built by output/note/build_docx.py (python-docx,
  added to venv) as a real 2-column layout from main.tex (replaces pandoc). Font "Palatino Linotype"
  (Windows/Office); NOTE_FONT=Palatino builds a Mac preview. Verified 2 pages via Pages export only
  (no Word on this Mac). Table placed under Fig 2 in the docx; \newpage ignored in docx.
- 2026-12-02 public release (this repository): row-level Yahoo / Dukascopy / IBKR outputs removed
  and gitignored; the trial ledger frozen (re-runs write notes/lab_log_replays.csv); strategy_lab.py
  and the 1-minute engine in intraday.py removed (no result used them); unused backtest plotters
  removed; writeup_figs.py now writes to output/note/; the README carries the clarifications.
