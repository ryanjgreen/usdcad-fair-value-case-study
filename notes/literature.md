USDCAD Fair Value: Driver Map, Evidence, Testable Hypotheses
Prepared for Ryan Green, an asset manager's case study. Compiled 2026-11-25 (PT). Sign convention throughout: USDCAD up = CAD weaker. Labels: [FACT] = sourced, [OWN] = my own computation on public data (in-sample, illustrative, not a backtest), [INTERP] = interpretation, [UNVERIFIED] = could not confirm from a primary or fetched source. All market data pulled 2026-11-25 from FRED API, BoC Valet, CFTC Socrata and the Alberta Economic Data API. Raw JSON saved under /workspace/.../data/.

A. Exec summary (8 bullets)
Fair-value models explain levels, not next month. No structural model reliably beats a driftless random walk out of sample on MSE (Meese-Rogoff 1983; Cheung-Chinn-Pascual-Zhang 2019; Rossi 2013: "it depends"). BoC's own staff note (Berg-Guérin-Imura 2016) finds commodity prices beat the RW for CAD only with realized, contemporaneous fundamentals; lagged values "did not typically improve" on the RW. That is the core reason a FV signal may not trade.
Mean reversion to FV is real but slow. BoC's NEMO equation: ~4.5 years to close 90% of a gap, ~2/3 closed after two years. Rogoff (1996) consensus PPP half-life: 3-5 years. A 4-12 week trading horizon sits mostly inside noise.
The oil channel has decayed; rates now dominate. [OWN] Weekly beta of USDCAD to WTI: about -1.2% per 10% oil in 2005-2014, -0.3% in 2022-2024, about 0.0% in 2025-2026; 2y-spread beta about +0.4% per 10bp in 2025-2026. Year on year to 2026-11-20: WTI up about 49% ($60.07 to $89.53), yet USDCAD higher (1.4092 to 1.4323). Scotia Economics (Apr 2026) attributes the decoupling to supply-driven oil shocks plus rate differentials and USD moves; Alberta Central (c. 2024) attributes it to lower reinvestment and more foreign ownership of oil-sands cash flows.
Tariff risk premium is measurable but model-dependent. ING estimated about 2% in Dec 2024 and about 4% in Feb 2025 of USDCAD not explained by rates, equities or commodities. BoC (Jan 2025 MPR) confirmed a rising FX risk premium but says it is "very difficult" to separate from long-run repricing. [OWN] Current residual from a simple spread/oil/USD/VIX level model: +1.2% (USD rich), z about 1.0.
Sell-side FV today is close to spot. Scotia (Osborne/Theoret, 2026-11-25): FV 1.4236; 2y-spread-only FV 1.4076; spot about 1.43. No other bank's published FV model could be verified publicly; bank forecasts for Q4 2026 span 1.37 (Scotia) to 1.45 (RBC) per a secondary aggregator.
Backdrop check (as of 2026-11-25): BoC 2.50% after a 25bp hike announced Oct 28, 2026: TRUE. Fed 3.75-4.00% (hiked Sep 16, 2026): TRUE. USDCAD about 1.40: STALE, it was about 1.40 in late Oct; spot now 1.43. Oil elevated on Middle East conflict: TRUE (WTI $89.53 on Nov 17 vs $60 a year ago; BoC calls the conflict 8 months old). CUSMA review live: TRUE (joint review convened Jul 1, 2026; no 16-year extension confirmed; annual reviews; US-Canada talks ongoing).
Positioning is a contemporaneous, not leading, indicator in the best public study (Klitgaard-Weir 2004: weekly speculator position changes give about 75% directional hit rate in the same week). Current CFTC: leveraged funds net short about 72k CAD contracts (as of Tue Nov 17, released Fri Nov 20).
Prior for the backtest: expect the null. Value/momentum factors earn Sharpe about 0.3-0.5 cross-sectionally across 10+ currencies (Asness-Moskowitz-Pedersen 2013; Menkhoff et al. 2017); a single pair loses that diversification. With 23 prior frozen tests at 0/23 after Holm, a strong result on one pair should be treated as overfit until it survives an untouched 2023-2026 holdout.
B. Findings table
In/OOS: IS = in-sample fit; OOS-fit = pseudo out-of-sample using realized (contemporaneous) fundamentals, not tradable; OOS = true forecast with lagged info.

