"""Standalone analytic and sampling checks for the shared budget."""
import math
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import budget
import uncertainty

N, SEED = 100_000, 12345


def close(label, actual, expected, tolerance=1e-12):
    error = abs(actual - expected) / abs(expected)
    print(f'{label}: actual={actual:.15g} expected={expected:.15g} relative_error={error:.3g}')
    if not error <= tolerance:
        raise AssertionError(label)


def check_linear(label, result, expected):
    close(label + ' GUM', result['gum']['standard_uncertainty'], expected)
    std = result['monte_carlo']['standard_uncertainty']
    se = expected / math.sqrt(2 * (N - 1))
    print(f'{label} MC: std={std:.12g} error_in_SE={abs(std - expected) / se:.4g}')
    if not abs(std - expected) <= 4 * se:
        raise AssertionError(label)


def linear():
    a, b, u, v = 2., -3., .2, .1
    inputs = [budget.Input('x', 4., 'V', u, 'normal'), budget.Input('y', 2., 'V', v, 'normal')]
    for r in (-.8, 0., .6):
        result = budget.propagate(lambda x, y: a*x + b*y, inputs, sensitivities=(a, b),
                                  correlations=[('x', 'y', r)], samples=N, seed=SEED)
        expected = math.sqrt(a**2*u**2 + b**2*v**2 + 2*a*b*r*u*v)
        check_linear(f'r={r}', result, expected)


def product():
    x, y, u, v = 5., 3., .05, .06
    inputs = [budget.Input('x', x, 'm', u, 'rectangular'), budget.Input('y', y, 'm', v, 'rectangular')]
    result = budget.propagate(lambda a, b: a*b, inputs, sensitivities=(y, x), samples=N, seed=SEED)
    gum = result['gum']
    close('product relative GUM', gum['standard_uncertainty'] / gum['estimate'], math.hypot(u/x, v/y))
    print('product MC:', result['monte_carlo']['standard_uncertainty'], result['comparison']['status'])
    if result['comparison']['status'] != 'AGREE':
        raise AssertionError(result['comparison'])


def sensitivities():
    centers = (100., 1600., 1 / math.sqrt(1.033), 60.)
    inputs = [budget.Input(name, x, unit, u, 'rectangular')
              for name, unit, x, u in zip(uncertainty.VARIABLES, uncertainty.UNITS, centers, (2., 10., .001, .1))]
    spec = {'inputs': {x.name: {'distribution': x.distribution, 'standard_uncertainty': x.standard_uncertainty}
                       for x in inputs}, 'samples': 10_000}
    exact = uncertainty.propagate(spec, centers)['gum']['budget']
    numeric = budget.propagate(uncertainty.reflectance, inputs, samples=10_000)['gum']['budget']
    for name in uncertainty.VARIABLES:
        close(name, numeric[name]['sensitivity_per_input_unit'], exact[name]['sensitivity_per_input_unit'], 1e-7)

    # A unit-sized step would swamp the scale of both of these photocurrents.
    for center in (1e-7, 0.):
        current = budget.Input('I', center, 'A', 1e-9, 'normal')
        result = budget.propagate(lambda i: np.sin(i / 1e-7), [current], samples=1000)
        close(f'I={center}', result['gum']['budget']['I']['sensitivity_per_input_unit'],
              math.cos(center / 1e-7) / 1e-7, 1e-7)


def mixed():
    inputs = [budget.Input('a', 1., 'V', .2, 'normal'), budget.Input('w', 2., 'V', .1, 'rectangular'),
              budget.Input('b', 3., 'V', .3, 'normal'), budget.Input('k', 4., 'V', 0., 'fixed'),
              budget.Input('c', 5., 'V', .4, 'normal')]
    pairs = [('c', 'b', -.2), ('a', 'c', .3), ('b', 'a', .5)]
    coefficients = np.array([1., 2., -3., 4., .5])
    covariance = np.diag([.2**2, .1**2, .3**2, 0., .4**2])
    covariance[0, 2] = covariance[2, 0] = .5*.2*.3
    covariance[0, 4] = covariance[4, 0] = .3*.2*.4
    covariance[2, 4] = covariance[4, 2] = -.2*.3*.4
    rng = np.random.Generator(np.random.PCG64(SEED))
    rng.standard_normal(N)
    half = math.sqrt(3) * .1
    expected_w = rng.uniform(2. - half, 2. + half, N)

    def model(a, w, b, k, c):
        if np.ndim(w):
            np.testing.assert_array_equal(w, expected_w)
            print(f'mixed rectangular: {w.size} identical draws')
        return a + 2*w - 3*b + 4*k + .5*c

    result = budget.propagate(model, inputs, sensitivities=coefficients, correlations=pairs, samples=N, seed=SEED)
    check_linear('mixed', result, math.sqrt(coefficients @ covariance @ coefficients))


def fixed():
    zero = budget.propagate(lambda x: 2*x, [budget.Input('x', 0., 'V', 0., 'fixed')], samples=5)
    close('fixed zero sensitivity', zero['gum']['budget']['x']['sensitivity_per_input_unit'], 2.)
    result = budget.propagate(lambda x: x, [budget.Input('x', .1, 'V', 0., 'fixed')], samples=10_000)
    mc = result['monte_carlo']
    print('fixed:', mc['mean'], mc['standard_uncertainty'], result['comparison']['status'])
    if mc['mean'] != .1 or mc['standard_uncertainty'] != 0 or result['comparison']['status'] != 'AGREE':
        raise AssertionError(result)


def rejection(label, action):
    try:
        action()
    except ValueError as exc:
        print(f'{label}: ValueError: {exc}')
    else:
        raise AssertionError(f'{label}: expected ValueError')


def invalid():
    inputs = [budget.Input(name, 1., 'V', .1, 'normal') for name in 'abc']
    inputs += [budget.Input('w', 1., 'V', .1, 'rectangular'), budget.Input('k', 1., 'V', 0., 'fixed')]
    pair = ('a', 'b', .2)
    cases = [[('a', 'b', r)] for r in (1, -1, 1.1, -1.1, math.nan, math.inf, True, '0.5')]
    rejection('r=10^400', lambda: budget.propagate(lambda *args: sum(args), inputs,
                                                  correlations=[('a', 'b', 10**400)], samples=10))
    cases += [[('a', 'a', .2)], [('a', 'unknown', .2)], [pair, pair], [pair, ('b', 'a', .3)],
              [('a', 'b', .9), ('b', 'c', .9), ('a', 'c', -.9)], [('a', 'w', .1)], [('k', 'b', .1)]]
    for pairs in cases:
        rejection(str(pairs), lambda: budget.propagate(lambda *args: sum(args), inputs, correlations=pairs, samples=10))
    for pdf, std in [('normal', 0.), ('normal', -1.), ('rectangular', 0.), ('rectangular', -1.), ('fixed', .1)]:
        rejection(f'{pdf} u={std}', lambda: budget.Input('x', 1., 'V', std, pdf))


if __name__ == '__main__':
    linear()
    product()
    sensitivities()
    mixed()
    fixed()
    invalid()
    print('BUDGET-CHECKS PASS')
