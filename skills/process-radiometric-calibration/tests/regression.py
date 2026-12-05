"""Analytic reference cases against the real isolated CLI (no pytest required)."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

SKILL = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL / 'scripts'))
from contract import dump, new_output, sha


def run(directory, *args, script='process.py'):
    return subprocess.run([sys.executable, '-X', 'utf8', '-I', str(SKILL / 'scripts' / script),
                           *map(str, args), '--output-dir', str(directory)],
                          capture_output=True, text=True, encoding='utf-8', timeout=90)


def run_case(root, name, data, *, failure=None):
    source = root / f'{name}.json'
    out = root / name
    dump(source, data)
    process = run(out, '--input', source)
    require(process.returncode == (1 if failure else 0), process.stdout + process.stderr)
    report = json.loads((out / 'report.json').read_text(encoding='utf-8'))
    require('configuration' in report['inputs'], f'{name}: input provenance missing')
    for row in report['inputs'].values():
        require(row['unchanged'] and row['sha256_before'] == row['sha256_after'] == sha(Path(row['path']).read_bytes()),
                f'{name}: input hash mismatch')
    if failure:
        require(report['status'] == 'FAIL' and report['result'] is None, f'{name}: result must be withheld')
        require(failure in report['error']['message'], f'{name}: wrong failure {report["error"]}')
    else:
        require(report['status'] == 'PASS', f'{name}: {report.get("error")}')
    return report['result']


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def close(actual, expected, name, *, rel_tol=1e-12):
    require(math.isclose(actual, expected, rel_tol=rel_tol, abs_tol=1e-15), f'{name}: {actual} != {expected}')


def table(root, name, text):
    with (root / name).open('x', encoding='utf-8') as stream:
        stream.write(text)


def regression(root):
    example = SKILL / 'examples'
    data = json.loads((example / 'input.json').read_text(encoding='utf-8'))
    for name in ('srf.csv', 'radiance.csv', 'solar.csv'):
        shutil.copyfile(example / name, root / name)

    # Rectangle + linear L on [0.4,0.6] um: integrals reduce to endpoint averages.
    baseline = run_case(root, 'rectangular-linear', data)
    close(baseline['srf']['raw_area_um'], .08, 'SRF area')
    close(baseline['band_radiance']['value'], 100, 'band radiance')
    toa = baseline['toa']
    close(toa['solar_irradiance_at_1_au']['value'], 1600, 'band irradiance')
    require(toa['solar_irradiance_at_1_au']['source'] == 'srf_convolution', 'wrong irradiance provenance')
    require(toa['day_of_year'] == 365, 'wrong DOY')
    close(toa['earth_sun_distance_au'], 1 / math.sqrt(1.033), 'distance')
    expected_rho = math.pi / (8 * 1.033)  # L/E=1/16, cos(60°)=1/2, d²=1/1.033
    close(toa['reflectance']['value'], expected_rho, 'TOA reflectance')
    linear = toa['uncertainty']
    expected_std = expected_rho * .02  # Only L varies with u(L)=2 and L=100.
    close(linear['gum']['standard_uncertainty'], expected_std, 'linear GUM standard uncertainty')
    mc = linear['monte_carlo']
    require(linear['comparison']['status'] == 'AGREE', 'linear MC should agree with GUM')
    close(mc['standard_uncertainty'], expected_std, 'linear MC standard uncertainty', rel_tol=.02)
    require(abs(mc['mean'] - expected_rho) < .02 * expected_std, 'linear MC mean outside sampling tolerance')
    for got, sign in zip(mc['equal_tail_95_interval'], (-1, 1)):
        require(abs(got - (expected_rho + sign * 1.959964 * expected_std)) < .03 * expected_std,
                'linear MC interval outside sampling tolerance')

    direct = copy.deepcopy(data)
    del direct['toa']['solar_spectrum']
    direct['toa']['band_solar_irradiance'] = {'value': 1.6, 'value_unit': 'W/m^2/nm'}
    toa_direct = run_case(root, 'direct-irradiance', direct)['toa']
    require(toa_direct['solar_irradiance_at_1_au']['source'] == 'direct_input', 'wrong direct provenance')
    close(toa_direct['reflectance']['value'], expected_rho, 'direct/convolved irradiance agreement')
    require(toa_direct['uncertainty']['monte_carlo'] == mc, 'same-seed Monte Carlo replay mismatch')

    joint = copy.deepcopy(direct)
    joint['toa']['acquisition_date'] = '2024-02-29'
    joint['toa']['uncertainty']['inputs'].update(
        band_solar_irradiance={'standard_uncertainty': 8, 'distribution': 'rectangular'},
        earth_sun_distance_au={'standard_uncertainty': .001, 'distribution': 'rectangular'},
        solar_zenith_deg={'standard_uncertainty': .5, 'distribution': 'rectangular'},
    )
    toa_joint = run_case(root, 'four-inputs-leap-day', joint)['toa']
    require(toa_joint['day_of_year'] == 60, 'leap-day DOY')
    distance = (1 + .033 * math.cos(120 * math.pi / 365))**-.5
    rho = math.pi * distance**2 / 8
    close(toa_joint['reflectance']['value'], rho, 'leap-day TOA')
    u_rel = math.sqrt(.02**2 + .005**2 + (.002 / distance)**2 + (math.sqrt(3) * math.pi / 360)**2)
    close(toa_joint['uncertainty']['gum']['standard_uncertainty'], rho * u_rel, 'four-input GUM')
    require(toa_joint['uncertainty']['comparison']['status'] == 'AGREE', 'small joint uncertainties should agree')

    # R=t and L=3t normalized to t=(lambda-0.4)/0.2. The mean is 3*(1/3)/(1/2)=2.
    srf_only = copy.deepcopy(data)
    del srf_only['toa']
    table(root, 'ramp.csv', '﻿wavelength,response\n0.4,0\n0.6,50\n')
    table(root, 'linear.csv', 'wavelength,value\n400,0\n600,3\n')
    product = copy.deepcopy(srf_only)
    product['srf'].update(csv='ramp.csv', wavelength_unit='um')
    product['radiance'].update(csv='linear.csv', wavelength_unit='nm', value_unit='W/m^2/sr/um')
    weighted = run_case(root, 'linear-product', product)
    close(weighted['band_radiance']['value'], 2, 'exact quadratic product integral')
    require(weighted['toa'] is None, 'unexpected TOA result in SRF-only mode')
    table(root, 'ramp-scaled.csv', 'wavelength,response\n0.4,0\n0.6,5\n')
    product['srf']['csv'] = 'ramp-scaled.csv'
    close(run_case(root, 'scaled-response', product)['band_radiance']['value'], 2, 'SRF scale invariance')

    # A spectrum kink not in the SRF knots must be included. Triangle area is 0.2.
    table(root, 'kink.csv', 'wavelength,value\n0.4,0\n0.45,2\n0.6,0\n')
    srf_only['radiance'].update(csv='kink.csv', value_unit='W/m^2/sr/um')
    close(run_case(root, 'merged-knots', srf_only)['band_radiance']['value'], 1, 'spectrum knot included')
    table(root, 'padded.csv', 'wavelength,response\n350,0\n400,0\n500,1\n600,0\n650,0\n')
    srf_only['srf']['csv'] = 'padded.csv'
    padded = run_case(root, 'zero-padding', srf_only)
    require(padded['srf']['support_um'] == [.4, .6], 'zero padding is not support')
    table(root, 'short.csv', 'wavelength,value\n0.401,0\n0.6,2\n')
    srf_only['radiance']['csv'] = 'short.csv'
    run_case(root, 'missing-shoulder', srf_only, failure='does not cover SRF support')
    invalid = copy.deepcopy(data)
    invalid['toa']['solar_spectrum'].update(csv='short.csv', wavelength_unit='um', columns=['wavelength', 'value'])
    run_case(root, 'short-solar-spectrum', invalid, failure='solar_spectrum range')
    invalid['srf']['csv'] = '../srf.csv'
    run_case(root, 'parent-traversal', invalid, failure='without traversal')
    invalid = copy.deepcopy(data)
    invalid['toa']['band_solar_irradiance'] = direct['toa']['band_solar_irradiance']
    run_case(root, 'ambiguous-solar-source', invalid, failure='requires exactly one')
    invalid = copy.deepcopy(direct)
    invalid['toa']['band_solar_irradiance']['value'] = 0
    run_case(root, 'zero-irradiance', invalid, failure='must be positive and finite')
    table(root, 'zero.csv', 'wavelength,response\n400,0\n600,0\n')
    invalid = copy.deepcopy(data)
    invalid['srf']['csv'] = 'zero.csv'
    run_case(root, 'zero-srf', invalid, failure='positive area')
    table(root, 'duplicate.csv', 'wavelength,response\n400,1\n400,1\n')
    invalid['srf']['csv'] = 'duplicate.csv'
    run_case(root, 'duplicate-wavelength', invalid, failure='strictly increasing')
    invalid = copy.deepcopy(data)
    invalid['radiance']['value_unit'] = 'W/m^2/sr'
    run_case(root, 'missing-density-unit', invalid, failure='Unsupported value_unit')

    # A uniform error in irradiance on [100,3100] W/m^2/um makes 1/E sharply nonlinear.
    nonlinear = copy.deepcopy(direct)
    nonlinear['toa']['uncertainty']['inputs'] = {
        'band_solar_irradiance': {'standard_uncertainty': 1500 / math.sqrt(3), 'distribution': 'rectangular'},
    }
    divergent = run_case(root, 'reciprocal-nonlinearity', nonlinear)['toa']['uncertainty']
    require(divergent['comparison']['status'] == 'DISAGREE' and divergent['warnings'], 'nonlinearity not flagged')
    factor = expected_rho * 1600
    exact_mean = factor * math.log(3100 / 100) / 3000
    exact_std = factor * math.sqrt(1 / (100 * 3100) - (math.log(31) / 3000)**2)
    close(divergent['monte_carlo']['mean'], exact_mean, 'reciprocal MC mean', rel_tol=.02)
    close(divergent['monte_carlo']['standard_uncertainty'], exact_std, 'reciprocal MC standard uncertainty', rel_tol=.03)
    nonlinear['toa']['uncertainty']['inputs']['band_solar_irradiance']['standard_uncertainty'] = 1000
    run_case(root, 'out-of-domain-irradiance-pdf', nonlinear, failure='support must be strictly positive')
    nonlinear['toa']['uncertainty']['inputs'] = {
        'solar_zenith_deg': {'standard_uncertainty': 20, 'distribution': 'rectangular'},
    }
    run_case(root, 'out-of-domain-zenith-pdf', nonlinear, failure='support must lie in [0, 90)')

    return {'status': 'PASS', 'band_radiance': baseline['band_radiance'],
            'band_irradiance': toa['solar_irradiance_at_1_au'], 'reflectance': toa['reflectance'],
            'comparisons': {key: {k: row[k] for k in ('gum', 'monte_carlo', 'comparison')}
                            for key, row in (('linear', linear), ('reciprocal', divergent))},
            'nonlinearity': nonlinearity_regression(root)}


def poly_reading(phi, coef):
    """Reading I with ln k = sum_j coef_j log10(I)^j (reference level 1), solved by fixed point."""
    reading = phi
    for _ in range(200):
        reading = math.exp(sum(c * math.log10(reading)**(j + 1) for j, c in enumerate(coef))) * phi
    return reading


def write_readings(root, name, fluxes, response, *, repeats=50, spread=1e-4, dark=.02, ranges=None):
    """Symmetric +/- spread around each exact reading keeps every mean exact."""
    lines = ['step,state,value' + (',range' if ranges else '')]
    for step, (phi_a, phi_b) in enumerate(fluxes):
        exact = {'D': dark, 'A': response(phi_a) + dark, 'B': response(phi_b) + dark,
                 'AB': response(phi_a + phi_b) + dark}
        for state, value in exact.items():
            half = spread * (value - dark if state != 'D' else 1e-2)
            suffix = f',{ranges(step, state)}' if ranges else ''
            lines += [f'{step},{state},{value + (half if i % 2 else -half)!r}{suffix}' for i in range(repeats)]
    table(root, f'{name}.csv', '\n'.join(lines) + '\n')
    return {'readings': {'csv': f'{name}.csv'}, 'signal_unit': 'nA', 'fit': {'degree': 2}}


def nonlinearity_case(root, name, data, *, failure=None):
    source, out = root / f'{name}.json', root / name
    dump(source, data)
    process = run(out, '--input', source, script='nonlinearity.py')
    require(process.returncode == (1 if failure else 0), process.stdout + process.stderr)
    report = json.loads((out / 'report.json').read_text(encoding='utf-8'))
    require(all(row['unchanged'] for row in report['inputs'].values()), f'{name}: input hash mismatch')
    if failure:
        require(report['status'] == 'FAIL' and report['result'] is None, f'{name}: result must be withheld')
        require(failure in report['error']['message'], f'{name}: wrong failure {report["error"]}')
        return None
    require(report['status'] == 'PASS', f'{name}: {report.get("error")}')
    return report['result']


def nonlinearity_regression(root):
    doubling = [(2.**n, 2.**n) for n in range(10)]

    # An ideal detector: every L is exactly 1 and the fit is zero.
    linear = nonlinearity_case(root, 'nl-linear', write_readings(root, 'nl-linear', doubling, lambda phi: phi))
    require(all(abs(row['l'] - 1) < 1e-14 for row in linear['steps']), 'linear detector L != 1')
    require(all(abs(row['q'] - 1) < 1e-13 for row in linear['chain']['rows']), 'linear detector Q != 1')
    require(max(map(abs, linear['fit']['coefficients'])) < 1e-12, 'linear detector fit is not zero')
    # Step 0: u(A)=u(B)=1e-4/7, u(AB)=2e-4/7, u(D)=1e-6/7 and sensitivities 1/2 (D, AB) and -1/2 (A, B).
    close(linear['steps'][0]['standard_uncertainty_l'], 1e-4 / 7 * math.sqrt(1.5 + 2.5e-5), 'GUM u(L) at step 0',
          rel_tol=1e-10)
    comparisons = linear['uncertainty']['comparisons']
    require({k: v['status'] for k, v in comparisons.items()} == {'k_at_top_level': 'AGREE', 'final_chain_q': 'AGREE'},
            'linear detector GUM and Monte Carlo should agree with 50 repeats')

    # k(phi)=1+beta*phi with exact doubling: the chain is model free and exact.
    beta = 1e-4
    chain = nonlinearity_case(root, 'nl-chain', write_readings(root, 'nl-chain', doubling,
                                                                 lambda phi: (1 + beta * phi) * phi))['chain']
    require(chain['status'] == 'AVAILABLE', 'exact doubling must give a chain')
    for n, row in enumerate(chain['rows']):
        close(row['q'], (1 + beta * 2**(n + 1)) / (1 + beta), f'chain Q step {n}')

    # ln k polynomial in log10(I), A/B 3 % apart and 4 % off doubling: the fit recovers k ratios.
    truth = (1e-4, 2e-5)
    fluxes, c = [], 1.
    for _ in range(10):
        fluxes.append((c, 1.03 * c))
        c *= 2.08
    response = lambda phi: poly_reading(phi, truth)
    data = write_readings(root, 'nl-unbalanced', fluxes, response)
    unbalanced = nonlinearity_case(root, 'nl-unbalanced', data)
    fit = unbalanced['fit']
    p_true = lambda level: sum(t * math.log10(level)**(j + 1) for j, t in enumerate(truth))
    for row in fit['correction']:
        expected = math.exp(p_true(row['level']) - p_true(fit['reference_level']))
        close(row['k_relative'], expected, f'fitted k at {row["level"]}', rel_tol=1e-10)
    require(max(abs(row['doubling_to_next'] - .04) for row in unbalanced['steps'][:-1]) < 1e-3, 'doubling offset')
    require(unbalanced['chain']['status'] == 'AVAILABLE', 'a 4 % doubling offset is within the default tolerance')
    data['doubling_tolerance'] = .03
    tight = nonlinearity_case(root, 'nl-tight', data)
    require(tight['chain']['status'] == 'UNAVAILABLE' and tight['chain']['rows'] is None, 'chain must be withheld')
    require(tight['fit']['coefficients'] == fit['coefficients'], 'the fit must not depend on the chain tolerance')

    # Four repeats: the t3 PDF has three times the variance of s^2/n, so GUM and Monte Carlo disagree.
    few = nonlinearity_case(root, 'nl-few-repeats', write_readings(root, 'nl-few-repeats', doubling,
                                                                     lambda phi: phi, repeats=4))
    mc = few['uncertainty']['comparisons']['final_chain_q']
    require(mc['status'] == 'DISAGREE', 'four repeats should disagree')
    close(mc['monte_carlo']['standard_uncertainty'], math.sqrt(3) * mc['gum']['standard_uncertainty'],
          'scaled t variance', rel_tol=.1)

    mixed = write_readings(root, 'nl-ranges', doubling, lambda phi: phi,
                           ranges=lambda step, state: 'G7' if (step, state) == (3, 'AB') else 'G8')
    ranged = nonlinearity_case(root, 'nl-ranges', mixed)
    require([row['step'] for row in ranged['steps'] if row['mixed_ranges']] == [3], 'mixed range not flagged')
    require(any('different ranges' in w for w in ranged['warnings']), 'mixed range warning missing')

    nonlinearity_case(root, 'nl-three-repeats', write_readings(root, 'nl-three-repeats', doubling, lambda phi: phi,
                                                                 repeats=3), failure='at least 4 are required')
    nonlinearity_case(root, 'nl-negative', write_readings(root, 'nl-negative', [(1., 1.), (2., 2.), (4., 4.)],
                                                            lambda phi: phi - 3.), failure='must be positive')
    nonlinearity_case(root, 'nl-cancelling', write_readings(root, 'nl-cancelling', [(1., -1.), (2., 2.), (4., 4.)],
                                                              lambda phi: phi), failure='must be positive')
    return {'linear': comparisons, 'chain_final_q': chain['rows'][-1]['q'],
            'unbalanced_fit': {k: fit[k] for k in ('coefficients', 'reduced_chi_square', 'reference_level')},
            'few_repeats': mc}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    out = new_output(parser.parse_args().output_dir)
    try:
        summary = regression(out)
    except (AssertionError, OSError, ValueError, KeyError) as exc:
        summary = {'status': 'FAIL', 'error': str(exc)}
    dump(out / 'regression.json', summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
