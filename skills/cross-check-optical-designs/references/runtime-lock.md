# RayOptics runtime lock (policy r2)

## Pinned runtime

- Upstream: https://github.com/mjhoptics/ray-optics (BSD-3-Clause), commit `a3da58d6cd6312cca209e1840a91da09517fe60a` (upstream tag `v0.9.12`), package `0.9.12`. It includes the upstream fixes for inch units (`UNIT IN`/`INCH`) and for the infinite-object stand-in distance (see Policy behavior). Since the previous pin `c33277bb121160e29cb89d304769bea4c47c4cdb` it moves packaging to `pyproject.toml`, requires opticalglass 2.0.3, adds a CODE V special-materials framework and `.zar` test files, and fixes a reciprocated `grating_freq_um` (upstream issue #239); on the three reference samples every report value and the infinite-object stand-in distance are unchanged. `c33277bb` had added three upstream fixes since `383f38f4e9a8d22aa364adb1dd8e6345e2b791d0`: the `.zmx` importer applies `PWAV` (upstream issue #237); the `.zmx`, CODE V and OpticBench importers keep a stop declared on surface 1 (upstream issue #238); and the toroid sag uses the correct side of the sweep circle (upstream issue #232). `383f38f4` had added the merge of upstream PR #231 (a sign fix in Welford's intersection, upstream issue #233; a non-zero fallback for completely flat surfaces; tolerance of blocked chief rays and of missing real-height fields; XDAT-style `.zmx` parsing). Earlier pins were `5009d933ae525defcd799344ad94f80cc6177892` and `e25bc579116d31ed97fa1632f871e2801e8e956e`.
- Installed through pip from that commit (`requirements.txt`). The entry reads the commit pip records in `direct_url.json` and also recomputes a package manifest of the upstream Git tree (197 files, SHA-256 `927ff2912e28e3aef188d05575de3a397fb9f2971159ade704c64148ec4eae24`). Either matching the pin qualifies the source; a manifest difference alone usually means line-ending conversion at checkout and is recorded in the report. A fresh pip install from GitHub on Windows (2026-12-14 UTC) recorded the pinned commit; with Git's `core.autocrlf=true`, 140 of its 197 files were checked out with CRLF line endings and no other byte differed, so its manifest is `b0b792d380473dd2dfdee5658ecdb796c6af9d881a704b081e01cd4547272ea7` and the commit qualifies it.
- Python 3.12; opticalglass 2.0.3, NumPy 2.5.5, SciPy 1.18.1; the full set is in `requirements.txt`.
- The catalog/F-number policy `scripts/rayoptics_local_policy.py` is versioned with the entry; the report records its SHA-256.

From this skill's directory, install into a dedicated virtual environment and prepare the database while online (Git is required for the pinned RayOptics source):

```bash
python3.12 -m venv .venv-cross-check-optical-designs
.venv-cross-check-optical-designs/bin/python -m pip install -r requirements.txt
.venv-cross-check-optical-designs/bin/python -I scripts/setup_rii_database.py
```

On Windows use `.venv-cross-check-optical-designs\Scripts\python.exe` instead of `bin/python`. The repository's `setup-core` scripts run the same database setup step.

## Material database

opticalglass 2.0.3 calls `get_rii_libs()` when it initializes its central glass library, even for a ZMX that uses only bundled vendor catalogs. Upstream enables automatic download in that call. The cross-check adapter and diagnosis probe instead require a local snapshot and disable the upstream download function for the duration of the RayOptics runtime, restoring it on exit. They never install or update the database during a run.

Setup and runtime use the same directory precedence: `OPTICS_SKILLS_RII_DB`, then `refractiveindexinfodb`, then `~/.refractiveindex.info-database`. Use a local directory containing the extracted `catalog-nk.yml`, `catalog-n2.yml` and `data/` at its root. Online setup downloads commit `a66ef8805cdb200973fc7ae9181587e1d89d14eb` when the directory is absent. It reuses a matching snapshot and refuses to overwrite an existing path that does not match. For a disconnected machine, copy the prepared directory and point `OPTICS_SKILLS_RII_DB` at the copy.

The adapter checks `matches_pin` for the one selected directory before importing the engine. In the cross-check report, `configured: false` identifies use of the default path.

