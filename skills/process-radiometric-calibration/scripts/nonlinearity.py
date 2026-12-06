"""Detector nonlinearity from flux-addition (superposition) readings, with GUM and Monte Carlo uncertainty."""
import csv
from io import StringIO
import math
from pathlib import Path
import sys

# Isolated Python omits the script directory. Add only this trusted directory.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import keys, local_path, main, number

STATES = ('D', 'A', 'B', 'AB')
# The JCGM 101 scaled-and-shifted t PDF for n repeats has finite variance only for n > 3.
MIN_REPEATS = 4
MAX_CSV_ROWS = 200_000
MAX_DEGREE = 4
CHUNK = 20_000


def read_readings(inputs, base, spec):
    keys(spec, ('csv',))
    path = local_path(spec['csv'], base=base)
    table = csv.reader(StringIO(inputs.read('readings', path, '.csv'), newline=''), strict=True)
    groups, ranges = {}, {}
    try:
        header = [c.strip() for c in next(table, ())]
        if header not in (['step', 'state', 'value'], ['step', 'state', 'value', 'range']):
            raise ValueError('readings CSV headers must be step,state,value with an optional range column.')
        rows = 0
        for row in table:
            if not row:
                continue
            rows += 1
            if rows > MAX_CSV_ROWS:
                raise ValueError(f'readings CSV exceeds {MAX_CSV_ROWS} data rows.')
            if len(row) != len(header):
                raise ValueError(f'readings CSV line {table.line_num} must contain {len(header)} columns.')
            step_text, state, value_text = (c.strip() for c in row[:3])
            if not (step_text.isascii() and step_text.isdigit()):
                raise ValueError(f'readings CSV line {table.line_num}: step must be a nonnegative integer.')
            if state not in STATES:
                raise ValueError(f'readings CSV line {table.line_num}: state must be one of {", ".join(STATES)}.')
            try:
                value = float(value_text)
            except ValueError as exc:
                raise ValueError(f'readings CSV line {table.line_num} contains a nonnumeric value.') from exc
            if not math.isfinite(value):
                raise ValueError(f'readings CSV line {table.line_num} requires a finite value.')
            key = (int(step_text), state)
            groups.setdefault(key, []).append(value)
            if len(header) == 4:
                label = row[3].strip()
                if not label:
                    raise ValueError(f'readings CSV line {table.line_num}: range must not be empty.')
                if ranges.setdefault(key, label) != label:
                    raise ValueError(f'Step {key[0]} state {state} uses more than one range.')
    except csv.Error as exc:
        raise ValueError(f'readings CSV line {table.line_num}: {exc}') from exc
    steps = sorted({step for step, _ in groups})
    if steps != list(range(len(steps))) or len(steps) < 2:
        raise ValueError('Steps must be consecutive integers from 0, with at least two steps.')
    for step in steps:
        for state in STATES:
            count = len(groups.get((step, state), ()))
            if count < MIN_REPEATS:
                raise ValueError(f'Step {step} state {state} has {count} readings; at least {MIN_REPEATS} are required.')
    return steps, groups, ranges if len(header) == 4 else None


def signals(means):
    """Dark-subtracted signals for readings ordered D, A, B, AB on the last axis."""
    dark = means[..., 0]
    return means[..., 1] - dark, means[..., 2] - dark, means[..., 3] - dark


def powers(x, degree):
    import numpy as np

    return np.stack([x**j for j in range(1, degree + 1)], axis=-1)


def model(a, levels, degree):
    """ln L predicted by ln k = p(log10(I/I_ref)), from Phi_AB = Phi_A + Phi_B and Phi = I/k."""
    import numpy as np

    (xa, xb, xab), (ia, ib) = levels
    ga, gb, gab = powers(xa, degree), powers(xb, degree), powers(xab, degree)
    pa, pb, pab = (np.sum(g * a[..., None, :], axis=-1) for g in (ga, gb, gab))
    ea, eb = ia * np.exp(-pa), ib * np.exp(-pb)
    total = ea + eb
    f = pab + np.log(total / (ia + ib))
    jac = gab - (ea[..., None] * ga + eb[..., None] * gb) / total[..., None]
    return f, jac


