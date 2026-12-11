# Development roadmap

Status: planning baseline; existing implementation has not been hardware-verified in this review.

| Milestone | Deliverable | Exit gate |
|---|---|---|
| M1 | Local driver interfaces, Prologix transport, profiles and mock instruments | Transaction isolation, timeout and cancellation tests |
| M2 | HP 8970B direct NF/gain GUI and CLI | Validated calibration and repeatable readings |
| M3 | HP 8971 receiver configuration and selectable LO | Validated conversion plan and receiver calibration |
| M4 | Tuner calibration fixes and GUI | Separate exact-frequency stores, safe homing, sequential LibreVNA ownership, restartable sweep |
| M5 | DUT reference-plane integration | Analytical delay tests and S2P cascade validation |
| M6 | Noise source pull | Reproducible state sweeps with raw data and receiver/source calibration records |
| M7 | Noise correction and parameter extraction | Synthetic recovery, conditioning/residual tests, reference DUT validation |
| M8 | Noise circles and Touchstone export | Round-trip import and verified reference impedance |
| M9 | Power load pull | Calibrated power and DC data, safety interlocks, valid contours |
| M10 | Optional source/load pull and IMD | Separate validation for each topology |

First implementation work: transport and capability contracts, simulated receiver, then HP 8970B commands verified against the programming manual and actual instrument logs. Calibration and reference-plane work may proceed in parallel. Do not treat GUI completion as metrological validation.