- 4,174 files; `catalog-nk.yml` SHA-256 `3a4a18908b03b99e258f4f329d8fc56e7d79757902a5153a212508a19a146cf1`; `catalog-n2.yml` SHA-256 `42db48e7361281e863c9d1995081cf87ba945477ecdc6ab4aae090e4cee1ae92`.

## First-run SyntaxWarning

The first import after installing compiles upstream modules and prints about ten `SyntaxWarning: invalid escape sequence` lines from docstrings. Later runs are silent. This is expected; do not patch upstream files.

## Policy behavior

- Named glass lookup obeys the declared GCAT order with exact names and no unrelated-catalog or model-glass fallback. Cooke resolves F2 to Hikari; Double-Gauss resolves F5 to Schott. Explicit blank, mirror and numeric records keep the original parser path.
- Paraxial F-number is compared with native ISFN, and real-ray working F-number with native WFNO. The latter traces the chief ray and four vignetted pupil-edge rays for centered on-axis systems; unsupported geometry fails a required working-F-number comparison.
- RayOptics keeps lengths in the file's unit (`model.system_units`). The report converts curvature to 1/mm and radii, thicknesses, first-order lengths (`efl`, `bfl`, `ffl`, `img_dist`, `img_ht`) and height fields to mm. F-numbers, magnification, indices and angle fields are unchanged. `model.import_info` keeps the original system units. The diagnosis probe uses the same units for its reported lengths.
- RayOptics replaces an infinite object with a finite distance chosen for about 1 nm of image shift (f²/z, clamped to 1e10–1e20 in the file's unit) and records it in `import_info` as `inf object`: 1e10 mm for Cooke, 10000749588.2 mm for Double-Gauss, about 3.3e15 mm for Hubble. An explicitly finite object distance is kept unchanged.
- A process-local Windows path shim, temporary cwd and Matplotlib cache, environment restoration, strict local paths, atomic output writing, source/reference hashes and explicit `--force` are retained. No installed package is patched; the catalog handler replacement is restored in `finally`.

## ZMX primary wavelength and stop

- Pins up to `383f38f4` ignored `PWAV` and selected the middle of the imported wavelength list, and could discard `STOP` on `SURF 1` because `set_stop` ran with only two interfaces loaded. The pinned commit fixes both in `rayoptics/zemax/zmxread.py` (upstream issues #237 and #238), so on the repository's test files the adapter applies no correction and `import_corrections` is empty.
- The adapter keeps both checks. It applies the file's `PWAV` when it refers to an imported wavelength and differs from the engine's selection, and applies the file's stop after all surfaces have loaded when the engine's stop differs. An unresolved stop fails `stop_surface_resolved` in the cross-check.
- After applying either correction, the adapter updates the in-memory model once. The cross-check records the changes in `model.import_corrections`, with `field`, `rayoptics_value`, `file_value`, and `reason`. For `reference_wvl`, the RayOptics value is a zero-based index and the file value is the one-based `PWAV` number. The RayOptics diagnostic probe records the same list as `import_corrections`.
- `rayoptics/zemax/zmxread.py:365–369` removes a trailing wavelength of exactly 550 nm when the list has multiple wavelengths. The pinned import retains this behavior.

## Regression evidence

The three samples in `tests/data/` pass the unchanged relative 1e-4 and absolute 1e-8 thresholds for EFL, paraxial F-number and real working F-number against independently measured OpticStudio 22.2.2 references (reproduced in OpticStudio 2024 R1 within `rtol=atol=1e-10`):

- Cooke: EFL 50.00039433779174 mm; real working F-number 4.978262613802968.
- Double-Gauss: EFL 100.0037478708372 mm; real working F-number 4.992598837826468.
- Hubble: EFL 57600.080998403595 mm; paraxial and real working F-number residuals about 1.4e-10 relative. This is not a claim of bitwise equality.
- The same Hubble prescription rewritten in `UNIT IN` and `UNIT INCH` reports the same mm values and passes the same comparison (`tests/test_cross_check_optical_designs.py`).

## Scope and requalification

Qualified for the three centered samples, not for arbitrary custom/ZAR catalogs, all conjugates, off-axis/decentered WFNO, GUI, spot/PSF/MTF, optimization or stray light. Do not turn an unavailable quantity into PASS or loosen tolerances. Any source, policy, dependency, database, parser, reference schema or numerical-definition change requires rerunning the repository test suite.