def gauss_newton(y, weight, levels, degree, start, iterations):
    import numpy as np

    a = start.copy()
    for count in range(1, iterations + 1):
        f, jac = model(a, levels, degree)
        weighted = jac * weight[..., None]
        normal = np.einsum('...ni,...nj->...ij', weighted, jac)
        gradient = np.einsum('...ni,...n->...i', weighted, y - f)
        step = np.linalg.solve(normal, gradient[..., None])[..., 0]
        a = a + step
        if np.max(np.abs(step)) <= 1e-13 * (1 + np.max(np.abs(a))):
            return a, count, True
    return a, iterations, False


def fit_levels(ia, ib, iab, reference):
    import numpy as np

    return (np.log10(ia / reference), np.log10(ib / reference), np.log10(iab / reference)), (ia, ib)


def step_relative(spec):
    if spec is None:
        return 0., 'fixed'
    keys(spec, ('standard_uncertainty', 'distribution'))
    std = number(spec['standard_uncertainty'], 'step_relative.standard_uncertainty')
    if not 0 < std < .1 or spec['distribution'] not in ('normal', 'rectangular'):
        raise ValueError('step_relative needs a standard_uncertainty in (0, 0.1) and a normal or rectangular distribution.')
    return std, spec['distribution']


def compare(nominal, gum_std, values):
    import numpy as np

    mean, std = float(np.mean(values)), float(np.std(values, ddof=1))
    scale = max(gum_std, std)
    rounding = 32 * np.finfo(np.float64).eps * max(abs(nominal), abs(mean))
    mean_limit, std_limit = float(max(rounding, .10 * scale)), float(max(rounding, .05 * scale))
    agree = abs(mean - nominal) <= mean_limit and abs(std - gum_std) <= std_limit
    return {'gum': {'estimate': nominal, 'standard_uncertainty': gum_std},
            'monte_carlo': {'mean': mean, 'standard_uncertainty': std,
                            'equal_tail_95_interval': np.quantile(values, [.025, .975]).tolist()},
            'status': 'AGREE' if agree else 'DISAGREE',
            'mean_absolute_difference': abs(mean - nominal), 'mean_limit': mean_limit,
            'std_absolute_difference': abs(std - gum_std), 'std_limit': std_limit}


