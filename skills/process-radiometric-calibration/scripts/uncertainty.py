"""Independent band-level input PDFs and a first-order/Monte Carlo comparison."""
import math

import numpy as np

import budget
from contract import keys, number

VARIABLES = ('band_radiance', 'band_solar_irradiance', 'earth_sun_distance_au', 'solar_zenith_deg')
UNITS = ('W/m^2/sr/um', 'W/m^2/um', 'au', 'deg')


def reflectance(radiance, irradiance, distance, zenith_deg):
    # This numeric model is used for both scalar estimates and MC draws. At this
    # boundary all quantities are already in the canonical units above.
    return np.pi * (radiance / irradiance) * distance**2 / np.cos(np.deg2rad(zenith_deg))


def propagate(spec, estimates):
    keys(spec, ('inputs',), ('samples', 'seed'))
    configs = spec['inputs']
    keys(configs, (), VARIABLES)
    if not configs:
        raise ValueError('uncertainty.inputs must specify at least one input.')
    samples = spec.get('samples', 100_000)
    seed = spec.get('seed', 0)
    for name, value, low, high in (('samples', samples, 10_000, 1_000_000), ('seed', seed, 0, 2**32 - 1)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f'uncertainty.{name} must be an integer in [{low}, {high}].')

    radiance, irradiance, distance, zenith_deg = estimates
    nominal = float(reflectance(*estimates))
    sensitivities = (
        float(reflectance(1., irradiance, distance, zenith_deg)),
        -nominal / irradiance,
        2 * nominal / distance,
        nominal * math.tan(math.radians(zenith_deg)) * (math.pi / 180),
    )
    inputs = []
    for name, unit, center in zip(VARIABLES, UNITS, estimates):
        if name in configs:
            row = configs[name]
            keys(row, ('distribution', 'standard_uncertainty'))
            distribution = row['distribution']
            std = number(row['standard_uncertainty'], f'{name}.standard_uncertainty')
            if std <= 0 or distribution not in ('rectangular', 'normal'):
                raise ValueError(f'{name}: use a positive standard_uncertainty and a supported distribution.')
            if distribution == 'normal' and name != 'band_radiance':
                raise ValueError(f'{name}: use a bounded rectangular PDF to keep all draws in the model domain.')
        else:
            std, distribution = 0., 'fixed'
        quantity = budget.Input(name, center, unit, std, distribution)
        if distribution == 'rectangular':
            lo, hi = quantity.bounds()
            if name in ('band_solar_irradiance', 'earth_sun_distance_au') and lo <= 0:
                raise ValueError(f'{name}: rectangular support must be strictly positive.')
            # A negative perturbed zenith is not a zenith angle; 90° is singular.
            if name == 'solar_zenith_deg' and not (0 <= lo and hi < 90):
                raise ValueError(f'{name}: rectangular support must lie in [0, 90) degrees.')
        inputs.append(quantity)

    result = budget.propagate(reflectance, inputs, sensitivities=sensitivities, samples=samples, seed=seed)
    agree = result['comparison']['status'] == 'AGREE'
    return {
        **result,
        'assumptions': ['Specified PDF parameters are treated as known and inputs as independent.',
                        'Variability of spectral shape and SRF, and correlations are not propagated.',
                        'Fixed-sample moment comparison, not a GUM coverage-interval validation.'],
        'warnings': [] if agree else [
            'GUM and Monte Carlo moments disagree: check input PDFs, near-zero denominators and model nonlinearity. '
            'Check Monte Carlo stability with more samples and another seed before choosing a reported uncertainty.'
        ],
    }
