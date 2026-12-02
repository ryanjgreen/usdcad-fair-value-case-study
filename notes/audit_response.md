# Response to the independent audit (notes/audit_chatgpt.md), 2026-11-26

No research was re-run and no trial result was changed. The note (output/note/main.tex, .pdf,
.docx) was reworded; dated correction blocks were added to the top of output/model_summary.md,
backtest_summary.md, exploratory_summary.md, exhaustion_summary.md and
signal_lab/s1s3_summary.md. One reporting bug (M3) was fixed in code.

Status key:
- **Fixed:** code or output corrected.
- **Reworded:** the claim is changed in the note or summaries.
- **Limitation:** accepted and disclosed, not fixed.
- **N/A:** not applicable.

## Critical

| ID | Status | Response |
|---|---|---|
| C1 | **Reworded + limitation** | The note now says the holdout protected the trading rules, not model selection: spec choices had seen data through 2026, and later exploratory work (ML, events, exhaustion, partial cointegration) used 2023-24. S1 P&L never touched 2023+. "Used once" is restricted to value-strategy scoring. Exact access counts cannot be certified, and the first 39 ledger rows are backfilled. A genuinely prospective period is required for confirmation. |
| C2 | **Reworded + limitation** | The note reports the audit's publication-delay check: fills moved to after the H.10 release give S1a Sharpe 0.47 → 0.37 and 2-week IC t 3.3 → 2.6. The text states that public data are a historical proxy for what was available live. WTI and other release timestamps are not verified. |
| C3 | **Reworded** | Net closure is now 0.62 per unit of gap (95% CI 0.39-0.85), with FV +0.73 and spot +0.11 (slightly widening, not significant), and the text says this is not causal. The 37% is labelled as the static full-sample residual (rolling: 62%; 36-40% with the observation-noise term handled). |
| C4 | **Reworded** | "Dollar dominant since 2019" is removed. The note now says oil's raw beta fell (−0.16 → −0.06), EURUSD's turned more negative, the spread's is the most stable, and with correlated drivers there is no clean ranking. The title, subtitle, first takeaway and Figure 1 caption are changed to match. |

## Major

| ID | Status | Response |
|---|---|---|
| M1 | **Reworded** | H0 is framed as contemporaneous explanation vs an executable forecast ("fit is not forecasting"), and "stationarity is not established". Out-of-window tracking error, integration orders and ECM intervals are not added: limitation. |
| M2 | **Reworded** | The note says S1 adds information beyond price reversal (t 3.2) **and** beyond the raw-gap 2-week change (t ≈ 2.3 controlling for it): "useful, not unique". The legacy S1 summary is marked SUPERSEDED, the 2-week horizon is disclosed as chosen after it had been seen, and the failed gate is kept. |
| M3 | **Fixed** | `signal_lab.py`: `run_positions` gains attribution columns (net unchanged); new `trade_ledger` starts a trade at every entry and reversal and splits old- and new-side flows; new `directional_accuracy` uses the underlying return; `strategy_report` uses both. `s1ledger` batch results are in output/signal_lab/s1_trade_attribution_corrected.csv. **S1a directional accuracy 55.3% of 519 weeks** (was 50.6%); 141 trades (unchanged). **S1b: 77 trades, 58.4% winners** (was 69 / 58.0%). Aggregate Sharpes unchanged (asserted to 1e-9); ledger P&L reconciles to daily net P&L over 2011-22. |
| M4 | **Reworded + limitation** | The note now says "deflated ≈ 0.25" (0.249-0.262 depending on the trial-set convention). There is no frozen variance convention, no dependence adjustment and no bootstrap: limitation. |
| M5 | **Limitation** | Disclosed in backtest_summary.md: trades straddling period boundaries change the validation hit rate (91% → 82%) and benchmark Sharpes. The S1 half-difference t is approximate and assumes independent halves. |
| M6 | **Limitation** | Release lags are uniform approximations with no vintages. CFTC inferred stamps include the postponed 17 Feb 2023 report. Primary spec (b) has no monthly regressor, and F1 was excluded from the holdout variants. |
| M7 | **Reworded** | The note says "drift after rate surprises (none detected)" instead of "priced the same day". exploratory_summary.md discloses the noon-to-noon window and the 30 sub-1e-8 bp signed rows. |
| M8 | **Limitation** | Disclosed in exhaustion_summary.md: same-close EMA fills, breakeven after a gap, unordered intrabar touches, 128.7× exposure on a 0.8-pip stop. Trials are kept as historical. |
| M9 | **N/A / limitation** | The minute engine (strategy_lab.py) was never used for any published result. Its forward-looking spike flag is noted; don't use it without fixing. |
| M10 | **Limitation** | Mixed financing and day-count conventions, stress Sharpe on base volatility, additive drawdown, and the vol-target unit multiplier (S2 6m realised 7.9% vs a "5%" target) are accepted and disclosed here. Results unchanged. |

## Minor

| Topic | Status | Response |
|---|---|---|
| CA CPI calendar | **Limitation** | The rebuild is sound for Mar 2012-Nov 2024. The 2011 gap is not recovered, and the "167 WDS dates" description in decisions.md is obsolete (superseded by #39 and the rebuild). |
| Reference price agreement | **Limitation** | The BoC comparison is approximate (different sampling). The Yahoo open/close mismatch files share a name, so the close detail was overwritten. |
| IC horizons / multiplicity labels | **Limitation** | N/h is a rough count, not an effective sample size. The candidate Holm groups were 12 (C10 split), with minimum family p = 0.087. |
| Summary precision | **Reworded** | The frozen-beta FV change (+1.7%) vs the actual rolling change (+2.35%) is noted in model_summary.md. The spread is dated "1.39 pp on 26 Nov" in the note. Legacy vol-scaling claims are corrected in s1s3_summary.md. |
| Warm-up denominators / z definition | **Limitation** | z is a gap from zero in historical-SD units, not demeaned. Effective start dates: S1 from 2012-12-28 (the note labels it 2013-16). |
| Untested narrative claims | **Reworded** | WCS and ownership are labelled "context, not tested here"; the US net-exporter claim is removed; the 2017 link is labelled "an untested link"; VIX/spread splits are cut from the note. |
| Reproducibility | **Fixed (partly)** | `git init` with a first commit of the current state, and requirements.txt pinned to the installed versions. Input hashes, vintages and immutable run manifests are not added: limitation. |
| Other evidence limits (calendars, GO ratio, logistic 0.09, DSR ceiling) | **Limitation** | Acknowledged. The logistic Sharpe is 0.085 (corrected in exploratory_summary.md). The "DSR ceiling 0.20" statement lacks comparable scores for trials 1-12. |
