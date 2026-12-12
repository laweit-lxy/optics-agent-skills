# optics-agent-skills

[![regression](https://github.com/laweit-lxy/optics-agent-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/laweit-lxy/optics-agent-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/laweit-lxy/optics-agent-skills/blob/main/docs/examples/cooke/cooke_diagnosis_colab.ipynb)

Agent skills for optical design that you can check. An AI coding agent (Claude Code, Codex, an MCP client, or anything that reads `SKILL.md`) gets pinned, open-source optics engines, strict read-only handling of your lens files, a second engine that independently re-derives the numbers, and a diagnosis that tests causes and reports remaining differences.

The [project guide](https://laweit-lxy.github.io/optics-agent-skills/) summarizes what the skills do and walks through the [recorded Cooke triplet diagnosis](https://laweit-lxy.github.io/optics-agent-skills/cooke.html) with the source of each number.

To run the lens tools without an AI client or an internet connection, see [Offline and NDA use](#offline-and-nda-use).

What your agent can do with a local `.zmx` prescription:

- **Analyze read-only**: compute EFL, F-number, spot, OPD, and FFT PSF/MTF with Optiland 0.6.3, verifying file SHA-256 before and after.
- **Cross-check independently**: reload the same `.zmx` in RayOptics (`c33277bb`), audit surfaces/stop/fields/glass catalogs, and flag `PASS` or `MISMATCH`.
- **Diagnose discrepancies**: test glass catalog, object distance, ray aiming, vignetting, and pupil coordinates one variable at a time instead of guessing.
- **Start from verified lenses**: pick from five classic sequential starting points (Cooke, Double-Gauss, Tessar, Petzval, Retrofocus) checked by both engines.

## One `.zmx`, two EFLs: the Cooke triplet

Optiland 0.6.3 reads the public Cooke triplet sample with a paraxial EFL of 49.999783 mm at 550 nm. RayOptics reads 50.000394 mm, the value OpticStudio 22.2.2 gave for the same file. The diagnosis traces the 0.611 µm difference to the glass catalog: the file declares `GCAT HIKARI SCHOTT`, and Optiland 0.6.3 takes the F2 after surface 3 from Schott, while RayOptics takes it from Hikari. With only that glass switched to Hikari, Optiland also gives 50.000394 mm, matching RayOptics and the saved OpticStudio 22.2.2 EFL. This is a format-import consistency regression case in which the 4.6×10⁻⁶ index difference is about 1/100 of SCHOTT's standard nd tolerance (±5×10⁻⁴, step 3 in SCHOTT TIE-29).

1. Without installing anything: read the [recorded report](docs/examples/cooke/README.md), or run the live diagnosis in your browser with [Google Colab](https://colab.research.google.com/github/laweit-lxy/optics-agent-skills/blob/main/docs/examples/cooke/cooke_diagnosis_colab.ipynb).
2. Reproduce locally: set up the two core Python 3.12 environments (`./scripts/setup-core.sh` on Linux/macOS or `.\scripts\setup-core.ps1` on Windows; manual commands in the [reproduction guide](docs/reproduce-cooke.md)), then run on Linux:

   ```bash
   .venv-design-optical-systems/bin/python skills/diagnose-optical-discrepancies/scripts/diagnose.py \
     --input-zmx "$PWD/tests/data/cooke/cooke-6cd4da4.zmx" \
     --reference-json "$PWD/tests/data/cooke/cooke-native-reference.json" \
     --output-dir "$PWD/out/cooke-diagnosis"
   ```

Optiland and RayOptics run live on your machine; the OpticStudio value is a saved reference. You need no MCP server, agent client or OpticStudio license.

<img src="docs/cooke-case.svg" width="880" alt="Cooke triplet: the F2 glass catalog shifts the effective focal length by 0.611 µm, and matching pupil coordinates brings all 12 paired rays within tolerance.">

> A format-import consistency regression case. Cooke triplet at 550 nm. (a) Optiland 0.6.3 baseline meridional ray layout, five rays per field at 0°, 14° and 20°; lens heights follow the plotted ray envelope. (b) Paraxial effective focal length (EFL) relative to 50 mm; the dashed vertical line marks the shared value for HIKARI F2, RayOptics and the saved OpticStudio 22.2.2 reference. (c) Largest distance between paired Optiland and RayOptics image intercepts after each test, over 12 rays: 3 fields × (1 chief ray + 3 pupil-edge rays). The line connects the baseline and retained settings. The open circle marks the reverted field-vignetting trial. Object distance was not run because its estimated effect was below tolerance, so it has no point. The glass-catalog swap is kept because it makes EFL and working F/# agree; iterative ray aiming is kept because it clears both off-axis chief-ray differences, although the largest edge-ray difference grows. Numbers above the points count paired rays above the 10⁻⁴ mm tolerance.

## Skills

| Skill | Engine | What it does |
| --- | --- | --- |
| [`design-optical-systems`](skills/design-optical-systems/SKILL.md) | [Optiland](https://github.com/optiland/optiland) 0.6.3 | Analyzes a sequential `.zmx` prescription: EFL, F-number, spot, OPD and FFT PSF/MTF. Qualifies each run with built-in Cooke checks (including a three-point radius sweep), independent OpticStudio Hubble values, and Double-Gauss/Hubble ZMX round-trips. |
| [`cross-check-optical-designs`](skills/cross-check-optical-designs/SKILL.md) | [RayOptics](https://github.com/mjhoptics/ray-optics) @ `c33277bb` | Independently loads the same `.zmx`, audits surfaces, stop, fields and glass-catalog resolution, and compares EFL and paraxial F-number against an Optiland report, or EFL and supplied paraxial/real working F-numbers against an OpticStudio reference. Returns `PASS`, `INSPECTED`, `MISMATCH` or `FAIL`. |
| [`diagnose-optical-discrepancies`](skills/diagnose-optical-discrepancies/SKILL.md) | Optiland + RayOptics | Explains a disagreement: compares both imported prescriptions surface by surface, then tests first-order and real-ray differences with glass-catalog, object-distance, ray-aiming, field-vignetting and pupil-coordinate experiments. Returns `AGREE`, `EXPLAINED` or `UNRESOLVED` with confirmed causes. |
| [`analyze-optical-designs`](skills/analyze-optical-designs/SKILL.md) | [Chromatix](https://github.com/chromatix-team/chromatix) + [Prysm](https://github.com/brandondube/prysm) (JAX) | Scalar wave optics: Fresnel/Fraunhofer/angular-spectrum propagation, pupil- and Zernike-based PSF/MTF/OTF, differentiable inverse design. Qualifies with energy-conservation, automatic-differentiation gradient and analytic diffraction-limited MTF checks. |
| [`calibrate-spectral-wavelength`](skills/calibrate-spectral-wavelength/SKILL.md) | [RASCAL](https://github.com/jveitchmichaelis/rascal) 0.3.11 | Fits a pixel-to-wavelength polynomial from peak positions you supply and a lamp or custom line list. Reports every assignment and rejection, fit and holdout errors, and withholds the coefficients when a check fails. Qualified on a synthetic Hg/Ar/Ne spectrum, not on real lamp data. |
| [`build-optomechanical-parts`](skills/build-optomechanical-parts/SKILL.md) | [CadQuery](https://github.com/CadQuery/cadquery) 2.8.0 | Builds nominal aperture mounts, baffled tubes and rigid assemblies from dimensions in a JSON file. Exports STEP and STL and checks analytic volume, bounds, the STEP roundtrip and the pose of each placed part. No tolerances, threads or collision checks. |
| [`process-radiometric-calibration`](skills/process-radiometric-calibration/SKILL.md) | [NumPy](https://numpy.org/) 2.5.5 | Convolves spectral radiance with one band response and computes top-of-atmosphere reflectance; measures detector nonlinearity from flux-addition readings and fits a response correction. Both compare GUM and Monte Carlo uncertainty. Use already-calibrated spectra; no DN conversion or atmospheric correction. |

## Classic lens starting points

The [starting-point catalog](lens-starting-points/README.md) includes five centered sequential forms: Cooke triplet, Double-Gauss, Tessar, field-flattened Petzval and retrofocus wide-angle. Each entry records its source and first-order reference values. Both Optiland and RayOptics check the imported focal length and paraxial F-number; the checks do not qualify field illumination or manufacturability. Copy a prescription before adapting it.

## Why cross-check, and why diagnose

Every lens-design program imports a `.zmx` file a little differently. The three engines below evaluate the same prescriptions. The diagnosis changes one setting at a time in Optiland while holding RayOptics fixed. Differences the experiments do not remove stay unresolved:

<img src="docs/diagnosis-flow.svg" width="880" alt="Diagnostic workflow: Optiland and RayOptics read the same read-only Zemax prescription and their imports, first-order values and real rays are compared. No output difference above tolerance returns AGREE. Remaining output differences trigger tests on Optiland, run one at a time and kept only when they remove a difference, ending in EXPLAINED or UNRESOLVED. Incompatible inputs return UNRESOLVED without testing.">

| Sample | OpticStudio 22.2.2 EFL (mm) | RayOptics EFL (mm) | Optiland EFL (mm) | Diagnosis |
| --- | --- | --- | --- | --- |
| Cooke triplet | 50.000394 | 50.000394 | 49.999783 | The file declares `GCAT HIKARI SCHOTT`. RayOptics takes F2 from Hikari, Optiland 0.6.3 from Schott (index Δ ≈ 4.6e-6 at 550 nm); about 1/100 of SCHOTT's standard nd tolerance. With Hikari F2, Optiland gives 50.000394 mm, matching RayOptics and the saved OpticStudio 22.2.2 EFL. Optiland 0.6.3 already ranks same-named glasses in the GCAT catalogs by the nd/Vd on the `GLAS` line, and that is why it picks Schott F2: both F2 entries match this file's nd to about 3e-6, and Schott's Vd is the closer one. Optiland's unreleased `master` ([optiland#930](https://github.com/optiland/optiland/issues/930)) looks up named glasses only in the declared GCAT catalogs and still ranks matches by a usable nd and, if present, Vd, with GCAT order breaking ties or deciding when nd is unusable; 0.6.3 falls back to a lookup across all catalogs when GCAT resolution does not apply. For this file it would still pick Schott F2 (worked out from the reader code, not run). |
| Double-Gauss | 100.003748 | 100.003748 | 100.003748 | Four glasses lack an Optiland catalog label; RayOptics reports Schott and both engines evaluate the same sampled indices. |
| Hubble | 57600.081 | 57600.081 | 57600.081 | RayOptics replaces the infinite object with a finite distance chosen for about 1 nm of image shift (about 3.3e15 mm here). The engines agree within tolerance and the diagnosis returns `AGREE`. |

Off-axis chief rays agree after iterative aiming at the real stop. The effective field-vignetting coordinates already agree. Matching the actual stop intercepts reduces the maximum pupil-edge image difference from 0.024685 mm to about 2.7e-8 mm for Cooke and from 0.001588 mm to about 1.1e-7 mm for Double-Gauss. The report retains both imported prescriptions in a surface-by-surface table. The OpticStudio values are independent measurements kept in [`tests/data`](tests/data); CI reruns the open-source engines against them on Linux and Windows.

## Install

Each engine runs in its own pinned Python 3.12 environment, because the engines pin different NumPy versions. Most users only need the two core lens-analysis and cross-check environments (`Optiland` + `RayOptics`):

```bash
git clone https://github.com/laweit-lxy/optics-agent-skills
cd optics-agent-skills
./scripts/setup-core.sh              # Linux / macOS (add --with-mcp to also install the MCP server)
```

On Windows PowerShell:

```powershell
git clone https://github.com/laweit-lxy/optics-agent-skills
cd optics-agent-skills
.\scripts\setup-core.ps1             # add -WithMcp to also install the MCP server
```

To add any of the optional skills (wave optics, wavelength calibration, optomechanical CAD, radiometric calibration), create only the environments you need in the repository root:

```bash
for skill in analyze-optical-designs calibrate-spectral-wavelength build-optomechanical-parts process-radiometric-calibration; do
  python3.12 -m venv .venv-$skill && .venv-$skill/bin/pip install -r skills/$skill/requirements.txt
done
```

On Windows use `.venv-<skill>\Scripts\pip.exe`. The cross-check environment needs Git, because RayOptics is installed from its pinned commit. The diagnosis and the MCP server find environments named `.venv-<skill>` in the repository root. For environments elsewhere, set `OPTICS_SKILLS_PYTHON_DESIGN`, `OPTICS_SKILLS_PYTHON_CROSSCHECK` and `OPTICS_SKILLS_PYTHON_ANALYZE` to their interpreters.

Claude Code:

```
/plugin marketplace add laweit-lxy/optics-agent-skills
/plugin install optics-agent-skills@optics-agent-skills
```

Codex: copy or link the folders under `skills/` into `~/.codex/skills/`. The diagnosis skill also needs the repository's `src/` folder next to `skills/`, so link the skill from a full clone.

## MCP server

The shared core in `src/optics_agent_skills` is standard library only. The same code serves the skills, a command line and an MCP server (stdio, `mcp` 2.3.0):

```bash
python3.12 -m venv .venv-mcp && .venv-mcp/bin/pip install -e ".[mcp]"
```

Install from a clone with `pip install -e .`. The core runs the scripts under `skills/` and lists the samples in `tests/data`; a regular (non-editable) wheel does not contain them, so the server reports an error instead of running.

```json
{
  "mcpServers": {
    "optics-agent-skills": {
      "command": "/absolute/path/optics-agent-skills/.venv-mcp/bin/optics-agent-skills",
      "args": ["serve"],
      "env": { "OPTICS_SKILLS_OUTPUT_ROOT": "/absolute/path/for/reports" }
    }
  }
}
```

Tools: `list_samples`, `analyze_prescription`, `cross_check_prescription`, `diagnose_discrepancies`, `wave_optics_self_test`, `server_info`. Run the wavelength calibration, radiometric calibration and optomechanical scripts directly; they are not exposed as tools. The MCP tools take absolute local paths, never modify the input, and write every report into a new directory under `OPTICS_SKILLS_OUTPUT_ROOT`.

## Try it

```bash
.venv-design-optical-systems/bin/python skills/design-optical-systems/scripts/optiland_regression.py \
  --input-zmx "$PWD/tests/data/cooke/cooke-6cd4da4.zmx" --output "$PWD/out/cooke-optiland.json"

.venv-cross-check-optical-designs/bin/python skills/cross-check-optical-designs/scripts/rayoptics_crosscheck.py \
  --input-zmx "$PWD/tests/data/cooke/cooke-6cd4da4.zmx" \
  --reference-json "$PWD/tests/data/cooke/cooke-native-reference.json" \
  --output "$PWD/out/cooke-crosscheck.json"

python3 skills/diagnose-optical-discrepancies/scripts/diagnose.py \
  --input-zmx "$PWD/tests/data/cooke/cooke-6cd4da4.zmx" \
  --reference-json "$PWD/tests/data/cooke/cooke-native-reference.json" \
  --output-dir "$PWD/out/cooke-diagnosis"
```

Use absolute paths; every script rejects a relative `.zmx` path. Existing reports and non-empty output directories are never overwritten without `--force`. Source files are hashed before and after every run.

## Offline and NDA use

The Optiland analysis, RayOptics cross-check and two-engine diagnosis read local files and write local reports. The core setup scripts install the engine environments and download the pinned RefractiveIndex.INFO database (`a66ef88`) once if it is missing. After setup, the three tools run without network access, a model API, an agent, or an MCP server. The RayOptics cross-check and diagnosis report a missing database instead of downloading it at runtime. For manual setup and database locations, see the [RayOptics runtime lock](skills/cross-check-optical-designs/references/runtime-lock.md#material-database).

The `offline` jobs in the [regression workflow](https://github.com/laweit-lxy/optics-agent-skills/actions/workflows/ci.yml) prepare the database while online and then use the public Cooke sample to test offline execution. Both environments must pass a connectivity check before isolation and fail both the direct TCP and HTTPS probes afterward. Linux runs the tests in a network namespace without an external route. Windows blocks outbound connections from the two engine interpreters, including their base executables; the system DNS service is outside those rules, so DNS results are logged but do not decide the check. A Python audit hook separately checks for the monitored socket, DNS and HTTP calls while the tools run. The jobs publish the probe logs, audit log and reports.

### Run directly from a terminal

From the repository root after setting up both engines and the database, use absolute paths for inputs and outputs. The commands below use the public sample and saved OpticStudio reference. `--output` and `--output-dir` write reports, not changes to the `.zmx`; the tools compare the source SHA-256 before and after each run. Use new report paths when rerunning.

Linux:

```bash
zmx="$PWD/tests/data/cooke/cooke-6cd4da4.zmx"
ref="$PWD/tests/data/cooke/cooke-native-reference.json"
out="$PWD/out/cooke-offline"
.venv-design-optical-systems/bin/python -I skills/design-optical-systems/scripts/optiland_regression.py \
  --input-zmx "$zmx" --output "$out/optiland.json"
.venv-cross-check-optical-designs/bin/python -I skills/cross-check-optical-designs/scripts/rayoptics_crosscheck.py \
  --input-zmx "$zmx" --reference-json "$ref" --output "$out/crosscheck.json"
.venv-design-optical-systems/bin/python -I skills/diagnose-optical-discrepancies/scripts/diagnose.py \
  --input-zmx "$zmx" --reference-json "$ref" --output-dir "$out/diagnosis"
```

Windows PowerShell:

```powershell
$zmx = "$PWD\tests\data\cooke\cooke-6cd4da4.zmx"
$ref = "$PWD\tests\data\cooke\cooke-native-reference.json"
$out = "$PWD\out\cooke-offline"
.\.venv-design-optical-systems\Scripts\python.exe -I skills\design-optical-systems\scripts\optiland_regression.py `
  --input-zmx "$zmx" --output "$out\optiland.json"
.\.venv-cross-check-optical-designs\Scripts\python.exe -I skills\cross-check-optical-designs\scripts\rayoptics_crosscheck.py `
  --input-zmx "$zmx" --reference-json "$ref" --output "$out\crosscheck.json"
.\.venv-design-optical-systems\Scripts\python.exe -I skills\diagnose-optical-discrepancies\scripts\diagnose.py `
  --input-zmx "$zmx" --reference-json "$ref" --output-dir "$out\diagnosis"
```

### Install on a disconnected machine

On a connected machine with the same OS, architecture and Python 3.12 as the target, prepare separate sets of wheels for the two engines and a copy of the database. RayOptics is pinned to a Git commit, not a PyPI release. Archive that exact source and build its wheel before transfer. Turn off Git line-ending conversion for this checkout: a wheel install has no recorded VCS commit, so the cross-check qualifies it by its [package SHA-256 manifest](skills/cross-check-optical-designs/references/runtime-lock.md#pinned-runtime).

```bash
bundle="$PWD/offline-bundle"
checkout=$(mktemp -d)
pin=c33277bb121160e29cb89d304769bea4c47c4cdb
mkdir -p "$bundle/design" "$bundle/cross"
python3.12 -m pip download --only-binary=:all: -r skills/design-optical-systems/requirements.txt --dest "$bundle/design"
sed '/^rayoptics @ git+/d' skills/cross-check-optical-designs/requirements.txt > "$bundle/cross-requirements.txt"
python3.12 -m pip download --only-binary=:all: -r "$bundle/cross-requirements.txt" --dest "$bundle/cross"
git clone --config core.autocrlf=false https://github.com/mjhoptics/ray-optics.git "$checkout/ray-optics"
git -C "$checkout/ray-optics" checkout --detach "$pin"
git -C "$checkout/ray-optics" archive --format=zip --output="$bundle/ray-optics-$pin.zip" "$pin"
python3.12 -m pip wheel --no-deps --wheel-dir "$bundle/cross" "$checkout/ray-optics"

# Prepare the pinned database using the same opticalglass wheel.
python3.12 -m venv "$checkout/rii-prep"
prep="$checkout/rii-prep/bin/python"  # Windows Git Bash: use Scripts/python.exe instead
"$prep" -m pip install --no-index --find-links "$bundle/cross" opticalglass==2.0.2
OPTICS_SKILLS_RII_DB="$bundle/rii-db" "$prep" -I skills/cross-check-optical-designs/scripts/setup_rii_database.py
```

Transfer `offline-bundle/` (including the source archive and the full `rii-db/` directory) and the optics-agent-skills checkout. In a fresh checkout on the disconnected machine, install only from the local wheels and point the tools to the copied database:

```bash
bundle="$PWD/offline-bundle"
python3.12 -m venv .venv-design-optical-systems
python3.12 -m venv .venv-cross-check-optical-designs
.venv-design-optical-systems/bin/python -m pip install --no-index --find-links "$bundle/design" -r skills/design-optical-systems/requirements.txt
.venv-cross-check-optical-designs/bin/python -m pip install --no-index --find-links "$bundle/cross" -r "$bundle/cross-requirements.txt" "$bundle"/cross/rayoptics-*.whl
export OPTICS_SKILLS_RII_DB="$bundle/rii-db"
```

On Windows you can use the bundle preparation commands in Git Bash with `py -3.12` in place of `python3.12`. For installation in PowerShell, use `py -3.12` to create the environments, `Scripts\python.exe` instead of `bin/python` inside each environment, and the exact RayOptics wheel path instead of the glob. Set `$env:OPTICS_SKILLS_RII_DB = "$PWD\offline-bundle\rii-db"` in the PowerShell session that runs the tools.

With a wheel install, `engines.rayoptics.version` in `diagnosis.json` is `unknown` because pip did not install from Git. Check `engines.rayoptics.integrity.rayoptics_source_manifest.manifest_matches_frozen` for `true` to verify the pinned package files. A wheel built from a checkout converted to CRLF fails the source integrity check even at the right commit. Test the bundle in a fresh environment with the Cooke commands before relying on it; the `offline` CI jobs test running the tools, not preparing or installing this bundle.

### Use with a local model

A client that reads `SKILL.md` and supports a local OpenAI-compatible endpoint can run the skills with a local model. Alternatively, an MCP client can launch `optics-agent-skills serve` over stdio as shown above; stdio connects the client to the local server but does not choose the client's model or where it sends context. This repository does not test local-model client configurations.

Diagnosis reports contain the full lens prescription, including radii, thicknesses and glasses. A cloud-model client can send any report or input it reads to its provider. Keep both `.zmx` files and reports out of cloud-model sessions when your data rules require it. Colab is a cloud runtime: do not upload restricted prescriptions or reports there.

## Tests

Install `pytest` into each environment used below. Each test file runs in the environment of the skill it covers. Before running the RayOptics cross-check and diagnosis tests, prepare the pinned database with `setup-core` or follow the [manual setup](skills/cross-check-optical-designs/references/runtime-lock.md#material-database). The diagnosis tests need both engine environments. The core and MCP suites run without them, with the MCP engine-dependent integration test skipped when they are absent.

```bash
.venv-design-optical-systems/bin/pip install pytest
.venv-design-optical-systems/bin/python -m pytest tests/test_design_optical_systems.py tests/test_diagnosis_core.py tests/test_diagnose_optical_discrepancies.py tests/test_lens_starting_points.py::test_catalog tests/test_lens_starting_points.py::test_optiland
.venv-cross-check-optical-designs/bin/pip install pytest
.venv-cross-check-optical-designs/bin/python -m pytest tests/test_cross_check_optical_designs.py tests/test_lens_starting_points.py::test_rayoptics
.venv-analyze-optical-designs/bin/pip install pytest
.venv-analyze-optical-designs/bin/python -m pytest tests/test_analyze_optical_designs.py
.venv-calibrate-spectral-wavelength/bin/pip install pytest
.venv-calibrate-spectral-wavelength/bin/python -m pytest tests/test_calibrate_spectral_wavelength.py
.venv-build-optomechanical-parts/bin/pip install pytest
.venv-build-optomechanical-parts/bin/python -m pytest tests/test_build_optomechanical_parts.py
.venv-process-radiometric-calibration/bin/pip install pytest
.venv-process-radiometric-calibration/bin/python -m pytest tests/test_process_radiometric_calibration.py
.venv-mcp/bin/pip install -e ".[mcp,test]" && .venv-mcp/bin/python -m pytest tests/test_mcp_server.py
```

## Releasing

Every remote action (pushing a branch or tag, opening a pull request, creating a GitHub release) needs the maintainer's explicit go-ahead each time. Steps 1, 2 and 4 are local and reversible; step 3 needs a CI run on GitHub, and step 5 publishes.

1. Version: set the same number in `pyproject.toml`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `src/optics_agent_skills/__init__.py` (the version reported by the MCP server).
2. Docs: update the `ROADMAP.md` row for the release (mark it released, list what shipped) and any README section the change touches. Update the version and pinned links in `site/`, but deploy links to the new tag only after pushing it in step 5.
3. Tests: run the commands above locally. The `regression` workflow (`.github/workflows/ci.yml`) runs only on a push to `main`, a pull request, its weekly schedule or a manual dispatch, so a local commit has no CI result. With the go-ahead, push the release commit to a branch and open a pull request against `main`, then confirm the workflow is green on Linux and Windows for that commit.
4. Local sync: update the installed copies of the skills on the maintainer's machine from this repository and rerun one skill self-check there, so the installed version matches the release commit that step 5 tags.
5. Publish: tag `vX.Y.Z` on the release commit, push the tag, create the GitHub release.
6. Rollback: if a release is bad, restore the previous tag's skills locally and ship a fix as the next patch version. Do not move or delete a published tag.

## Related

- [ai-zemax-optical-design](https://github.com/Jerry-del975/ai-zemax-optical-design): design loops in Ansys Zemax OpticStudio through ZOS-API. Its reports can serve as cross-check references.

See [ROADMAP.md](ROADMAP.md) for planned work: radiometric calibration is the near-term focus; the requirements-to-lens design loop and lens-design benchmark for agents remain unscheduled.

## License

MIT. The engines keep their own licenses (Optiland MIT, RayOptics BSD-3-Clause, Chromatix MIT, Prysm MIT, RASCAL BSD-3-Clause, CadQuery Apache-2.0) and are installed as dependencies, not vendored.