Paper/Source	Year	Finding	Sample	Horizon	In/OOS	Link
Meese & Rogoff, JIE 14	1983	Structural models do not beat random walk forecasts of major USD rates	1970s float	1-12m	OOS	https://doi.org/10.1016/0022-1996(83)90017-X
Rossi, JEL 51(4)	2013	Predictability "depends" on predictor, horizon, sample, model, evaluation; most apparent with Taylor-rule or NFA predictors, linear models, few parameters; RW without drift toughest benchmark	Survey + own G10 analysis	multiple	OOS	https://doi.org/10.1257/jel.51.4.1063
Chen & Rogoff, JIE 60	2003	USD commodity export prices have strong, stable effect on AUD/NZD real rates; Canada weaker; after controlling for commodities a PPP puzzle remains in the residual. Half-life figures: [UNVERIFIED], full text blocked to me	AUS, CAN, NZ post-float, quarterly	long-run	IS	https://doi.org/10.1016/S0022-1996(02)00072-7 ; WP abstract https://ideas.repec.org/p/imf/imfwpa/2002-027.html
Chen, Rogoff & Rossi, QJE 125	2010	Commodity-currency FX predicts commodity prices IS and OOS; reverse (commodities forecasting FX) "notably less robust"	AUS, CAN, NZ, CHL, ZAF	quarterly	IS + OOS	https://doi.org/10.1162/qjec.2010.125.3.1145
Ferraro, Rogoff & Rossi, JIMF 54	2015	Little systematic oil-CAD relation at monthly/quarterly; robust at daily with realized oil; with lagged oil, predictive ability is "ephemeral", appearing mostly after allowing for instabilities (Fluctuation test)	CAD/USD daily, monthly, quarterly	1d to 1q	OOS-fit and OOS	https://doi.org/10.1016/j.jimonfin.2015.03.001 ; WP https://www.nber.org/papers/w17998
Engel & West, JPE 113	2005	Near-random-walk FX is consistent with present-value models when fundamentals are I(1) and discount factor near 1; FX helps predict fundamentals	G7 vs USD	quarterly	IS (Granger)	https://doi.org/10.1086/429137
Engel, Mark & West, NBER Macro Annual	2007	"Beating a random walk" is too strong a criterion; panel and long-horizon estimation raise OOS power	panel	long horizon	OOS	https://www.nber.org/papers/w13318
Engel & Wu, NBER WP 32808	2024	Model with real rates, expected inflation, US trade balance, global risk/liquidity fits USD vs G10 "very well" in the 21st century; fit poor 1970s to early 1990s, improving almost monotonically since	USD vs G10	monthly	IS (fit stats)	https://www.nber.org/papers/w32808
Cheung, Chinn & Pascual, JIMF 24	2005	Nineties models (incl. productivity, BEER) evaluated; no consistent winner vs RW	major currencies	1q-5y	OOS	https://doi.org/10.1016/j.jimonfin.2005.08.002
Cheung, Chinn, Pascual & Zhang, JIMF 95	2019	No model consistently beats RW on MSE; PPP "does fairly well"; some direction-of-change wins; combinations that work in one period fail in another	major currencies	1q, 4q, 20q	OOS	https://doi.org/10.1016/j.jimonfin.2018.03.010 ; WP https://www.nber.org/papers/w23267
Molodtsova & Papell, JIE 77	2009	Taylor-rule fundamentals produce OOS predictability (details of hit counts [UNVERIFIED]; Rossi 2013 lists Taylor-rule predictors among the few that work)	OECD vs USD	1m [UNVERIFIED]	OOS	https://doi.org/10.1016/j.jinteco.2008.11.001
Asness, Moskowitz & Pedersen, JF 68	2013	Currencies: value (neg. 5y real return) P3-P1 Sharpe 0.34 (rank factor 0.44); momentum P3-P1 0.34 (factor 0.32); 50/50 combo 0.63 (factor 0.69); value and momentum correlation about -0.4	10 currencies, 1979-01 to 2011-07	monthly rebalance	OOS-style backtest	https://doi.org/10.1111/jofi.12021 ; PDF https://w4.stern.nyu.edu/facdir/lpederse/papers/ValMomEverywhere.pdf
Menkhoff, Sarno, Schmeling & Schrimpf, RFS 30	2017	RER value strategy Sharpe about 0.5; purging fundamentals (productivity, export quality, NFA, output gap) lifts Sharpe to about 0.8-0.9, mostly via lower vol; value not spanned by carry/momentum	large cross-section	1-20 quarters	portfolio sorts	https://doi.org/10.1093/rfs/hhw067 ; VoxEU summary https://cepr.org/voxeu/columns/currency-valuation-and-risk-premia
Menkhoff, Sarno, Schmeling & Schrimpf, JF 67	2012	High-rate currencies lose when global FX volatility jumps; vol risk prices carry returns	cross-section	monthly	IS asset pricing	https://doi.org/10.1111/j.1540-6261.2012.01728.x
Lustig & Verdelhan, AER 97	2007	Currency risk premia linked to consumption growth risk	portfolios	annual	IS	https://doi.org/10.1257/aer.97.1.89
Lustig, Roussanov & Verdelhan, RFS 24	2011	A "slope" (HML carry) factor explains most cross-sectional carry returns; related to global equity vol	portfolios	monthly	IS	https://doi.org/10.1093/rfs/hhr068
Brunnermeier, Nagel & Pedersen, NBER MA 23	2008	Carry has crash risk (negative skew) from sudden unwinds when risk appetite/funding liquidity fall	G10	weekly-quarterly	IS	https://doi.org/10.1086/593088
Moskowitz, Ooi & Pedersen, JFE 104	2012	Time-series momentum 1-12m in 58 futures incl. currencies; partial reversal at longer horizons; speculators profit at hedgers' expense (uses COT)	58 futures	1-12m	backtest	https://doi.org/10.1016/j.jfineco.2011.11.003
Ready, Roussanov & Ward, JF 72	2017	Commodity trade structure linked to carry (title verified; detailed mechanism [UNVERIFIED], abstract not retrieved)	cross-section	n/a	IS	https://doi.org/10.1111/jofi.12546
Della Corte, Ramadorai & Sarno, JFE 120	2016	Volatility risk premia and FX predictability (title verified; result details [UNVERIFIED], abstract not retrieved)	cross-section	monthly	n/a	https://doi.org/10.1016/j.jfineco.2016.02.015
Amano & van Norden, JIMF 14	1995	Canadian real exchange rate cointegrated with real energy and non-energy commodity prices; energy sign negative (higher energy, weaker CAD)	1973-1993 (per Issa et al. 2006)	long-run ECM	IS	https://doi.org/10.1016/0261-5606(94)00016-t
Issa, Lafrance & Murray, CJE 41 (BoC WP 2006-29)	2008	Energy coefficient flips from negative to positive in the early 1990s as Canada becomes net energy exporter (break date 1993Q3 per secondary summary, [UNVERIFIED] in text)	quarterly to mid-2000s	long-run	IS + break tests	https://doi.org/10.1111/j.1540-5982.2008.00483.x ; WP https://publications.gc.ca/collections/Collection/FB3-2-106-29E.pdf
Helliwell, Issa, Lafrance & Zhang, "NEMO", BoC conference volume	c.2005	BoC CPE equation (from Amano-van Norden) misses energy effect over 1975-99; NEMO (non-energy commodities + productivity, short-run rate differential): about 4.5 years to close 90% of gap; 2/3 after 2 years; +100bp differential in CAD's favour gives about 2% short-run CAD appreciation; about 10% of broad USD moves pass to USDCAD short-run; misses late-1998 (LTCM) and 2001	1975 to 2004Q3, quarterly	long-run ECM	IS + rolling	https://www.bankofcanada.ca/wp-content/uploads/2010/08/nemo.pdf
Maier & DePratto, BoC DP 2008-15	2008	2007 gap between actual and equation-simulated CAD "not historically large"; sensitivity to energy/non-energy may have changed; export-share-weighted commodity specs more stable	to 2008	long-run	IS	https://doi.org/10.34989/sdp-2008-15
Berg, Guérin & Imura, BoC SAN 2016-2	2016	Relative MSPE vs RW, energy model: 0.956 daily, about 0.91 monthly (both significant), 0.746-0.815 quarterly (not significant); interest-rate differential model "systematically outperformed by the random walk"; USD multilateral factor has strongest predictive ability; lagged regressors did not beat RW	T=7403 daily, 366 monthly, 122 quarterly	1 step	OOS-fit (realized fundamentals)	https://www.bankofcanada.ca/wp-content/uploads/2016/03/san2016-2.pdf
Fontaine & Nolin, BoC SAN 2017-1	2017	CAD sensitivity to an "oil portfolio" rose, accelerating 2007-2014; only a small share of the 2014-15 depreciation attributable to oil; dollar factor dominant	53 currencies, rolling 5y from 1983	daily/weekly	IS	https://www.bankofcanada.ca/wp-content/uploads/2017/02/san2017-1.pdf
Rogoff, JEL 34(2)	1996	Consensus PPP half-life 3-5 years	survey	long-run	IS	https://web.williams.edu/Economics/macro/rogoff.pdf
Taylor & Taylor, JEP 18(4)	2004	PPP debate review: long-run anchor, slow and possibly nonlinear reversion	survey	long-run	survey	https://doi.org/10.1257/0895330042632744
Kilian, AER 99	2009	Oil supply vs aggregate demand vs oil-specific demand shocks have different macro effects	1973-2007 monthly	monthly	IS (SVAR)	https://doi.org/10.1257/aer.99.3.1053
Gervais, Scotiabank Economics Insights & Views	2026-04-16	Oil-CAD link weakened from the mid-2010s; CAD responds much more to demand-driven than supply-driven oil rises; controlling for shock type, rate differentials and USD "fully accounts" for the correlation decline	to 2026	n/a	IS	https://www.scotiabank.com/content/dam/scotiabank/sub-brands/scotiabank-economics/english/documents/insights-views/insightsandviews20260416.pdf
Alberta Central, "A petro-currency no more"	c.2024 (exact date [UNVERIFIED])	Energy coefficient significant 1997-2014, not significant 2016-2024; foreign share of oil producers' shareholders about 78% vs 62% in 2014; reinvestment about 9% of revenue vs 25% in 2014; WCS discount cuts effective USD inflow	weekly, 1997-2024	weekly	IS	https://albertacentral.com/intelligence-centre/economic-news/the-canadian-dollar-a-petro-currency-no-more/
Klitgaard & Weir, FRBNY EPR 10(1)	2004	Weekly speculator net position changes and FX move together; about 75% directional hit rate in the same week	6 currencies, 10y	weekly	contemporaneous	https://www.newyorkfed.org/research/epr/04v10n1/0405klit.html
ING THINK (Pesole)	2024-12-18	About 2% USDCAD risk premium at 1.43 not explained by rates/equities/commodities; 2018 NAFTA episode peaked about 2.5%; 25bp wider 2y swap gap worth about 3 big figures	short-term FV model	short-term	IS	https://think.ing.com/articles/a-perfect-storm-for-the-canadian-dollar/
ING THINK	2025-02-03	Nearly 4% premium vs short-term FV at USDCAD 1.47	as above	short-term	IS	https://think.ing.com/articles/where-to-next-for-the-canadian-dollar-as-trade-war-begins/
Bank of Canada MPR, In Focus	2025-01-29	FX risk premium rose on US tariff threat; futures shorts and option prices for CAD-depreciation protection up; hard to separate from long-run repricing	2024-25	n/a	descriptive	https://www.bankofcanada.ca/publications/mpr/mpr-2025-01-29/in-focus-2/
[OWN] weekly regressions, see C.3	2026-11-25	Oil beta to about zero in 2025-26; spread beta about 0.4% per 10bp; level-model residual +1.2%, AR(1) half-life about 7 weeks in-sample (biased, see E)	2001-2026 weekly	1w	IS	data in /workspace/.../data/
C. Driver map
C.1 Drivers
Driver	Mechanism	Sign on USDCAD	Regime when it mattered most	Evidence strength
US-CA 2y spread (DGS2 minus BoC 2y)	Expected policy path, carry, UIP deviation; Druckenmiller-style "liquidity/central bank" channel	+ (wider US premium, USDCAD up)	2010-2018 and 2022-2026. [OWN] weekly beta about 0.7-0.8% per 10bp 2010-18, about 0.4% 2025-26; ING Dec 2024: 25bp about 3 big figures	Strong contemporaneous. Weak predictive: SAN 2016-2 finds the IRD model loses to RW OOS
Real energy prices (WTI, BCPI energy)	Terms of trade, export receipts, energy capex inflows	- (since early 1990s; was + before, per Issa et al.)	2005-2014 (oil beta about -1.2% per 10% oil [OWN]); 2014-15 collapse (though Fontaine-Nolin: small share)	Strong IS to 2014; decayed since; near zero 2025-26 [OWN]. FRR: daily only, lagged ephemeral
WCS-WTI differential	Canadian barrels realize WCS, not WTI; wide discount shrinks USD inflow per WTI dollar	Wider discount: + (weaker CAD, conditional on WTI)	2012, late 2018 (Nov 2018 WCS $11.03 vs WTI $56.96 monthly, Alberta data), 2023; narrowed after TMX start (May 2024)	Moderate, mostly practitioner work (Alberta Central); no peer-reviewed CAD test found
Real non-energy commodities (BCPI ex-energy)	Metals, ag, forestry terms of trade	-	Core in NEMO and AvN; stable sign in BoC work	Moderate IS; SAN 2016-2 daily/monthly OOS-fit gains, not quarterly
Terms of trade (relative)	Export/import price ratio, national income	-	Commodity boom 2003-2014	Long-run IS (Chen-Rogoff, AvN); weak short-horizon
Broad USD factor (DTWEXBGS, DXY)	Global USD cycle; CAD co-moves with majors vs USD	+	Always; NEMO: about 10% pass-through short-run; Fontaine-Nolin: dominant in 2014-15	Strongest contemporaneous predictor in SAN 2016-2 (but realized, not lagged)
Risk sentiment (VIX, global FX vol)	Carry unwinds, safe-haven USD	+ (risk-off, USDCAD up)	2008, 2020, 2022; [OWN] weekly corr(dUSDCAD, dVIX) 0.4-0.6 in 2019-2023, about 0.0-0.1 in 2025-26	Strong in crises (Menkhoff et al. 2012; Brunnermeier et al. 2008); regime-dependent
Policy/tariff uncertainty (EPU Canada, TPU)	Risk premium on CAD from trade shock	+	2018 NAFTA renegotiation (ING: about 2.5% peak), Nov 2024 to 2025 (about 2-4%), 2026 CUSMA review	Estimates are model residuals; no OOS evidence found
Relative growth / productivity	Balassa-Samuelson; manufacturing vs aggregate productivity (NEMO signs differ)	Faster CA aggregate productivity: -	Long-run only	Weak, slow; NEMO includes it
PPP / real exchange rate	Long-run anchor	Overvalued USD (vs PPP): expected + reversion down	Multi-year	Half-life 3-5y (Rogoff 1996); value strategies Sharpe 0.3-0.5 cross-sectionally
Positioning (CFTC CAD futures)	Crowding, short-squeeze risk	Large net CAD short: - over following weeks if crowded trade unwinds [INTERP]	Feb 2025 (BoC MPR noted rising asset-manager shorts)	Contemporaneous only (Klitgaard-Weir); predictive evidence for CAD not found
C.2 BoC exchange-rate equation lineage (how to describe "the BoC model")
Amano & van Norden (1993 BoC conference; JIMF 1995): real USDCAD cointegrated with real energy and non-energy commodity prices; short-run nominal short-rate differential. Energy sign was negative (counterintuitive). [FACT, NEMO paper and Issa et al.]
Issa, Lafrance & Murray (2006/2008): energy sign flips positive (CAD-supportive) from the early 1990s. [FACT]
NEMO (Helliwell, Issa, Lafrance & Zhang): drops energy, adds productivity differentials; 90% gap closure about 4.5 years. Failure periods: late 1998 (Russia/LTCM), 2001. [FACT]
Maier & DePratto (2008): coefficient instability; export-weighted commodity measures more stable. [FACT]
2016-2017 SANs: shift from structural equation to factor view: USD multilateral factor and oil portfolio. [FACT]
Current BoC model: Scotia's Oct 27, 2026 FX Snapshot says BoC moved to a new "Prima" model in Sep 2026 [UNVERIFIED against a BoC primary source]. No public current BoC USDCAD FV equation found.
C.3 Regime shifts with numbers
[OWN] Weekly OLS of %dUSDCAD on d(2y spread, bp) and %dWTI (FRED DEXCAUS, DGS2, DCOILWTICO; BoC Valet BD.CDN.2YR.DQ.YLD; Friday closes):

