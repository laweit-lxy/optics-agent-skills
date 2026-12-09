# Flux-addition readings of a silicon trap detector at 633 nm

These are measured readings from W. Wang et al., "Continuous linearity evaluation of photodetectors using a cascaded integrating-sphere system", Optics Express 33(22), 47408–47426 (2025), [doi:10.1364/OE.575558](https://doi.org/10.1364/OE.575558). The authors' data are on Zenodo as [10.5281/zenodo.17218687](https://doi.org/10.5281/zenodo.17218687) (creators: Hefei Institutes of Physical Science; Wentao Wang), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `readings.csv` is an excerpt of that dataset: the rows are rearranged into this skill's input format, and the values are unchanged.

The source archive is `upload_data.zip` (1556488 bytes; MD5 `d504e5bb2fa12a5b95687478e15ec4ec`; SHA-256 `11f33d6e5c4099e78fd88868cafa7fee8debaf1726fb88533e04ce0273f3fa5d`). The files are in `upload_data/section_3_6/silicon_trap/633nm_silicon_trap/`. They are Keithley 6517B exports (serial 4123749) recorded on the evening of 2025-06-25. The test does not use the network.

| Step | State | Source file | SHA-256 of source file |
| ---: | --- | --- | --- |
| 0 | AB | `DMM-1 运行 1 2025-06-25T20.07.18.csv` | `8b4f1fd0f1ebf67f6f68e277b8861895c1b2edf456c55d41633f9f1caa78d8e0` |
| 0 | A | `DMM-1 运行 2 2025-06-25T20.10.03.csv` | `54b7b72c9baa0cbd81a9a7cf7672dbf7ba942c7853a9790ec6a7882b011ab35f` |
| 0 | B | `DMM-1 运行 3 2025-06-25T20.11.40.csv` | `41dca3f4e1e631093bd24405ef4b7a863a357c33922052cd035d69e9dcdecd3d` |
| 0 | D (dark) | `DMM-1 运行 4 2025-06-25T20.13.23.csv` | `296b6d8564b5c021962f7b16616cd7e8feaf43922c4cb59e9f4d9d268ecb3b1a` |
| 1 | AB | `DMM-1 运行 5 2025-06-25T20.16.36.csv` | `170315256033c4dc38e486b3ec58734bb333d4db06ca17f17e2656fe8b989cc5` |
| 1 | A | `DMM-1 运行 6 2025-06-25T20.18.39.csv` | `94ce1e01643e5528687b3a9fbb3f5c3dc22b0c31386dd632f146cb41f50f4590` |
| 1 | B | `DMM-1 运行 7 2025-06-25T20.20.43.csv` | `7799dee560ef4fac729191731f7ce09e0eb09ff6fc080ce35214eb25d72934a4` |
| 1 | D (dark) | `DMM-1 运行 8 2025-06-25T20.22.20.csv` | `6b306d590196db2d2dc76f5b55e2eb71755e13e2e7f8e31bb56a5443d5886e33` |

Each source file has 50 readings, indexed 1 to 50. `value` is the third column ("DMM-1 电流 (A)") of those rows, copied verbatim, so the unit is ampere. The export header records automatic range (`量程: 自动`), NPLC 1, a 10-reading moving-average filter, and median filtering. The range used for each reading is not recorded, and the `量程` column of the authors' summary workbook is empty for these rows. The fixture therefore has no `range` column.

The states were not assigned from file order. The authors' summary workbook `upload_data/section_3_6/system/633nm.xlsx` (sheet `Sheet1`) lists the mean and the sample standard deviation of each state, under the headings `ab`, `a（打开快门2）`, `b（打开快门1）` and `暗背景` (dark). For row 3 (step 0) and row 4 (step 1), each state's mean and standard deviation, recomputed from the 50 readings, matches exactly one of the 78 CSV exports in the folder, within a relative tolerance of 1e-10 for the mean and 1e-7 for the standard deviation.

Both steps are regression cases, each checked on its own. With the means in ampere, the linearity error is (I_AB + I_dark − I_A − I_B)/(I_A + I_B − 2 I_dark). This equals L − 1, where L is the `l` the module reports.

| Step | I_AB (A) | Linearity error (fraction) | Percent | `system.xlsx`, sheet `633nm` |
| ---: | ---: | ---: | ---: | --- |
| 0 | 1.0260894e-6 | 6.949647054e-4 | +0.06949647 % | row 2: 6.9496470541542438e-4 |
| 1 | 5.121586e-7 | −1.871893243e-4 | −0.01871893 % | row 3: −1.8718932434138853e-4 |

The test checks neither the chain nor the fit. The two steps do not form a valid chain: the doubling deviation exceeds the default tolerance, and the module withholds the chain product.

This case checks the single-step arithmetic on two sets of measured readings, one step at a time. It does not reproduce the paper's figures, does not calibrate absolute optical power, and does not validate the uncertainty propagation. With the filters above, the 50 readings in each file are not independent, so the module's Type A uncertainties are not meaningful for these data and are not tested.
