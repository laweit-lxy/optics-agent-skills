"""First-order and Monte Carlo propagation for a scalar measurement model."""
from dataclasses import dataclass
import math
from numbers import Real

import numpy as np


def _finite(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


@dataclass(frozen=True)
class Input:
    name: str
    estimate: float
    unit: str
    standard_uncertainty: float
    distribution: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip() or not isinstance(self.unit, str):
            raise ValueError('Each input needs a name and a unit string.')
        if not _finite(self.estimate):
            raise ValueError(f'{self.name}: estimate must be finite.')
        if self.distribution not in ('normal', 'rectangular', 'fixed'):
            raise ValueError(f'{self.name}: unsupported distribution.')
        std = self.standard_uncertainty
        if not _finite(std) or (std != 0 if self.distribution == 'fixed' else std <= 0):
            raise ValueError(f'{self.name}: standard uncertainty must be finite and positive, or zero for fixed inputs.')

    def bounds(self):
        """Endpoints for a rectangular PDF, also used for model domain checks."""
        half_width = math.sqrt(3) * self.standard_uncertainty
        lo, hi = self.estimate - half_width, self.estimate + half_width
        if not math.isfinite(lo) or not math.isfinite(hi):
            raise ValueError(f'{self.name}: rectangular support must be finite.')
        return lo, hi


def _correlation(inputs, correlations):
    by_name = {x.name: x for x in inputs}
    if not inputs or len(by_name) != len(inputs):
        raise ValueError('Supply at least one input and use unique names.')
    pairs = {}
    involved = set()
    for a, b, r in correlations:
        if a not in by_name or b not in by_name:
            raise ValueError(f'Unknown input in correlation ({a}, {b}).')
        if a == b:
            raise ValueError(f'Self-correlation is not allowed for {a}.')
        if by_name[a].distribution != 'normal' or by_name[b].distribution != 'normal':
            raise ValueError(f'Correlation ({a}, {b}) requires two normal inputs. Rectangular and fixed inputs '
                             'must be independent.')
        if not isinstance(r, Real) or isinstance(r, bool) or not -1 < r < 1:
            raise ValueError(f'Correlation ({a}, {b}) must be finite with |r| < 1. Use one shared input for |r| = 1.')
        if (a, b) in pairs or (b, a) in pairs:
            raise ValueError(f'Duplicate correlation ({a}, {b}).')
        pairs[a, b] = r
        involved.update((a, b))
    if not pairs:
        return None
    # Keep matrix columns in input order, independent of pair order.
    indices = [i for i, x in enumerate(inputs) if x.name in involved]
    columns = {inputs[i].name: j for j, i in enumerate(indices)}
    matrix = np.eye(len(indices))
    for (a, b), r in pairs.items():
        i, j = columns[a], columns[b]
        matrix[i, j] = matrix[j, i] = r
    try:
        lower = np.linalg.cholesky(matrix)
    except np.linalg.LinAlgError as exc:
        raise ValueError('The correlation matrix must be strictly positive definite.') from exc
    return indices, matrix, lower


def _derivative(model, centers, i, std):
    # Balance central-difference truncation and rounding at eps^(1/3) times
    # |x|, using u(x) at zero. Only a fixed zero lacks both scales. Use
    # one input unit there to report the derivative even though c*u is zero.
    scale = abs(centers[i]) or std or 1.
    h = math.ulp(1.)**(1 / 3) * scale
    plus, minus = centers.copy(), centers.copy()
    plus[i] += h
    minus[i] -= h
    return float((model(*plus) - model(*minus)) / (2 * h))


def compare(nominal, gum_std, values):
    """Return Monte Carlo statistics and the common moment comparison."""
    if np.all(values == values[0]):
        mean, std = float(values[0]), 0.
    else:
        mean, std = float(np.mean(values)), float(np.std(values, ddof=1))
    interval = np.quantile(values, [.025, .975]).tolist()
    scale = max(gum_std, std)
    rounding = 32 * np.finfo(np.float64).eps * max(abs(nominal), abs(mean))
    mean_delta, std_delta = abs(mean - nominal), abs(std - gum_std)
    mean_limit, std_limit = float(max(rounding, .10 * scale)), float(max(rounding, .05 * scale))
    agree = mean_delta <= mean_limit and std_delta <= std_limit
    return ({'mean': mean, 'standard_uncertainty': std, 'equal_tail_95_interval': interval},
            {'status': 'AGREE' if agree else 'DISAGREE', 'mean_absolute_difference': mean_delta,
             'mean_limit': mean_limit, 'std_absolute_difference': std_delta, 'std_limit': std_limit})


def propagate(model, inputs, *, sensitivities=None, correlations=(), samples=100_000, seed=0):
    """Evaluate model(*inputs) on scalar estimates and on vectors of draws.

    Supply derivatives in input order or omit them for central differences.
    Correlations are (name, name, r) triples. Unspecified pairs are independent.
    """
    inputs = tuple(inputs)
    correlation = _correlation(inputs, correlations)
    if type(samples) is not int or samples < 2:
        raise ValueError('Monte Carlo requires at least two samples.')
    centers = [x.estimate for x in inputs]
    nominal = float(model(*centers))
    if sensitivities is None:
        sensitivities = [_derivative(model, centers, i, x.standard_uncertainty) for i, x in enumerate(inputs)]
    components, rows = [], {}
    rng = np.random.Generator(np.random.PCG64(seed))
    draws = []
    for i, (x, sensitivity) in enumerate(zip(inputs, sensitivities, strict=True)):
        center, std = x.estimate, x.standard_uncertainty
        components.append(sensitivity * std)
        rows[x.name] = {'estimate': center, 'unit': x.unit, 'distribution': x.distribution,
                        'standard_uncertainty': std, 'sensitivity_per_input_unit': sensitivity,
                        'standard_uncertainty_contribution': abs(components[-1])}
        if correlation is not None and i in correlation[0]:
            draw = rng.standard_normal(samples)
        elif x.distribution == 'normal':
            draw = rng.normal(center, std, samples)
        elif x.distribution == 'rectangular':
            lo, hi = x.bounds()
            draw = rng.uniform(lo, hi, samples)
        else:
            draw = center
        draws.append(draw)

    if correlation is None:
        gum_std = math.hypot(*components)
    else:
        indices, matrix, lower = correlation
        # JCGM 100 Eq. 13: c^T V c = (u*c)^T R (u*c), with an identity
        # block for independent inputs. Clamp roundoff before taking the root.
        coupled = np.asarray(components)[indices]
        variance = float(coupled @ matrix @ coupled) + sum(v*v for i, v in enumerate(components) if i not in indices)
        gum_std = math.sqrt(max(variance, 0.))
        z = np.column_stack([draws[i] for i in indices])
        for i, column in zip(indices, (z @ lower.T).T):
            draws[i] = centers[i] + inputs[i].standard_uncertainty * column

    values = np.broadcast_to(model(*draws), (samples,))
    mc, comparison = compare(nominal, gum_std, values)
    mc.update(samples=samples, seed=seed, bit_generator='PCG64')
    return {'gum': {'estimate': nominal, 'standard_uncertainty': gum_std, 'budget': rows},
            'monte_carlo': mc, 'comparison': comparison}
