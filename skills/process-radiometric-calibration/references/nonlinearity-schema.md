# Detector nonlinearity input

Supply one UTF-8 JSON object and one CSV of raw readings; see `../examples/nonlinearity-input.json` and `../examples/nonlinearity-readings.csv` (synthetic). The same input rules as `input-schema.md` apply: local regular files with `.json` and `.csv` suffixes, at most 16 MiB each, a CSV path absolute or relative to the JSON directory without `..`, unknown or duplicate fields rejected, and an existing output path refused.

## Readings CSV

Headers `step,state,value`, with an optional fourth column `range`. One row per reading; repeated `(step, state)` rows are repeat readings of that state.

| Column | Meaning |
|---|---|
| `step` | Flux level, a nonnegative integer. Steps must be consecutive from 0, and at least two are required. |
| `state` | `D` (dark: both beams blocked), `A` (beam A only), `B` (beam B only), `AB` (both beams). Every step needs all four. |
| `value` | One finite detector reading in `signal_unit`, before dark subtraction. |
| `range` | Optional amplifier range or gain label. Each `(step, state)` must use one label. |

Each `(step, state)` needs at least four readings: the scaled and shifted t PDF used for a mean of n readings (JCGM 101) has finite variance only for n > 3. With n repeats its variance is (n−1)/(n−3) times s²/n, and the GUM standard uncertainty of the mean uses that same variance, `sqrt((n−1)/(n−3))·s/√n`, so GUM and Monte Carlo describe the same distribution. The limit is 200,000 data rows. The t PDF has heavy tails: with four repeats and readings that scatter by several percent, some Monte Carlo draws can give a nonpositive signal. The draws are not truncated; Monte Carlo is then marked `UNAVAILABLE` with the fraction of such draws, and the GUM results are still reported. Take more repeats or reduce the noise to get a Monte Carlo check.

Identical repeats give a zero Type A uncertainty. With no `step_relative`, an L with zero uncertainty cannot weight the fit, so the fit is unweighted and reports coefficients and `k_relative` without covariance, chi-square, correction uncertainty or chain consistency (`null` or `UNAVAILABLE`, with a warning).

## JSON fields

| Field | Required | Meaning |
|---|---|---|
| `readings` | yes | `{"csv": "<path>"}` |
| `signal_unit` | yes | Nonempty label of the reading unit, recorded only. |
| `fit` | yes | `{"degree": m}` with m from 1 to 4: the polynomial degree of ln k in log10 of the signal. Choose it from the physics and the residuals; there is no automatic selection. Needs at least m+1 steps. |
| `balance_tolerance` | no | Default 0.05. The chain product needs equal beams: it is reported only if every step satisfies `|I_A/I_B − 1|` within it. The fit allows unequal beams. |
| `doubling_tolerance` | no | Default 0.05. The chain product is reported only if every step also satisfies `|((I_A+I_B)/2)_(n+1) / I_AB,n − 1|` within it. With equal beams, exact flux doubling puts the single beams of step n+1 at the flux of AB at step n, so this reading ratio is 1 whatever the nonlinearity. Within the tolerance the chain is still reported, as a product under approximate doubling: a deviation, or an error in the AB readings that looks like one, biases Q step by step, so read Q together with `consistency`. |
| `step_relative` | no | `{"standard_uncertainty": u, "distribution": "normal" or "rectangular"}`, one relative factor on each L for the net Type B effect on the ratio, such as the residual effect of source drift within a step; 0 < u < 0.1. A scale common to A, B and AB cancels in L and should not be entered here. This term is propagated as independent between steps; the report also gives a scenario with the L errors fully correlated across steps. Omit it to propagate only the repeatability of the readings. |
| `samples`, `seed` | no | Monte Carlo sample count (10,000 to 1,000,000, default 100,000) and seed (0 to 2³²−1, default 0). |

## Report

`report.json` has the same envelope as the band-processing CLI (`status`, `runtime`, `inputs` with SHA-256 before and after, `result`, `error`). `result` contains:

- `steps`: per step repeats, mean readings and their standard uncertainties, dark-subtracted signals, `l`, its standard uncertainty (total and Type A), A/B balance, the doubling deviation to the next step, ranges and a `mixed_ranges` flag.
- `chain`: `AVAILABLE` with rows of `q` (the product of L up to that step), its relative standard uncertainty u_r(Q) (independent steps, and fully correlated `step_relative` as a scenario) and `significance` = (Q−1)/(Q·u_r(Q)), which is (Q−1) divided by the absolute standard uncertainty of Q; or `UNAVAILABLE` with the reasons (A/B imbalance, doubling deviation, or both).
- `fit`: `weighted`, coefficients and covariance, chi-square, degrees of freedom, normalized residuals, `measured_range`, and a `correction` table: at the reference level and each AB level, `k_relative` with its relative standard uncertainty. Divide a reading at that level by `k_relative` to refer it to the reference level. Do not apply it outside `measured_range`.
- `consistency`: `max_abs_ln_difference` is the largest absolute difference between ln Q and fitted ln k over the AB levels. `max_difference_over_u_q` is the largest of the stepwise absolute differences divided by their respective u_r(Q), or `null` for an unweighted fit.
- `uncertainty.monte_carlo`: samples, seed, `status` and `nonpositive_draw_fraction`.
- `uncertainty.comparisons`: GUM against Monte Carlo for k at the highest AB level (`k_at_top_level`) and, when available, the final Q (`final_chain_q`), with `AGREE`/`DISAGREE` under the thresholds in `methods-and-sources.md`, or `UNAVAILABLE` if Monte Carlo is withheld or that target's GUM standard uncertainty is null (a GUM uncertainty of zero is still compared). Both methods fix the fit abscissae, reference level and highest AB evaluation level at their nominal values; neither propagates uncertainty in the fit abscissae.
- `warnings` and `assumptions`.

When the chain is available, `chain.reason` is `null` and `significance` is `null` at any step with u_r(Q) = 0. When the chain is withheld, `chain.reason` lists the failed checks and `chain.rows` and `consistency` are `null`. An unweighted fit has `fit.weighted=false` and `null` values for `covariance`, `chi_square`, `reduced_chi_square`, `normalized_residuals` and the correction uncertainties. If the chain is available but the fit is unweighted, `consistency` retains `max_abs_ln_difference` and has status `UNAVAILABLE`. `uncertainty.monte_carlo.status` describes only whether any draw gave a nonpositive signal or L (`UNAVAILABLE` if so, `AVAILABLE` otherwise). Check each target's `comparisons[*].status` to see whether that comparison is available.

Exit codes are those in `input-schema.md`.
