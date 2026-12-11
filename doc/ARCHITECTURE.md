# Architecture

## Runtime
A local Python application (or several applications) shares a measurement core. The existing JSON-lines TCP tuner service remains the hardware boundary for Focus tuners. Other instruments are accessed directly by Python drivers; no new instrument server.

```mermaid
flowchart TD
 GUI[GUI or CLI] --> CORE[Measurement core]
 CORE --> NF[NF and noise parameter workflows]
 CORE --> P[Power load pull workflow]
 CORE --> CAL[Calibration workflow]
 NF --> IM[Local instrument manager]
 P --> IM
 CAL --> TC[Existing tuner client/service]
 NF --> TC
 P --> TC
 IM --> TR[Prologix / serial / TCP]
 TR --> HW[Laboratory instruments]
 TC --> T[Focus tuners and shared LibreVNA]
 CORE --> RF[Reference planes and RF correction]
 CORE --> DATA[Profiles and measurement records]
```

## Existing implementation
Reuse src/tuner_service.py, client.py, tuner_backend.py, vna_backend.py, calibration_store.py, lookup_engine.py and state generators. Existing embedding code in src/de-embed is a starting point; integrate rather than duplicate it. Existing lookup assumes S22 at the DUT-facing tuner port; make orientation explicit. The current service uses per-process locks, not a global VNA lock, and the current calibration path is shared. Fix these before concurrent service use.

## Boundaries
- Transport: byte-level I/O, explicit terminators, timeouts and atomic GPIB address/write/read transactions.
- Drivers: model-specific commands, capabilities and configuration schema.
- Instrument manager: local resource ownership, driver discovery, role assignment and connection tests.
- RF core: reference-plane transformations, noise-wave and power models, parameter fitting.
- Workflows: cancellable jobs with incremental recording and safe cleanup.
- GUI: proposed PySide6 dockable panels, no RF mathematics or instrument commands in widgets. Worker threads/processes must keep UI responsive.
- Data: versioned JSON profiles, existing CSV calibration compatibility, immutable run snapshots; additional storage formats optional.

## Calibration
Single LibreVNA, sequential manual RF reconnection between tuners. Use exclusive ownership across service instances during calibration, never assume software can verify cabling. Separate calibration by tuner ID, orientation, frequency and revision. Preserve original files during migration; verify actual measured frequency and positions, checkpoint each completed state. Fail closed on homing failure. No VNA measurement while connected to an active high-power DUT.

## Profiles
Instrument instance (driver, transport, address); system (role assignment and RF topology); DUT (input/output fixtures, bias and DUT S2P); recipe (frequencies, states, limits); calibration (identity and reference planes). Changing equipment invalidates dependent receiver or path calibration as appropriate.

## Decisions still open
Single versus multiple GUI executables; final GUI toolkit; exact driver commands and supported instrument modes; laboratory uncertainty targets. No source-code reorganization is required for the first milestone.