Window	n	corr(USDCAD, WTI)	corr(USDCAD, spread)	Beta per 10bp spread	Beta per 10% WTI	R²
2001-2004	208	-0.16	0.18	+0.17%	-0.27%	0.06
2005-2009	260	-0.47	0.22	+0.30%	-1.21%	0.25
2010-2014	261	-0.51	0.50	+0.67%	-1.18%	0.42
2015-2018	209	-0.46	0.53	+0.84%	-0.94%	0.44
2019-2021	155	-0.39	0.17	+0.23%	-0.51%	0.17
2022-2024	156	-0.24	0.38	+0.30%	-0.31%	0.19
2025-2026	99	-0.03	0.46	+0.42%	-0.03%	0.21
Reading: in weekly changes the oil decay shows mainly after 2019, not 2015-18 (Alberta Central dates the level-coefficient break to about 2016; Scotia to the mid-2010s on 6y rolling correlations). Both readings can hold: level relationship broke first, high-frequency link faded later. [INTERP]

Oil decoupling causes (sourced):

WCS discount: Alberta monthly WCS-WTI gap $45.93 in Nov 2018 ($11.03 vs $56.96), $21.61 in Oct 2026 ($80.46 vs $102.07). [FACT, Alberta Economic Data API]
TMX: CER authorized operation; commercial service from May 1, 2024; WCS discount $11.75 at start (BOE Report). Reuters (2024-08-06) reported expanded capacity "fails to lift" heavy price; link returns 401 to my fetcher, so [UNVERIFIED body]. https://cer-rec.gc.ca/en/about/news-room/news-releases/2024/cer-issues-final-authorization-for-trans-mountain-expansion-project-to-operate.html , https://boereport.com/2024/05/01/heavy-oil-discount-narrows-as-tmx-starts-operating/
Ownership/hedging/flows: Alberta Central: buybacks/dividends about 10% of revenue vs 3% in 2014; non-Canadian holders about 78% vs 62%; reinvestment 9% vs 25%; about 75% of producers' market debt in USD. [FACT, single practitioner source]
Shock type: Scotia (Apr 2026): supply-driven rallies (e.g., 2026 Iran war) move CAD far less than demand-driven ones. [FACT, sell-side]
US shale as cause: [UNVERIFIED], no source fetched that tests it for CAD.
Rates dominance 2022-2026: [OWN] spread correlation 0.38-0.46 vs oil -0.03 to -0.24; Scotia's 2y-spread-only FV (1.4076) is the cleaner "rates" anchor; ING's 25bp about 3 big figures (Dec 2024).

