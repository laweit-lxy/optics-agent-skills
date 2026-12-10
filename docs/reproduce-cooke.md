# Reproduce the Cooke triplet EFL diagnosis

Optiland 0.6.3 and RayOptics load the same Cooke triplet `.zmx` and report different paraxial EFLs at 550 nm: 49.999783 mm and 50.000394 mm. This guide reruns the diagnosis that explains the 0.611 µm difference. The example serves as a format-import consistency regression case. You need Python 3.12 and Git. You do not need an MCP server, an agent client or an OpticStudio license.

What runs and what is stored:

- Optiland 0.6.3 and RayOptics (commit `c33277bb`) run live on your machine, each in its own Python 3.12 environment. The two engines pin different NumPy versions, so they cannot share one.
- OpticStudio 22.2.2 does not run. Its EFL for the same file (50.000394 mm) is a saved reference value in [`tests/data/cooke/cooke-native-reference.json`](../tests/data/cooke/cooke-native-reference.json), measured on the file with SHA-256 `3fbd14de…c2b3` and primary wavelength 550 nm.

To read a finished report without installing anything, see [`examples/cooke/`](examples/cooke/README.md).

## Linux

```bash
git clone https://github.com/laweit-lxy/optics-agent-skills
cd optics-agent-skills
python3.12 -m venv .venv-design-optical-systems
.venv-design-optical-systems/bin/python -m pip install -r skills/design-optical-systems/requirements.txt
python3.12 -m venv .venv-cross-check-optical-designs
.venv-cross-check-optical-designs/bin/python -m pip install -r skills/cross-check-optical-designs/requirements.txt
.venv-cross-check-optical-designs/bin/python -I skills/cross-check-optical-designs/scripts/setup_rii_database.py
```

Run the diagnosis:

```bash
.venv-design-optical-systems/bin/python skills/diagnose-optical-discrepancies/scripts/diagnose.py \
  --input-zmx "$PWD/tests/data/cooke/cooke-6cd4da4.zmx" \
  --reference-json "$PWD/tests/data/cooke/cooke-native-reference.json" \
  --output-dir "$PWD/out/cooke-diagnosis"
```

## Windows PowerShell

`py -3.12` is the Python launcher from the python.org installer. If it reports that 3.12 is not installed, replace `py -3.12` in the two `venv` commands with `& 'C:\path\to\python.exe'`, the full path of a Python 3.12 interpreter. The commands call `python.exe` inside each environment directly, so no activation script or execution-policy change is needed.

```powershell
git clone https://github.com/laweit-lxy/optics-agent-skills
cd optics-agent-skills
py -3.12 -m venv .venv-design-optical-systems
.venv-design-optical-systems\Scripts\python.exe -m pip install -r skills\design-optical-systems\requirements.txt
py -3.12 -m venv .venv-cross-check-optical-designs
.venv-cross-check-optical-designs\Scripts\python.exe -m pip install -r skills\cross-check-optical-designs\requirements.txt
.venv-cross-check-optical-designs\Scripts\python.exe -I skills\cross-check-optical-designs\scripts\setup_rii_database.py
```

Run the diagnosis:

```powershell
.venv-design-optical-systems\Scripts\python.exe skills\diagnose-optical-discrepancies\scripts\diagnose.py `
  --input-zmx "$PWD\tests\data\cooke\cooke-6cd4da4.zmx" `
  --reference-json "$PWD\tests\data\cooke\cooke-native-reference.json" `
  --output-dir "$PWD\out\cooke-diagnosis"
