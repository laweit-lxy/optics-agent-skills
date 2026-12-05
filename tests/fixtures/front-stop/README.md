# Front-stop achromatic doublet

This synthetic prescription was built to test consistent import of a front stop and the primary wavelength. It has no historical source or OpticStudio reference.

The object is at infinity. The entrance pupil diameter is 20 mm, with fields at 0°, 5°, and 7°. The plane stop is surface 1, 10 mm ahead of the doublet. The glass declarations use only the SCHOTT catalog (`GCAT SCHOTT`).

| Surface | Radius (mm) | Following medium | Following thickness (mm) |
| --- | ---: | --- | ---: |
| 1 (stop) | ∞ | Air | 10 |
| 2 | 62.5 | N-BK7 | 6 |
| 3 | −45 | N-SF5 | 3 |
| 4 | −130 | Air | 97.03783729 |
| 5 (image) | ∞ | — | — |

| Line | Wavelength (µm) | Reference EFL (mm) |
| --- | ---: | ---: |
| F | 0.4861327 | 101.22923505 |
| d (default primary) | 0.5875618 | 101.24227094 |
| C | 0.6562725 | 101.31938360 |

The EFL references use a paraxial ray with initial height `y = 1` and reduced angle `u = nθ = 0`. Apply `u ← u − (n_after − n_before)y/R` at each interface and `y ← y + t u/n_after` through each gap. A plane contributes zero power. In air after the final refracting surface, `EFL = −1/u`. At each wavelength, compute the glass indices from the SCHOTT Sellmeier coefficients using `n² = 1 + Σ Bᵢλ²/(λ² − Cᵢ)`, with λ in µm. [Starting-point reference calculations](../../../lens-starting-points/README.md#reference-calculations)