def process(data, base, inputs):
    """Fit detector nonlinearity from dark, A, B and A+B readings at each flux step."""
    import numpy as np

    keys(data, ('readings', 'signal_unit', 'fit'),
         ('balance_tolerance', 'doubling_tolerance', 'step_relative', 'samples', 'seed'))
    unit = data['signal_unit']
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError('signal_unit must be a nonempty string.')
    tolerances = {}
    for name in ('balance_tolerance', 'doubling_tolerance'):
        tolerances[name] = number(data.get(name, .05), name)
        if not 0 < tolerances[name] < 1:
            raise ValueError(f'{name} must be in (0, 1).')
    keys(data['fit'], ('degree',))
    degree = data['fit']['degree']
    if type(degree) is not int or not 1 <= degree <= MAX_DEGREE:
        raise ValueError(f'fit.degree must be an integer from 1 to {MAX_DEGREE}.')
    u_rel, distribution = step_relative(data.get('step_relative'))
    samples, seed = data.get('samples', 100_000), data.get('seed', 0)
    for name, value, low, high in (('samples', samples, 10_000, 1_000_000), ('seed', seed, 0, 2**32 - 1)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f'{name} must be an integer in [{low}, {high}].')

    steps, groups, ranges = read_readings(inputs, base, data['readings'])
    count = len(steps)
    if count < degree + 1:
        raise ValueError(f'fit.degree={degree} needs at least {degree + 1} steps.')
    with np.errstate(over='raise', divide='raise', invalid='raise'):
        cells = [[np.array(groups[(step, state)]) for state in STATES] for step in steps]
        repeats = np.array([[c.size for c in row] for row in cells])
        # JCGM 101 6.4.9: the mean is x + (s/sqrt(n)) t_(n-1), whose variance is (n-1)/(n-3) s^2/n.
        # An identical cell has no spread, even if summing and dividing would round its mean.
        stats = np.array([[(c[0], 0.) if np.all(c == c[0]) else (c.mean(), c.std(ddof=1) / math.sqrt(c.size))
                           for c in row] for row in cells])
        means, t_scale = stats[..., 0], stats[..., 1]
        u_mean = t_scale * np.sqrt((repeats - 1) / (repeats - 3))
        ia, ib, iab = signals(means)
        if np.any(ia <= 0) or np.any(ib <= 0) or np.any(iab <= 0):
            bad = sorted(set(np.flatnonzero((ia <= 0) | (ib <= 0) | (iab <= 0)).tolist()))
            raise ValueError(f'Dark-subtracted signals must be positive; check steps {bad}.')
        ratio = iab / (ia + ib)

        # First-order sensitivities of L=(S_AB-D)/(S_A+S_B-2D).
        num, den = iab, ia + ib
        sens = np.stack([-1 / den + 2 * num / den**2, -num / den**2, -num / den**2, 1 / den], axis=-1)
        u_type_a = np.sqrt(np.sum((sens * u_mean)**2, axis=-1))
        u_ratio = np.hypot(u_type_a, ratio * u_rel)
        ur_a, ur_total = u_type_a / ratio, u_ratio / ratio

        reference = (ia[0] + ib[0]) / 2
        balance = ia / ib - 1
        doubling = (ia[1:] + ib[1:]) / 2 / iab[:-1] - 1
        warnings = []
        zero_spread = [f'{step}{state}' for step in steps for i, state in enumerate(STATES) if u_mean[step, i] == 0]
        if zero_spread:
            warnings.append(f'Repeated readings are identical for {zero_spread}; Type A uncertainty is zero there. '
                            'Check quantization and add a step_relative component if needed.')
        mixed = []
        if ranges is not None:
            mixed = [step for step in steps if len({ranges[(step, s)] for s in ('A', 'B', 'AB')}) > 1]
            if mixed:
                warnings.append(f'A, B and AB use different ranges at steps {mixed}; L there includes the gain '
                                'difference between ranges, which these readings cannot separate.')

        # Chain product Q_n = prod L_i telescopes to k(I_AB,n)/k(I_ref) only when A and B are equal and
        # each step doubles the flux of the previous one.
        over_doubling = np.flatnonzero(np.abs(doubling) > tolerances['doubling_tolerance']).tolist()
        over_balance = np.flatnonzero(np.abs(balance) > tolerances['balance_tolerance']).tolist()
        reasons = []
        if over_balance:
            reasons.append(f'A/B balance exceeds {tolerances["balance_tolerance"]} at steps {over_balance}')
        if over_doubling:
            reasons.append(f'doubling deviation exceeds {tolerances["doubling_tolerance"]} after steps {over_doubling}')
        over = bool(reasons)
        if over:
            chain = {'status': 'UNAVAILABLE', 'reason': '; '.join(reasons), 'rows': None}
            warnings.append(chain['reason'] + '; the chain product is withheld and only the fit is reported.')
        else:
            q = np.cumprod(ratio)
            ur_q = np.sqrt(np.cumsum(ur_total**2))
            ur_q_corr = np.sqrt(np.cumsum(ur_a**2) + (np.arange(1, count + 1) * u_rel)**2)
            chain = {'status': 'AVAILABLE', 'reason': None, 'reference_level': float(reference),
                     'rows': [{'step': n, 'level': float(iab[n]), 'q': float(q[n]),
                               'relative_standard_uncertainty': float(ur_q[n]),
                               'relative_standard_uncertainty_fully_correlated': float(ur_q_corr[n]),
                               'significance': float((q[n] - 1) / (q[n] * ur_q[n])) if ur_q[n] > 0 else None}
                              for n in steps]}
            if u_rel > 0 and ur_q_corr[-1] > 2 * ur_q[-1]:
                warnings.append('With fully correlated step_relative errors the final Q uncertainty is more than twice '
                                'the reported independent value; justify the independence assumption.')
            weak = [n for n, row in enumerate(chain['rows']) if row['significance'] is not None
                    and abs(row['significance']) < 2]
            if weak:
                warnings.append(f'Q differs from 1 by less than 2 standard uncertainties at steps {weak}.')

        # Smooth correction: ln k = p(x), x = log10(I/I_ref), p(0) = 0, weighted Gauss-Newton on ln L.
        # A zero uncertainty (identical repeats, no step_relative) leaves the point estimate defined but not the
        # weights; fit unweighted and report no uncertainty rather than inventing one.
        unweighted = bool(np.any(ur_total <= 0))
        if unweighted:
            warnings.append('Some L have zero standard uncertainty (identical repeats and no step_relative); the fit '
                            'is unweighted and reports no covariance, chi-square, correction uncertainty or normalized '
                            'chain–fit difference.')
        y, weight = np.log(ratio), np.ones(count) if unweighted else 1 / ur_total**2
        levels = fit_levels(ia, ib, iab, reference)
        try:
            coef, iterations, converged = gauss_newton(y, weight, levels, degree, np.zeros(degree), 50)
        except np.linalg.LinAlgError as exc:
            raise ValueError('The fit is singular; use a lower fit.degree or a wider range of flux levels.') from exc
        if not converged:
            raise ArithmeticError('The nonlinearity fit did not converge in 50 Gauss-Newton iterations.')
        f, jac = model(coef, levels, degree)
        normal = jac.T @ (jac * weight[:, None])
        if np.linalg.cond(normal) > 1e12:
            raise ValueError('The fit is ill conditioned; use a lower fit.degree or a wider range of flux levels.')
        dof = count - degree
        table_levels = np.concatenate([[reference], iab])
        top_step = int(np.argmax(iab))
        top_index = 1 + top_step
        grad = powers(np.log10(table_levels / reference), degree)
        lnk = grad @ coef
        if unweighted:
            cov = u_lnk = residual = chi2 = None
        else:
            cov = np.linalg.inv(normal)
            residual = (y - f) * np.sqrt(weight)
            chi2 = float(residual @ residual)
            band = 3 * math.sqrt(2 / dof)
            if not 1 - band <= chi2 / dof <= 1 + band:
                warnings.append(f'Reduced chi-square {chi2 / dof:.3g} is outside 1 +/- {band:.3g}: the stated '
                                'uncertainties or the polynomial degree may not match the data.')
            u_lnk = np.sqrt(np.einsum('ni,ij,nj->n', grad, cov, grad))
        fit = {'model': 'ln k = sum_j a_j x^j, x = log10(I / reference_level)', 'degree': degree,
               'weighted': not unweighted, 'reference_level': float(reference), 'coefficients': coef.tolist(),
               'covariance': None if cov is None else cov.tolist(), 'chi_square': chi2, 'degrees_of_freedom': dof,
               'reduced_chi_square': None if chi2 is None else chi2 / dof, 'iterations': iterations,
               'normalized_residuals': None if residual is None else residual.tolist(),
               'measured_range': [float(min(ia.min(), ib.min())), float(iab.max())],
               'correction': [{'level': float(level), 'k_relative': float(math.exp(v)),
                               'relative_standard_uncertainty': None if u_lnk is None else float(u_lnk[i])}
                              for i, (level, v) in enumerate(zip(table_levels, lnk))]}
        consistency = None
        if not over:
            delta = np.log(q) - lnk[1:]
            worst = None if unweighted else float(np.max(np.abs(delta) / ur_q))
            consistency = {'max_abs_ln_difference': float(np.max(np.abs(delta))), 'max_difference_over_u_q': worst,
                           'status': 'UNAVAILABLE' if worst is None else 'CONSISTENT' if worst <= 1 else 'INCONSISTENT'}
            if worst is not None and worst > 1:
                warnings.append('The fit and the chain product differ by more than one chain standard uncertainty; '
                                'check fit.degree and the doubling of flux levels.')

        # Monte Carlo: scaled-shifted t for each mean (JCGM 101), declared PDF for step_relative. The t tails are not
        # truncated: if any draw gives a nonpositive signal or L the model is undefined there, so Monte Carlo is
        # withheld and the GUM results stand.
        rng = np.random.Generator(np.random.PCG64(seed))
        dof_t = repeats - 1
        top, final_q, invalid = [], [], 0
        for start in range(0, samples, CHUNK):
            size = min(CHUNK, samples - start)
            draw = means + t_scale * rng.standard_t(dof_t, size=(size, count, len(STATES)))
            d_ia, d_ib, d_iab = signals(draw)
            factor = np.ones((size, count))
            if distribution == 'normal':
                factor = 1 + rng.normal(0, u_rel, (size, count))
            elif distribution == 'rectangular':
                factor = 1 + rng.uniform(-math.sqrt(3) * u_rel, math.sqrt(3) * u_rel, (size, count))
            bad = np.any((d_ia <= 0) | (d_ib <= 0) | (d_iab <= 0) | (factor <= 0), axis=-1)
            if invalid or np.any(bad):
                invalid += int(np.count_nonzero(bad))
                continue
            d_ratio = d_iab / (d_ia + d_ib) * factor
            # Hold the fit abscissae, reference and evaluation level fixed, as in GUM.
            d_coef, _, _ = gauss_newton(np.log(d_ratio), np.broadcast_to(weight, d_ratio.shape), levels, degree,
                                        np.broadcast_to(coef, (size, degree)), 8)
            top.append(np.exp(np.sum(grad[top_index] * d_coef, axis=-1)))
            if not over:
                final_q.append(np.prod(d_ratio, axis=-1))
        top_k = math.exp(lnk[top_index])
        targets = {'k_at_top_level': (top_k, None if u_lnk is None else float(top_k * u_lnk[top_index]), top)}
        if not over:
            targets['final_chain_q'] = (float(q[-1]), float(q[-1] * ur_q[-1]), final_q)
        comparisons = {}
        for name, (nominal, gum_std, values) in targets.items():
            if invalid or gum_std is None:
                comparisons[name] = {'gum': {'estimate': nominal, 'standard_uncertainty': gum_std},
                                     'monte_carlo': None, 'status': 'UNAVAILABLE'}
            else:
                comparisons[name] = compare(nominal, gum_std, np.concatenate(values))
        if invalid:
            warnings.append(f'{invalid} of {samples} Monte Carlo draws gave a nonpositive signal or L; the Monte Carlo '
                            'model is undefined there, so its results are withheld and the GUM results are reported. '
                            'The t PDF of a mean of few repeats has heavy tails: add repeats or reduce the reading '
                            'noise.')
        if any(row['status'] == 'DISAGREE' for row in comparisons.values()):
            warnings.append('GUM and Monte Carlo disagree: check the reading spread, nonlinear behaviour and the fit, '
                            'and repeat Monte Carlo with more samples and another seed before choosing a result.')

    return {
        'signal_unit': unit, 'reference_level': float(reference), 'tolerances': tolerances,
        'steps': [{'step': n, 'repeats': dict(zip(STATES, repeats[n].tolist())),
                   'mean_reading': dict(zip(STATES, means[n].tolist())),
                   'standard_uncertainty_of_mean': dict(zip(STATES, u_mean[n].tolist())),
                   'signal': {'A': float(ia[n]), 'B': float(ib[n]), 'AB': float(iab[n])},
                   'l': float(ratio[n]), 'standard_uncertainty_l': float(u_ratio[n]),
                   'standard_uncertainty_l_type_a': float(u_type_a[n]), 'balance': float(balance[n]),
                   'doubling_to_next': float(doubling[n]) if n < count - 1 else None,
                   'ranges': None if ranges is None else {s: ranges[(n, s)] for s in STATES},
                   'mixed_ranges': n in mixed}
                  for n in steps],
        'chain': chain, 'fit': fit, 'consistency': consistency,
        'uncertainty': {'step_relative': None if u_rel == 0 else {'standard_uncertainty': u_rel,
                                                                  'distribution': distribution},
                        'monte_carlo': {'samples': samples, 'seed': seed, 'bit_generator': 'PCG64',
                                        'status': 'UNAVAILABLE' if invalid else 'AVAILABLE',
                                        'nonpositive_draw_fraction': invalid / samples},
                        'comparisons': comparisons},
        'assumptions': [
            'Readings in different steps are independent; step_relative errors are independent between steps.',
            'step_relative is one relative factor on each L, representing the net Type B effect on the ratio, such '
            'as the residual effect of source drift within a step. A scale common to A, B and AB cancels in L and '
            'should not be entered here.',
            'Each mean uses a scaled and shifted t PDF with n-1 degrees of freedom (JCGM 101); GUM uses its standard '
            'deviation sqrt((n-1)/(n-3)) s/sqrt(n).',
            'Monte Carlo keeps the fit abscissae, the reference level and the evaluation level at their nominal '
            'values, as GUM does; uncertainty in the abscissae is not propagated by either method.',
            'Apply the correction only within fit.measured_range; it is not extrapolated.',
        ],
        'warnings': warnings,
    }


if __name__ == '__main__':
    sys.exit(main(process))
