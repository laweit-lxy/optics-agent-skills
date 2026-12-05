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

Each `(step, state)` needs at least four readings: the scaled and shifted t PDF used for a mean of n readings (JCGM 101) has finite variance only for n > 3. With n repeats its variance is (n−1)/(n−3) times s²/n, so expect a Monte Carlo standard uncertainty about 3.5 % above GUM at n = 30 and 73 % above at n = 4. The limit is 200,000 data rows. If any Monte Carlo draw gives a nonpositive signal, the whole run fails and no GUM result is returned either; the heavy tails of the t PDF make this likely with four repeats and readings that scatter by several percent. Take more repeats in that case.

## JSON fields

| Field | Required | Meaning |
|---|---|---|
| `readings` | yes | `{"csv": "<path>"}` |
| `signal_unit` | yes | Nonempty label of the reading unit, recorded only. |
| `fit` | yes | `{"degree": m}` with m from 1 to 4: the polynomial degree of ln k in log10 of the signal. Choose it from the physics and the residuals; there is no automatic selection. Needs at least m+1 steps. |
| `balance_tolerance` | no | Default 0.05. Steps where `|I_A/I_B − 1|` exceeds it are warned; the fit allows unequal beams. |
| `doubling_tolerance` | no | Default 0.05. The chain product is reported only if every step satisfies `|((I_A+I_B)/2)_(n+1) / I_AB,n − 1|` within it. |
| `step_relative` | no | `{"standard_uncertainty": u, "distribution": "normal" or "rectangular"}`, a relative Type B uncertainty applied to each L, such as source drift within a step; 0 < u < 0.1. It is propagated as independent between steps; the report adds a fully correlated scenario, which corresponds to an error common to all steps, such as a shared scale or gain error. Omit it to propagate only the repeatability of the readings. |
| `samples`, `seed` | no | Monte Carlo sample count (10,000 to 1,000,000, default 100,000) and seed (0 to 2³²−1, default 0). |

## Report

`report.json` has the same envelope as the band-processing CLI (`status`, `runtime`, `inputs` with SHA-256 before and after, `result`, `error`). `result` contains:

- `steps`: per step repeats, mean readings and their standard uncertainties, dark-subtracted signals, `l`, its standard uncertainty (total and Type A), A/B balance, the doubling deviation to the next step, ranges and a `mixed_ranges` flag.
- `chain`: `AVAILABLE` with rows of `q` (the product of L up to that step), its relative standard uncertainty (independent steps, and fully correlated `step_relative` as a scenario) and `significance` = (Q−1)/u(Q); or `UNAVAILABLE` with the reason.
- `fit`: coefficients and covariance, chi-square, degrees of freedom, normalized residuals, `measured_range`, and a `correction` table: at the reference level and each AB level, `k_relative` with its relative standard uncertainty. Divide a reading at that level by `k_relative` to refer it to the reference level. Do not apply it outside `measured_range`.
- `consistency`: when the chain is available, the largest difference between ln Q and the fitted ln k at the AB levels, in units of the chain uncertainty.
- `uncertainty.comparisons`: GUM against Monte Carlo for k at the top level and, when available, the final Q, with `AGREE`/`DISAGREE` under the same thresholds as `methods-and-sources.md`.
- `warnings` and `assumptions`.

Exit codes are those in `input-schema.md`.