```

## Notes

- After installing both engine environments and preparing the pinned RefractiveIndex.INFO database, you can disconnect from the network and run the diagnosis. If you installed RayOptics from a wheel, verify `manifest_matches_frozen: true` instead of the Git commit in the result table below. See [Offline and NDA use](../README.md#offline-and-nda-use).
- `diagnose.py` uses only the standard library. It finds the two engine environments by their names `.venv-design-optical-systems` and `.venv-cross-check-optical-designs` in the repository root, and runs each engine there. For environments elsewhere, set `OPTICS_SKILLS_PYTHON_DESIGN` and `OPTICS_SKILLS_PYTHON_CROSSCHECK` to their interpreters.
- The `.zmx` path must be absolute. The output directory must be new or empty. To rerun, choose a new directory, or add `--force` to overwrite the diagnosis reports in it; other files in the directory are left in place.
- The `.zmx` and reference files are only read. Each engine hashes the `.zmx` before and after its run, and the diagnosis checks the hash again at the end.
- The run takes about a minute or two. The RayOptics environment installs RayOptics from its pinned Git commit, so `git` must be on `PATH`.

## Check the result

The command prints one line and exits with code 0:

```
{"status": "EXPLAINED", "causes": ["material_catalog", "ray_aiming", "pupil_coordinates"], "unresolved": [], "without_confirmed_effect": ["object_distance"], "output": ".../out/cooke-diagnosis/diagnosis.json"}
```

Exit code 1 means `UNRESOLVED`. Exit code 2 covers invalid command-line arguments and handled run errors; handled run errors are printed after `ERROR:`. In `out/cooke-diagnosis/diagnosis.json`, check:

| Field | Expected |
| --- | --- |
| `status` | `EXPLAINED` |
| `unresolved` | `[]` |
| `source.sha256_before`, `source.sha256_after` | both `3fbd14de303836090d1deac818ecb4ee405dd8ed5b5959dbdeb0327fd830c2b3`, equal to `source_sha256` in the reference JSON |
| `engines.optiland.version`, `engines.optiland.integrity.optiland_code_manifest.matches_pin` | `0.6.3`, `true` |
| `engines.rayoptics.version`, `engines.rayoptics.integrity.rayoptics_source_manifest.matches_pin` | `c33277bb121160e29cb89d304769bea4c47c4cdb`, `true` |
| `baseline.first_order[0].evidence` (`efl_mm`) | Optiland 49.999783, RayOptics 50.000394 |
| `experiments[0]` (`material_catalog_swap`) `settings.material_overrides` | `{"3": {"name": "F2", "catalog": "hikari"}}` |
| `experiments[0].efl_mm_after` | 50.000394 |

The Optiland EFL with Hikari F2 is `efl_mm_after` of the `material_catalog_swap` experiment. The `reference` block compares each engine's baseline EFL with the saved OpticStudio value; it does not show the result of the swap. If `rayoptics_source_manifest.manifest_matches_frozen` is `false`, check that `commit_matches_pin` is `true`; that qualifies the source. In the recorded Windows run, the RayOptics package manifest matched the CRLF line-ending variant documented in the [runtime lock](../skills/cross-check-optical-designs/references/runtime-lock.md).

## What the result means

The file declares `GCAT HIKARI SCHOTT`, and both catalogs contain a glass named F2. RayOptics takes the F2 after surface 3 from Hikari; Optiland 0.6.3 takes it from Schott. The two F2 indices differ by about 4.6e-6 at 550 nm, which moves the EFL by 0.611 µm. When the diagnosis gives Optiland the Hikari F2 and changes nothing else, Optiland reports 50.000394 mm, which matches RayOptics and the saved OpticStudio 22.2.2 EFL. In this format-import consistency regression case, the 4.6×10⁻⁶ index difference is about 1/100 of SCHOTT's standard nd tolerance (±5×10⁻⁴, step 3). [SCHOTT TIE-29, §5, Table 3](https://media.schott.com/api/public/content/8afd09ccdf4243e890df9f875b1b5579)

Optiland's unreleased `master` branch has since changed its `.zmx` import ([optiland#930](https://github.com/optiland/optiland/issues/930)). It looks for each glass in the file's GCAT catalogs; when several catalogs contain the same name, it picks the one whose nd and Vd best match the `GLAS` line, and uses GCAT order only on a tie or when the line's nd/Vd is missing or unusable. With the built-in catalogs, the F2 `GLAS` values in this file make Schott F2 the closer match, so `master` would still pick Schott F2. This follows from the reader code and catalog coefficients; this guide was not run against `master`, and the recorded run used Optiland 0.6.3.

The diagnosis also explains the real-ray differences (iterative ray aiming at the real stop, then matched real-stop intercepts for the pupil-edge rays). It compares first-order values and real-ray image intercepts at the primary wavelength only. It does not compare spot size, aberration coefficients or MTF between engines.

## Verified platforms

| Platform | Result | Run |
| --- | --- | --- |
| Windows 11 (ARM64, x64 Python 3.12.14 under emulation), PowerShell 7.7 | `EXPLAINED`, exit code 0; every value in the table above matched | 2026-12-04 UTC, commit `7e0e6e1`, fresh clone and environments created with the full interpreter path; before the explicit database setup step was added |
| Linux | Not verified in this run | |

The diagnosis tests in CI (`.github/workflows/ci.yml`) run on Ubuntu and Windows; they are separate from the run recorded here.
