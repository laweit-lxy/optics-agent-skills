"""Pinned Windows/Linux entry for the radiometric calibration skill."""
import csv
from fractions import Fraction
import math
import subprocess
import sys

from conftest import REPO, read_report

SKILL = REPO / 'skills' / 'process-radiometric-calibration'


def run(script, *args, isolated=True):
    return subprocess.run([sys.executable, '-X', 'utf8', *(['-I'] if isolated else []),
                           str(SKILL / script), *map(str, args)],
                          capture_output=True, text=True, encoding='utf-8', timeout=180)


def test_runtime_gate(out_dir):
    for isolated, expected in ((True, 'PASS'), (False, 'FAIL')):
        out = out_dir / expected
        process = run('scripts/contract.py', '--output-dir', out, isolated=isolated)
        assert process.returncode == (0 if isolated else 1), process.stdout + process.stderr
        report = read_report(out / 'environment.json')
        assert report['status'] == expected
        assert report['checks']['isolated_utf8'] == isolated
        assert report['mismatched_distributions'] == {}


def test_existing_output_is_unchanged(out_dir):
    marker = out_dir / 'report.json'
    marker.write_bytes(b'keep me')
    process = run('scripts/process.py', '--input', SKILL / 'examples' / 'input.json', '--output-dir', out_dir)
    assert process.returncode == 2, process.stdout + process.stderr
    assert list(out_dir.iterdir()) == [marker]
    assert marker.read_bytes() == b'keep me'


def test_analytic_and_failure_regressions(out_dir):
    out = out_dir / 'regression'
    process = run('tests/regression.py', '--output-dir', out)
    assert process.returncode == 0, process.stdout + process.stderr
    report = read_report(out / 'regression.json')
    assert report['status'] == 'PASS'
    assert {name: stats['comparison']['status'] for name, stats in report['comparisons'].items()} == {
        'linear': 'AGREE', 'reciprocal': 'DISAGREE',
    }
    nonlinearity = report['nonlinearity']
    assert {k: v['status'] for k, v in nonlinearity['linear'].items()} == {
        'k_at_top_level': 'AGREE', 'final_chain_q': 'AGREE',
    }
    assert nonlinearity['few_repeats']['status'] == 'AGREE'
    assert nonlinearity['fixed_reference']['status'] == 'AGREE'


def test_nonlinearity_example(out_dir):
    process = run('scripts/nonlinearity.py', '--input', SKILL / 'examples' / 'nonlinearity-input.json',
                  '--output-dir', out_dir / 'example')
    assert process.returncode == 0, process.stdout + process.stderr
    result = read_report(out_dir / 'example' / 'report.json')['result']
    assert result['chain']['status'] == 'AVAILABLE'
    assert result['consistency']['status'] == 'CONSISTENT'
    assert {v['status'] for v in result['uncertainty']['comparisons'].values()} == {'AGREE'}


def test_nonlinearity_measured_steps(out_dir):
    """Two measured flux-addition steps (Wang et al., OE.575558), each checked on its own.

    Provenance is in the fixture README. Per step: the means in the authors' 633nm.xlsx, Sheet1
    (ampere), and the linearity error as a fraction in system.xlsx, sheet 633nm.
    """
    authors = {0: ({'AB': 1.0260894e-6, 'A': 5.16091e-7, 'B': 5.09285e-7, 'D': -7.9876e-13},  # Sheet1 row 3
                   6.9496470541542438e-4),  # system.xlsx row 2
               1: ({'AB': 5.121586e-7, 'A': 2.578898e-7, 'B': 2.543638e-7, 'D': -8.88738e-13},  # Sheet1 row 4
                   -1.8718932434138853e-4)}  # system.xlsx row 3
    fixture = REPO / 'tests' / 'fixtures' / 'flux-addition-oe575558'
    readings = {}
    with (fixture / 'readings.csv').open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            readings.setdefault((int(row['step']), row['state']), []).append(Fraction(row['value']))
    assert {key: len(values) for key, values in readings.items()} == {
        (step, state): 50 for step in authors for state in ('D', 'A', 'B', 'AB')}

    process = run('scripts/nonlinearity.py', '--input', fixture / 'input.json', '--output-dir', out_dir / 'measured')
    assert process.returncode == 0, process.stdout + process.stderr
    steps = read_report(out_dir / 'measured' / 'report.json')['result']['steps']
    for n, (expected_means, published) in authors.items():
        means = {state: sum(readings[(n, state)]) / 50 for state in expected_means}
        # The state mapping.
        for state, mean in expected_means.items():
            assert math.isclose(means[state], mean, rel_tol=1e-10), (n, state)
        # Linearity error as a fraction, in exact rational arithmetic from the readings.
        error = (means['AB'] + means['D'] - means['A'] - means['B']) / (means['A'] + means['B'] - 2 * means['D'])
        assert math.isclose(error, published, rel_tol=1e-12), n
        if n == 0:  # The paper's +0.06949647 % (7 significant digits).
            assert abs(error - Fraction('6.949647e-4')) <= Fraction('5e-11')
        assert steps[n]['repeats'] == {'D': 50, 'A': 50, 'B': 50, 'AB': 50}
        # The module reports L = I_AB/(I_A+I_B) after dark subtraction, so L - 1 is the error above.
        # Float64 means of 50 readings put about 1e-14 of rounding on L; 1e-12 leaves margin and is
        # far below the 5e-11 rounding of the published +0.06949647 %.
        assert abs(Fraction(steps[n]['l']) - 1 - error) <= Fraction('1e-12'), n


def test_budget_checks():
    process = run('tests/budget_checks.py')
    assert process.returncode == 0, process.stdout + process.stderr
    assert 'BUDGET-CHECKS PASS' in process.stdout
