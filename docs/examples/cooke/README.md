# Cooke triplet: recorded diagnosis report

[`diagnosis.json`](diagnosis.json) is the report of one diagnosis run on the public Cooke triplet sample [`tests/data/cooke/cooke-6cd4da4.zmx`](../../../tests/data/cooke/cooke-6cd4da4.zmx) with its saved OpticStudio reference [`cooke-native-reference.json`](../../../tests/data/cooke/cooke-native-reference.json). Optiland 0.6.3 and RayOptics `383f38f4` ran live; the OpticStudio 22.2.2 EFL is the saved reference value, not a new OpticStudio run.

## Run

- Commit: `7e0e6e190093a439cb575a3b4dd694c34503504d`, fresh clone, fresh environments installed from the two `requirements.txt` files.
- Platform: Windows 11 (ARM64), x64 Python 3.12.14 under emulation, PowerShell 7.7; 2026-12-04 UTC.
- Engines: Optiland 0.6.3 (code manifest matches the pin); RayOptics `383f38f4e9a8d22aa364adb1dd8e6345e2b791d0` (installed commit matches the pin; the source manifest differs from the frozen one only through CRLF checkout, as the [runtime lock](../../../skills/cross-check-optical-designs/references/runtime-lock.md) describes).
- Command, from the repository root:

  ```powershell
  .venv-design-optical-systems\Scripts\python.exe skills\diagnose-optical-discrepancies\scripts\diagnose.py `
    --input-zmx "$PWD\tests\data\cooke\cooke-6cd4da4.zmx" `
    --reference-json "$PWD\tests\data\cooke\cooke-native-reference.json" `
    --output-dir "$PWD\out\cooke-diagnosis"
  ```

- Exit code 0. Printed summary: `{"status": "EXPLAINED", "causes": ["material_catalog", "ray_aiming", "pupil_coordinates"], "unresolved": [], "without_confirmed_effect": ["object_distance"], ...}`.

Linux was not verified in this run. To rerun on Linux or Windows, follow [Reproduce the Cooke triplet EFL diagnosis](../../reproduce-cooke.md); its "Check the result" table lists the fields to compare with this file.

## What was changed for publication

One field: `source.path` was the absolute path of the `.zmx` on the test machine and is now the repository-relative `tests/data/cooke/cooke-6cd4da4.zmx`. After the copy was written, all 790 scalar values and all 1,674 lines were compared with the original report; `source.path` (line 5) is the only difference. The probe reports and the run log are not published.

## Key values

| Value | Where in the report | mm |
| --- | --- | --- |
| Optiland 0.6.3 EFL, F2 from Schott (as imported) | `baseline.first_order[0].evidence.optiland` | 49.999783 |
| Optiland 0.6.3 EFL, F2 after surface 3 from Hikari | `experiments[0].efl_mm_after` (`material_catalog_swap`) | 50.000394 |
| RayOptics EFL | `baseline.first_order[0].evidence.rayoptics` | 50.000394 |
| OpticStudio 22.2.2 EFL (saved reference) | `reference.reference_efl_mm` | 50.000394 |

The `reference` block compares each engine's baseline EFL with the OpticStudio value, so it shows Optiland disagreeing; the Hikari result is in the `material_catalog_swap` experiment. This format-import consistency regression case traces the 0.611 µm EFL difference to the choice of F2 catalog. The index difference of about 4.6×10⁻⁶ at 550 nm is about 1/100 of SCHOTT's standard nd tolerance. The report compares first-order values and real-ray image intercepts at 550 nm; spot size, aberrations and MTF are not compared between engines.