Tariff premium 2025-2026: ING 2% (2024-12-18), about 4% (2025-02-03); BoC qualitative (2025-01-29). Barclays estimate cited by Reuters (2025-03-26): number [UNVERIFIED], page blocked. 2026: Scotia's full-model FV (1.4236) sits about 0.4% below spot 1.4296 (Nov 24 BoC), the spread-only FV about 1.5% below. Gap between the two Scotia FVs = 1.1%, a rough upper bound of what non-rate factors (incl. any tariff premium) explain in their model. [INTERP]

C.4 Macro trader framing [INTERP, quotes only where sourced]
Soros, reflexivity (The Alchemy of Finance, 1987). Synopsis of Ch. 2 (secondary source, chian.io, not the primary text): in a floating currency market, exchange-rate changes feed back into the "fundamentals" (e.g., inflation), so divergences from equilibrium can validate themselves and trend-following is often vindicated. Direct quote from the book: [UNVERIFIED], primary text not fetched. Application: a weak CAD lifts Canadian imported inflation (BoC Oct 2026 statement cites cost pass-through) which forces BoC hikes which narrows the 2y spread which pulls FV toward spot. The gap closes partly by FV moving to spot, not spot to FV. Test implication: decompose gap closure into dSpot vs dFV.
Druckenmiller on liquidity. Lost Tree Club talk, 2015-01-18 (public transcription of the speech PDF; the original PDF link now returns 500). He relays what a mentor taught him: "earnings don't move the overall market; it's the Federal Reserve Board ... focus on the central banks and focus on the movement of liquidity ... It's liquidity that moves markets." Source: https://gist.github.com/bluechoochoo/a034da52c64ac6fcb637 . Application: in 2026 the BoC (hiking into an oil shock, Dec 9 hike about 20bp priced per Scotia) vs Fed policy path is the gap-closing catalyst; commodity FV terms are secondary.
Mark Boucher, The Hedge Fund Edge (Wiley, 1999; Wiley lists ISBN 9780471185383). No quote verified. The book's subtitle is "global trend trading strategies"; his liquidity/cycle framework is described in secondary summaries only [UNVERIFIED]. Application [INTERP]: trade FV reversion only when the liquidity cycle (relative policy) points the same way; otherwise respect the trend.
Synthesis [INTERP]: gaps close when (a) the policy-rate path converges toward what FV implies, (b) the uncertainty driving the risk premium resolves (a CUSMA deal or a clear tariff path), (c) positioning is crowded against the move. Gaps persist when the shock changes fundamentals themselves (Soros) or when the premium reflects a real change in long-run expected CAD value (BoC's caveat).
D. Data and testable hypotheses
D.1 Data inventory (all free unless noted; lags observed 2026-11-25)
Series	Source	ID / URL	Freq	History start	Pub lag (observed)	Real-time vintages	Free
USDCAD noon buying rate	FRED (Fed H.10)	DEXCAUS	D	1971-01-04	Last obs Nov 20, updated Nov 23 (weekly H.10 release)	Yes, ALFRED since 2014	Yes
USDCAD BoC daily	BoC Valet	FXUSDCAD	D	2017-01-03 in Valet	Nov 24 value available Nov 25 AM	No	Yes
US 2y CMT	FRED	DGS2	D	1976-06-01	1 business day	Yes, ALFRED since 2005	Yes
Canada 2y benchmark	BoC Valet	BD.CDN.2YR.DQ.YLD	D	2001-01-02	1 business day	No	Yes
Canada 2y, long history	StatCan	Table 10-10-0122-01 ("2 year" member)	M (last Wed)	table from 1934	about 1 month	No	Yes
BoC policy rate	BoC Valet	V39079	D	long	same day	No	Yes
Fed target upper / EFFR	FRED	DFEDTARU / DFF	D	2008 / 1954	same day / 1 day	Yes	Yes
WTI spot	FRED (EIA)	DCOILWTICO	D	1986-01-02	Up to about 1 week (last obs Nov 17 as of Nov 25)	Yes	Yes
Brent spot	FRED (EIA)	DCOILBRENTEU	D	1987	as WTI	Yes	Yes
WCS and WTI monthly	Alberta Economic Data API	https://api.economicdata.alberta.ca/data?table=OilPrices&Type=WCS	M	WCS 2005-01	about 1 month (Oct 2026 available)	No	Yes
WCS daily	none free verified	Daily Hardisty prints are in licensed feeds (Net Energy, Argus etc.) [UNVERIFIED]; news only	D	n/a	n/a	n/a	No
BoC commodity price index (total, energy, ex-energy)	BoC Valet	M.BCPI, M.ENER, M.BCNE	M	1972-01	Oct value out by Nov 25	No	Yes
Terms of trade	StatCan	36-10-0106-01, export / import price indexes (G&S)	Q	1961	about 2 months (Q2 out Aug 28)	No	Yes
Broad USD (nominal)	FRED	DTWEXBGS	D	2006-01-02	weekly (Nov 20 out Nov 23). Note: includes CAD	Yes	Yes
ICE DXY	ICE	not free	D				No
VIX	FRED (Cboe)	VIXCLS	D	1990	1 day	Yes	Yes
Canada real effective FX	FRED (BIS)	RBCABIS	M	1994	about 3 weeks	Yes	Yes
CPI Canada	StatCan	18-10-0004-01	M	1914	about 16 days (Oct out Nov 16)	No ALFRED; StatCan revises SA only	Yes
CPI US	FRED	CPIAUCSL	M	1947	about 2 weeks	Yes	Yes
GDP Canada monthly	StatCan	36-10-0434-01	M	1997	about 2 months	No	Yes
GDP Canada quarterly	StatCan	36-10-0104-01	Q	1961	about 2 months	No	Yes
Merchandise trade	StatCan	12-10-0011-01	M	1997	about 5 weeks	No	Yes
Labour productivity	StatCan	36-10-0206-01	Q	1981	about 2 months	No	Yes
BoC money market rates via StatCan	StatCan	10-10-0139-01	D	1960	1-2 days	No	Yes
CFTC COT legacy, CAD	CFTC Socrata	dataset 6dca-aqww, contract 090741	W (Tue as-of)	1986-01-15	Released Friday 3 days after Tuesday as-of. Align to release date	n/a	Yes
CFTC TFF (lev funds, asset mgrs), CAD	CFTC Socrata	dataset gpe5-46if, contract 090741	W	2006 [history start UNVERIFIED]	as above	n/a	Yes
EPU Canada (Baker-Bloom-Davis)	FRED / policyuncertainty.com	CANEPUINDXM; https://www.policyuncertainty.com/canada_monthly.html	M	1985-01	about 0-1 month	Index revised rarely [UNVERIFIED]	Yes
US EPU daily	FRED	USEPUINDXD	D	1985	1 day		Yes
US EPU trade category	FRED	EPUTRADE	M	1985	about 2 months (Sep latest)		Yes
Trade Policy Uncertainty (Caldara et al.)	matteoiacoviello.com	https://www.matteoiacoviello.com/tpu_files/tpu_web_latest.xlsx	D/M	1960 (monthly historical) [UNVERIFIED exact]	per site		Yes
S&P 500	FRED	SP500	D	10 years only (2016-11-28)	1 day		Yes
S&P/TSX Composite	StatCan 10-10-0125-01 discontinued at 2023-09; no free verified daily source						No
CAD implied vol / risk reversals	CME CVOL page returned 404; no free verified series	[UNVERIFIED]					No (Bloomberg/Refinitiv)
Papers using the "underused" series: COT: Klitgaard-Weir 2004; Moskowitz-Ooi-Pedersen 2012; BoC MPR Jan 2025 (CAD shorts). EPU/TPU: Baker-Bloom-Davis 2016 (https://doi.org/10.1093/qje/qjw024), Caldara et al. 2020 (https://doi.org/10.1016/j.jmoneco.2019.11.002). BCPI energy vs non-energy: AvN 1995, Maier-DePratto 2008, SAN 2016-2. WCS-WTI: Alberta Central. Implied vol: Della Corte-Ramadorai-Sarno 2016, Brunnermeier-Nagel-Pedersen 2008 (risk reversals) [details UNVERIFIED].

D.2 Hypotheses (freeze before running)
Common rules for all: weekly bars, signal computed with data published by Friday 17:00 ET, executed at next Monday BoC/FRED close (or Friday close + 1 day). Expanding-window estimation, no full-sample coefficients. Position size: +1/-1/0 of USDCAD, vol-target optional but fixed ex ante. Cost: 2bp round trip on spot/forward for an institutional G10 desk, plus stress case 5bp [cost level is my assumption, not sourced]. Carry: include forward points (approximate with 3m rate differential) in P&L.

H1. Value: reversion to an expanding-window BoC-style FV

Definition: log(USDCAD) = a + b1·(US2y - CA2y) + b2·log(real BCPI energy) + b3·log(real BCPI ex-energy) + b4·log(DTWEXBGS) + e, estimated expanding from 2001-2012. Real = deflated by US CPI lagged to release. Signal z = e_t / sd(e, trailing 156w). Short USDCAD if z > +1, long if z < -1, flat otherwise.
Series: DEXCAUS, DGS2, BD.CDN.2YR.DQ.YLD, M.ENER, M.BCNE, DTWEXBGS, CPIAUCSL.
Horizon 4 and 12 weeks; weekly rebalance.
Expected sign: negative (z>0 predicts USDCAD down). Why: NEMO adjustment, PPP reversion, Menkhoff value premium.
Failure mode: structural breaks (2015-18 oil level break, 2025 tariff premium) make residuals trend; NEMO half-life of years vs 12w horizon.
Test: Clark-West (2007) MSPE vs driftless RW; net Sharpe; Holm-adjusted p of mean return.
Falsifier: holdout net Sharpe <= 0 or Holm p > 0.05 or Clark-West fails.
H2. Rates momentum (spread trend)

Definition: s_t = (US2y - CA2y)t - (same){t-4w}. Long USDCAD if s > 0, short if s < 0.
Series: DGS2, BD.CDN.2YR.DQ.YLD.
Horizon 1 and 4 weeks; weekly rebalance.
Expected sign: positive. Why: policy expectations trend (central bank cycles persist); time-series momentum (Moskowitz-Ooi-Pedersen 2012).
Failure mode: spread changes are priced instantly; SAN 2016-2 shows IRD model loses to RW. Reversal at turning points (e.g., BoC's 2026 pivot to hikes).
Falsifier: net Sharpe <= 0 in holdout or Holm p > 0.05.
H3. Carry variant

Definition: hold the higher-yielding currency on 3m rate differential (CA 3m vs US 3m; FRED IR3TIB01CAM156N / IR3TIB01USM156N monthly, or BoC T-bill daily), but only when VIX < its trailing 1y 80th percentile.
Horizon 1 month; monthly rebalance.
Expected sign: earn carry (UIP failure). Why: Lustig-Roussanov-Verdelhan; Menkhoff et al. 2012 (vol gate).
Failure mode: crash risk (Brunnermeier et al.); USD-CAD carry spread has been small and sign-switching, so P&L tiny vs costs.
Falsifier: net excess return <= 0 or Holm p > 0.05.
H4. Oil shock, regime-conditional (demand vs supply)

Definition: daily. Demand-type day = WTI return and S&P 500 return same sign; supply-type = opposite sign (sign-restriction proxy inspired by Kilian 2009 and Scotia 2026, my simplification). Signal: on demand-type days with |WTI return| > 1 sd, short USDCAD next day if oil up, long if oil down. Supply-type days: no position.
Series: DCOILWTICO (better: front-month futures settle, not free), SP500, DEXCAUS or BoC FXUSDCAD.
Horizon 1-5 days; daily rebalance.
Expected sign: negative (oil up, USDCAD down) only for demand shocks.
Failure mode: FRR 2015 says lagged predictability is "ephemeral"; spot data timing mismatch (WTI Cushing close vs BoC 16:30 FX) creates false lead-lag; cost drag at daily turnover.
Falsifier: Holm-adjusted p > 0.05 or net Sharpe <= 0 at 5bp stress cost.
H5. Positioning contrarian

Definition: z = (leveraged-funds net CAD contracts / open interest) z-scored over trailing 156w, dated to Friday release. If z < -1.5 (crowded CAD short), short USDCAD for 4 weeks; if z > +1.5, long.
Series: CFTC TFF gpe5-46if, code 090741.
Horizon 4 and 8 weeks; weekly.
Expected sign: contrarian. Why: crowding, short-squeeze (Brunnermeier et al. 2008) [INTERP].
Failure mode: Klitgaard-Weir: positions are contemporaneous; MOP 2012: speculators earn momentum, so extremes may persist.
Falsifier: Holm p > 0.05 or net Sharpe <= 0.
H6. Uncertainty-gated value

Definition: H1 signal active only when Canada EPU (CANEPUINDXM, lagged one month) is falling (3m change < 0).
Expected: gaps close faster when the policy-uncertainty premium is being removed [INTERP from Soros/Druckenmiller framing].
Failure mode: few regime switches, so small effective sample; EPU is newspaper-based and noisy.
Falsifier: no improvement in Sharpe vs H1 that survives Holm, or net Sharpe <= 0.
H0 (the honest null): "fair value explains but does not trade"

Claim: FV model R² in levels is high ([OWN] 0.90 weekly 2017-2026 with spread, log WTI, log broad USD, VIX), and contemporaneous-change R² is 0.2-0.4, but with lagged inputs the OOS edge vs RW is zero after costs.
Test: run the SAN 2016-2 design twice: (a) realized fundamentals (OOS-fit) and (b) lagged fundamentals (true forecast). Prediction: (a) beats RW, (b) does not.
Reasons: (1) FX is a forward-looking asset price, near-RW by Engel-West; (2) fundamentals are released with lags (CPI 16 days, GDP 2 months) and revised; (3) coefficients drift (energy sign flipped once, then faded); (4) reversion half-lives (years) exceed tradable horizons; (5) the "fair value" partly moves to spot (reflexivity), so the residual closes without a spot P&L.
Testing protocol

Split: estimation/training 2001-01 to 2016-12; validation 2017-01 to 2022-12 (choose nothing here beyond what was pre-specified); untouched holdout 2023-01 to 2026-11. Run holdout once.
Family: H1-H6 (6 tests, each at one pre-chosen horizon; secondary horizons reported but not counted as passes). Apply Holm (1979, https://www.jstor.org/stable/4615733) at 5% familywise. Report deflated Sharpe (Bailey-López de Prado 2014, https://doi.org/10.3905/jpm.2014.40.5.094) counting all 23 prior + these tests as trials. Use HAC (Newey-West) SEs for overlapping 4w/12w returns. Note Harvey-Liu-Zhu (2016, https://doi.org/10.1093/rfs/hhv059) t > 3 hurdle.
Power check: with about 200 weekly holdout obs, a true Sharpe of 0.4 gives t about 0.4 x sqrt(3.9) = 0.8. The holdout cannot statistically confirm a realistic edge. Say this on the slide. [OWN arithmetic]
E. Pitfalls specific to USDCAD
Look-ahead in fundamentals: BCPI monthly (out early next month), StatCan CPI (about 16 days), GDP (about 2 months), terms of trade (quarterly, about 2 months). Lag every series to its release date. Use ALFRED vintages for US data (DEXCAUS, DGS2, CPIAUCSL, GDPC1 vintages verified). No free StatCan vintage archive verified: store dated snapshots.
COT timing: Tuesday as-of, Friday release (holiday weeks shift). Using the Tuesday date leaks 3 days.
Clock mismatch: DEXCAUS is a noon NY rate; BoC FXUSDCAD is a daily average/close published about 16:30 ET [exact methodology UNVERIFIED]; WTI spot is Cushing settle. Daily lead-lag tests (H4) are contaminated unless aligned.
Non-stationarity and breaks: energy coefficient negative to 1993, positive after, near zero 2025-26. Level regressions on I(1) series give spurious R²; test cointegration on each window; prefer expanding windows with break tests (Fluctuation test, Giacomini-Rossi, per FRR).
Endogeneity: broad USD index includes CAD (circular); 2y spread responds to CAD (BoC reacts to FX pass-through). Use a USD index ex-CAD (Fed major-currency weights minus CAD, construct) or EURUSD/JPY principal component as in SAN 2016-2.
In-sample residual half-life is biased short: [OWN] AR(1) of full-sample residuals gives about 7 weeks; expanding-window residuals will show slower, noisier reversion. Do not put the 7-week figure on a slide without that caveat.
Overfitting: many ways to define FV (inputs, windows, thresholds). Freeze the spec above; count every variant as a trial; 0/23 prior pass rate is the base rate.
Data history gaps: Valet FXUSDCAD only from 2017; use DEXCAUS for history. Valet 2y only from 2001; StatCan monthly 2y for earlier. WCS monthly only from 2005, no free daily.
Regime label leakage: choosing "2022-2026 rates regime" after seeing the data is a forking path. Define regimes ex ante by a rule (e.g., rolling 52w correlation sign) or don't use them.
Costs and carry: USD-CAD carry is small; costs at weekly turnover can exceed the gross edge; include forward points.
F. Current snapshot (as of 2026-11-25 PT)
Item	Value	Date of obs	Source
USDCAD (BoC daily)	1.4296	2026-11-24	BoC Valet FXUSDCAD
USDCAD (Fed H.10)	1.4323; 1y ago 1.4092; 2026 range 1.3518-1.4334	2026-11-20	FRED DEXCAUS
US 2y	4.63%	2026-11-23	FRED DGS2
Canada 2y	3.21% (11-23); 3.24% (11-24)	2026-11-24	BoC Valet BD.CDN.2YR.DQ.YLD
2y spread (US-CA)	142bp	2026-11-23	computed. Scotia (Oct 27) noted a peak about 160bp on Oct 9
WTI	$89.53; 1y ago $60.07; 2026 range $56.01-$114.58; Oct avg $102.07	2026-11-17	FRED DCOILWTICO
Brent	$92.94; 2026 high $138.21	2026-11-17	FRED DCOILBRENTEU
WCS monthly	$80.46 (WTI $102.07, gap $21.61)	Oct 2026	Alberta Economic Data API
WCS daily discount	about $26.95 below WTI (Dec delivery)	2026-11-16	secondary (Wisevoter citing Reuters), low confidence: https://wisevoter.com/world/2026/11/16/canadian-heavy-crude-discount-widens-wti
BoC policy rate	2.50% (hike 25bp announced Oct 28, effective Oct 29); next decision Dec 9	2026-11-24	Valet V39079; https://www.bankofcanada.ca/2026/10/fad-press-release-2026-10-28/
BoC path 2024-26	5.00 to 2.25 (last cut Oct 30, 2025), then 2.50 (Oct 29, 2026)		Valet V39079
Fed funds target	3.75-4.00% (hike announced Sep 16, effective Sep 17); EFFR 3.88%	2026-11-23	FRED DFEDTARU/DFEDTARL/DFF; https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm
VIX	26.36 (35.89 on Nov 20)	2026-11-24	FRED VIXCLS
BCPI total / energy / ex-energy	730.98 / 1620.08 / 556.58	Oct 2026	Valet M.BCPI, M.ENER, M.BCNE
CFTC CAD (legacy, non-commercial)	net -45,048 (L 111,591 / S 156,639); OI 358,186	as-of 2026-11-17, released 2026-11-20	CFTC 6dca-aqww
CFTC CAD (TFF)	Lev funds net -72,118; asset managers net +5,365	as-of 2026-11-17	CFTC gpe5-46if
Scotia FV	1.4236 (full model); 1.4076 (2y spreads only)	2026-11-25	FXStreet relaying Scotia note: https://www.fxstreet.com/news/canadian-dollar-boc-signals-support-cad-against-us-dollar-scotiabank-202611251445
Scotia FV (earlier)	1.4020	2026-10-27	https://www.fxstreet.com/news/canadian-dollar-consolidation-around-140-level-scotiabank-202610271423
RBC, CIBC, National, BMO, GS, MS FV models	[UNVERIFIED]: no public FV model output found		
Bank Q4-2026 forecasts (not FV)	RBC 1.45 (Aug 13), Scotia 1.37 (Sep 10), National 1.43 (Oct), Desjardins 1.39 (Oct 2), CIBC 1.42 (Oct 28), BMO 1.38 (Aug 13)	as compiled 2026-11-02	secondary aggregator: https://www.knightsbridgefx.com/canadian-dollar-forecast-next-week-canada-currency-exchange/
[OWN] simple level FV	1.4154 vs 1.4325 spot (resid +1.2%, z 0.97)	week of 2026-11-20	log USDCAD on spread, log WTI, log DTWEXBGS, VIX, weekly 2017-2026, full-sample OLS (in-sample, illustrative)
CUSMA	Joint review convened 2026-07-01; no extension confirmed; annual reviews; Round 4 undated; USTR comments due 2027-01-12; Carney-Trump agreed Nov 18 to keep working toward a deal	2026-11-22	ICPA tracker (secondary): https://www.icpainc.org/usmca-joint-review-tracker-home/
BoC narrative	Middle East conflict "in its eighth month"; CPI about 3%, seen about 3.5% by year-end; growth 1% 2026	2026-10-28	BoC press release above
G. Source list (link status checked 2026-11-25)
Status key: OK = HTTP 200 from box; DOI = DOI resolves (302) to publisher, publisher blocks scripts (403), metadata confirmed via Crossref API; FRED web pages timed out from the box but series confirmed via FRED API.

Academic

Meese, Rogoff (1983) JIE 14:3-24. https://doi.org/10.1016/0022-1996(83)90017-X (OK)
Rossi (2013) JEL 51(4):1063-1119. https://doi.org/10.1257/jel.51.4.1063 (DOI)
Chen, Rogoff (2003) JIE 60:133-160. https://doi.org/10.1016/S0022-1996(02)00072-7 (OK); IMF WP 02/27 abstract https://ideas.repec.org/p/imf/imfwpa/2002-027.html (OK)
Chen, Rogoff, Rossi (2010) QJE 125:1145-1194. https://doi.org/10.1162/qjec.2010.125.3.1145 (DOI)
Ferraro, Rogoff, Rossi (2015) JIMF 54:116-141. https://doi.org/10.1016/j.jimonfin.2015.03.001 (OK); NBER w17998 https://www.nber.org/papers/w17998 (OK); Philly Fed WP 11-34 https://www.philadelphiafed.org/-/media/frbp/assets/working-papers/2011/wp11-34.pdf (OK)
Engel, West (2005) JPE 113:485-517. https://doi.org/10.1086/429137 (DOI)
Engel, Mark, West (2007) NBER w13318. https://www.nber.org/papers/w13318 (OK)
Engel, Wu (2024) NBER w32808. https://www.nber.org/papers/w32808 (OK)
Cheung, Chinn, Pascual (2005) JIMF 24:1150-1175. https://doi.org/10.1016/j.jimonfin.2005.08.002 (OK)
Cheung, Chinn, Pascual, Zhang (2019) JIMF 95:332-362. https://doi.org/10.1016/j.jimonfin.2018.03.010 (OK); NBER w23267 https://www.nber.org/papers/w23267 (OK)
Molodtsova, Papell (2009) JIE 77:167-180. https://doi.org/10.1016/j.jinteco.2008.11.001 (OK)
Asness, Moskowitz, Pedersen (2013) JF 68:929-985. https://doi.org/10.1111/jofi.12021 (DOI); PDF https://w4.stern.nyu.edu/facdir/lpederse/papers/ValMomEverywhere.pdf (OK)
Menkhoff, Sarno, Schmeling, Schrimpf (2017) RFS 30:416-441. https://doi.org/10.1093/rfs/hhw067 (DOI); VoxEU https://cepr.org/voxeu/columns/currency-valuation-and-risk-premia (fetched via WebFetch)
Menkhoff, Sarno, Schmeling, Schrimpf (2012) JF 67:681-718. https://doi.org/10.1111/j.1540-6261.2012.01728.x (DOI)
Lustig, Verdelhan (2007) AER 97:89-117. https://doi.org/10.1257/aer.97.1.89 (DOI)
Lustig, Roussanov, Verdelhan (2011) RFS 24:3731-3777. https://doi.org/10.1093/rfs/hhr068 (DOI)
Brunnermeier, Nagel, Pedersen (2008) NBER Macro Annual 23:313-348. https://doi.org/10.1086/593088 (DOI)
Moskowitz, Ooi, Pedersen (2012) JFE 104:228-250. https://doi.org/10.1016/j.jfineco.2011.11.003 (OK)
Ready, Roussanov, Ward (2017) JF 72:2629-2684. https://doi.org/10.1111/jofi.12546 (DOI)
Della Corte, Ramadorai, Sarno (2016) JFE 120:21-40. https://doi.org/10.1016/j.jfineco.2016.02.015 (OK)
Amano, van Norden (1995) JIMF 14:83-104. https://doi.org/10.1016/0261-5606(94)00016-t (OK)
Amano, van Norden (1998) JIMF 17:299-316 (oil and US real rate). https://doi.org/10.1016/s0261-5606(98)00004-7 (OK)
Issa, Lafrance, Murray (2008) CJE 41:737-759. https://doi.org/10.1111/j.1540-5982.2008.00483.x (DOI); BoC WP 2006-29 https://publications.gc.ca/collections/Collection/FB3-2-106-29E.pdf (OK in browser-type fetch; serves HTML to some scripts)
Rogoff (1996) JEL 34(2). https://web.williams.edu/Economics/macro/rogoff.pdf (OK; "half-life of three to five years" text confirmed)
Taylor, Taylor (2004) JEP 18(4):135-158. https://doi.org/10.1257/0895330042632744 (DOI)
Kilian (2009) AER 99:1053-1069. https://doi.org/10.1257/aer.99.3.1053 (DOI)
Baker, Bloom, Davis (2016) QJE 131:1593-1636. https://doi.org/10.1093/qje/qjw024 (DOI)
Caldara, Iacoviello, Molligo, Prestipino, Raffo (2020) JME 109:38-59. https://doi.org/10.1016/j.jmoneco.2019.11.002 (OK)
Clark, West (2007) J. Econometrics 138:291-311. https://doi.org/10.1016/j.jeconom.2006.05.023 (OK)
Harvey, Liu, Zhu (2016) RFS 29:5-68. https://doi.org/10.1093/rfs/hhv059 (DOI)
Bailey, López de Prado (2014) JPM 40(5):94-107. https://doi.org/10.3905/jpm.2014.40.5.094 (DOI)
Holm (1979) Scand. J. Statistics 6(2). https://www.jstor.org/stable/4615733 (OK)
Klitgaard, Weir (2004) FRBNY EPR 10(1). https://www.newyorkfed.org/research/epr/04v10n1/0405klit.html (OK)
Bank of Canada

Helliwell, Issa, Lafrance, Zhang, "NEMO: An Equation for the Canadian Dollar". https://www.bankofcanada.ca/wp-content/uploads/2010/08/nemo.pdf (OK)
Maier, DePratto (2008) BoC DP 2008-15. https://doi.org/10.34989/sdp-2008-15 (DOI, resolves to BoC OAR)
Berg, Guérin, Imura (2016) SAN 2016-2. https://www.bankofcanada.ca/wp-content/uploads/2016/03/san2016-2.pdf (OK)
Fontaine, Nolin (2017) SAN 2017-1. https://www.bankofcanada.ca/wp-content/uploads/2017/02/san2017-1.pdf (OK)
MPR Jan 2025 In Focus. https://www.bankofcanada.ca/publications/mpr/mpr-2025-01-29/in-focus-2/ (OK)
Rate announcement 2026-10-28. https://www.bankofcanada.ca/2026/10/fad-press-release-2026-10-28/ (OK)
Valet API docs. https://www.bankofcanada.ca/valet/docs (OK); BCPI page https://www.bankofcanada.ca/rates/price-indexes/bcpi/ (OK)
Fed / US data

FOMC statement 2026-09-16. https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm (OK)
FRED series pages: https://fred.stlouisfed.org/series/DEXCAUS , /DGS2 , /DCOILWTICO , /DCOILBRENTEU , /DTWEXBGS , /VIXCLS , /CANEPUINDXM , /USEPUINDXD , /EPUTRADE , /RBCABIS , /DFEDTARU , /DFF , /SP500 , /CPIAUCSL (series confirmed via API; web pages timed out from box)
StatCan / Alberta / CFTC / uncertainty indices

StatCan tables: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401 (CPI), pid=3610010401 (GDP Q), pid=3610043401 (GDP M), pid=1210001101 (trade), pid=3610020601 (productivity), pid=1010013901 (BoC rates) (all OK); 36-10-0106-01 and 10-10-0122-01 confirmed via StatCan WDS metadata API.
Alberta WCS: https://economicdashboard.alberta.ca/dashboard/wcs-oil-price (OK); API https://api.economicdata.alberta.ca/data?table=OilPrices&Type=WCS (OK); CSV https://open.alberta.ca/dataset/6dc97b50-5bbb-482d-8dd5-c9b23cd770dc/resource/05caae97-5ccb-43d5-8c31-a59ec86df2f2/download/energyprices.csv (OK)
CFTC COT: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm (OK); Socrata legacy https://publicreporting.cftc.gov/resource/6dca-aqww.json (OK); TFF https://publicreporting.cftc.gov/resource/gpe5-46if.json (OK)
EPU Canada: https://www.policyuncertainty.com/canada_monthly.html (OK); TPU: https://www.matteoiacoviello.com/tpu.htm (OK)
Sell-side / practitioner / news (secondary, dated)

Gervais, Scotiabank Economics, 2026-04-16. https://www.scotiabank.com/content/dam/scotiabank/sub-brands/scotiabank-economics/english/documents/insights-views/insightsandviews20260416.pdf (OK)
Scotia FX Snapshot (URL is overwritten daily; fetched version dated 2026-11-23). https://scotiaequityresearch.com/FX/FX_Snapshot.pdf (OK)
FXStreet relaying Scotia FV, 2026-11-25 and 2026-10-27 (links in F) (OK). Note: FXStreet says these items are AI-assisted and editor-reviewed.
Alberta Central, "The Canadian dollar: a petro-currency no more" (OK)
ING THINK 2024-12-18 and 2025-02-03 (OK)
Knightsbridge FX bank-forecast aggregator, updated 2026-11-02 (OK)
ICPA USMCA tracker, updated 2026-11-22 (OK)
CER TMX authorization (OK); BOE Report 2024-05-01 (OK)
Wisevoter WCS 2026-11-16 (OK, low-quality source)
Dropped or not verifiable: Reuters 2025-03-26 Barclays piece (401), Congress CRS R48787 (403), Investing.com WCS (403), CME CVOL page (404).
Trader texts

Druckenmiller Lost Tree Club transcription: https://gist.github.com/bluechoochoo/a034da52c64ac6fcb637 (OK; original covestreetcapital PDF returns 500)
Soros, The Alchemy of Finance, synopsis: https://chian.io/projects/george-soros/writings/the-alchemy-of-finance-1987 (fetched; secondary)
Boucher, The Hedge Fund Edge (Wiley): https://www.wiley.com/en-us/The+Hedge+Fund+Edge%3A+Maximum+Profit%2FMinimum+Risk+Global+Trend+Trading+Strategies-p-9780471185383 (OK); https://archive.org/details/hedgefundedgemax00bouc (OK)
Appendix: 10-slide skeleton
Answer first. USDCAD 1.43 vs FV about 1.41-1.42 (Scotia; own model). CAD modestly cheap; gap within 1 sd. Signal verdict: [fill after holdout].
What drives USDCAD. Driver map (C.1), signs, one line each.
The BoC equation and how it broke. AvN to Issa to NEMO to factor view; energy sign flip; 4.5-year adjustment.
Regime shift chart. Rolling oil vs spread betas (C.3 table) plus 2026: oil +50% y/y, CAD weaker.
Why oil stopped working. WCS gap, TMX, foreign ownership/reinvestment, supply vs demand shocks. Sourced numbers.
Fair-value model. Spec, expanding window, current residual, Scotia comparison, tariff premium estimates.
Can it trade? The literature prior. Meese-Rogoff, Rossi, FRR, SAN 2016-2: explain yes, forecast rarely. Value/momentum Sharpe benchmarks.
Frozen tests and results. H1-H6 + H0, holdout 2023-2026, costs, Holm-adjusted p, deflated Sharpe, power caveat.
When gaps close vs persist. Reflexivity, central-bank liquidity, uncertainty resolution, positioning; current catalysts: BoC Dec 9, CUSMA talks, oil shock type.
Risks, limitations, next steps. Look-ahead, breaks, data gaps (WCS daily, risk reversals), what we would buy (vol surface, futures settles).

---

## Verification (Claude Code, 2026-11-25). Read this before citing anything above.

Everything above this line is the Grok output, unedited. These are the checks run on it.

**Bibliography.** All 28 journal DOIs resolve, and Crossref metadata matches on first
author, year, volume and first page. Maier-DePratto (10.34989/sdp-2008-15) is not in
Crossref, but doi.org resolves it to the BoC archive (oar-rao record 1222). NBER w17998,
w13318, w23267 and w32808 all exist with the stated titles.

**Links.** The BoC, Fed, Scotia PDF, ING, FXStreet, NBER, CER, ICPA, CFTC, Alberta API,
EPU and TPU links all return 200. These blocked scripts (403/429) and could not be
link-checked: VoxEU, Alberta Central, Knightsbridge, BOE Report, chian.io. Alberta
Central was later read via a fetcher (see below).

**Claims checked against the primary text:**

| Claim | Verdict | Correction / exact wording |
|---|---|---|
| SAN 2016-2 (Berg-Guérin-Imura) | Confirmed | Table 1: daily 0.954-0.956, monthly 0.912-0.915 (significant), quarterly 0.746-0.815 (not significant). IRD model "systematically outperformed by the random walk". Lagged regressors "did not typically improve". T = 7403/366/122. |
| NEMO | Confirmed, with nuance | Estimation sample is **1975Q1-1999Q4**; 2004Q3 is only the end of the updated data and simulations. The 4.5y / 90% and 2/3-in-2y figures are confirmed. So are +100bp → ~2% CAD and ~10% USD pass-through. Also includes an EM risk-premium term. |
| Asness-Moskowitz-Pedersen | Confirmed | Currencies, Table I: 0.34/0.44, 0.34/0.32, combo 0.63/0.69. Value-momentum corr is **-0.42/-0.43**. |
| Menkhoff et al. 2017 | Confirmed (working paper) | Sharpe "about 0.5"; purged 0.8-0.9, mainly from lower volatility. |
| Klitgaard-Weir 2004 | Confirmed | 6 currencies, 10 years, 75% same-week direction. |
| Rogoff 1996 | Confirmed | "half-life of three to five years". |
| Ferraro-Rogoff-Rossi | Confirmed | Daily relation is robust; lagged predictive ability is "ephemeral". |
| Engel-Wu (NBER w32808, Aug 2024) | Confirmed | Wording is "fit very well … in the 21st century"; poor fit 1970s-early 1990s. |
| Fontaine-Nolin SAN 2017-1 | Confirmed | 53 bilateral rates, 5y rolling, daily Nov 1983-Oct 2016. |
| Issa-Lafrance-Murray | Confirmed | Sign flips in the early 1990s; break date **1993Q3** is in the text (no longer UNVERIFIED). |
| Chen-Rogoff 2003 | Confirmed, but only via a reported abstract | Effect clearest for AUS/NZ. |
| Alberta Central | Numbers confirmed, **date unknown** | No date on the page (likely ~May 2024 from image uploads); no author. Cite as "Alberta Central (n.d., c. 2024)". |
| ING 2024-12-18 / 2025-02-03 | Confirmed | ~2% at 1.43; 2018 peak ~2.5%; 25bp of 2y swaps ≈ 3 big figures; ~4% at 1.47. |
| BoC MPR Jan 2025 In Focus | Confirmed | Adds: "Most of the depreciation is explained by the foreign exchange rate risk premium." |
| **Scotia (Gervais) 2026-04-16** | **Misattributed** | "Fully accounts for the decline" applies to controlling for **oil supply vs demand shocks together with** rate differentials and USD, not rates/USD alone. Supply-driven 10% oil rise gives ~1% CAD appreciation; demand-driven gives ~3%. |
| BoC 2026-10-28, FOMC 2026-09-16, Scotia FV via FXStreet | Confirmed | FXStreet items are AI-assisted. Cite the Scotia note itself if possible. |

**[OWN] numbers re-run on our data** (data/panel_daily.csv, 2005+). The C.3 table
reproduces within ±0.01 except 2019-21, where we get corr(spread) 0.10 (not 0.17),
corr(oil) -0.36, oil beta -0.37%, R² 0.14. The likely cause is April 2020 negative WTI
handling. The level FV (2017-26) gives R² 0.90 and an AR(1) half-life of 6.9 weeks
(in-sample, biased short). The latest residual moves with the end date: about +1.2-1.5%.

**Not from this project; do not use:**
- "23 prior frozen tests, 0/23 after Holm". There are no prior tests in this project.
- A "/workspace/.../data/" path. Our data is in data/.
- The 2001 sample start in D.2. Our panel starts in 2005.

**Still unverified:**
- Soros / Boucher quotes (secondary sources only).
- The "Prima" BoC model claim.
- Wisevoter WCS daily discount (low quality).
- Other banks' FV models.
