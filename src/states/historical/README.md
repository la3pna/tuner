# Historical state lists (March 2026)

Original CSV files supplied by the project owner in states.zip. Files are
preserved byte-for-byte; SHA256SUMS.txt records their checksums. These
describe mechanical X/Y positions, not measured S-parameters or RF
calibrations. No evidence of RF coverage can be inferred from positions alone.

| Adaptive table (MHz) | Positions |
| --- | ---: |
| 433 | 157 |
| 868 | 257 |
| 915 | 271 |
| 1000 | 335 |
| 1298 | 335 |
| 1420 | 335 |
| 2320 | 335 |
| 2400 | 335 |
| 3400 | 335 |
| 5760 | 335 |

The 1298, 1420, 2320, 2400, 3400 and 5760 MHz CSVs are byte-identical.
The 1000 MHz table is different from the current default generator
(335 vs 295 points before travel adaptation). The other 1 GHz experiments
contain 514 (adaptive Smith) and 600 (mesh) positions. A 25-point test
table and original tuner-specific 1121-point reference meshes are included.
The latter match the active reference CSVs in the parent folder in data
and ordering. The alternative 1 GHz tables and test table are archived
for reference, not selected automatically.

The frequency-labeled adaptive tables span X 0–14600 and Y 0–3030.
They exceed the active reference meshes (X 200–14550; Y 50–2920 or 2980).
Do not execute them raw without first validating actual mechanical travel
and probe limits. The optional Historical (scaled) calibration mode maps each
axis linearly into the chosen tuner's reference envelope and preserves
point count and traversal order. It is not an exact physical replay.
The original files are never modified. The live measurement manifest
records original source filename, SHA256, original and scaled bounds.
No near-frequency substitution is performed; missing archive frequencies
must use another mode.

Do not treat historical states as existing calibration data: a VNA
measurement is still required for each state at each desired frequency.
