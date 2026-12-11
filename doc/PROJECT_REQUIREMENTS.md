# Project requirements

## Scope and priorities
Build a local RF characterization platform around the existing Focus tuner service. Ordinary noise figure (NF) and gain measurements and extraction of noise parameters are the primary deliverables. Power load pull is a secondary deliverable. One or several GUI executables may share the same measurement core; do not require a separate instrument server.

## Functional requirements
- NF/gain: spot, frequency list and sweep; operation without tuners; repeat measurements and serial-number logging.
- Noise source pull: select calibrated source impedances, measure NF/gain, correct for passive networks and receiver effects, extract Fmin, Rn and complex Gamma_opt, plot noise circles and export results.
- Power load pull: support calibrated load states, optional source tuner, input/output power, DC measurements, gain and PAE where the measurement topology supports them.
- Two Focus tuners; one shared LibreVNA; calibrate one tuner at a time. Keep calibration data separate per physical tuner and RF orientation.
- Editable calibration frequency presets and arbitrary supported frequencies. Store exact frequency in Hz; never silently substitute a nearby calibration.
- Independently compensate input and output fixture lengths, delay and loss, or measured Touchstone networks. Display both calibration-plane and DUT-plane impedance.
- Select, replace and test instruments in GUI without changing measurement code. Support HP 8970B standalone and HP 8970B with HP 8971, including selectable LO where required. Direct Prologix GPIB, serial and TCP communication.
- Save instrument, system, DUT and measurement recipe profiles independently. Save raw readings, correction inputs, corrected results, timestamps, errors and calibration IDs.
- GUI must support manual tuner/instrument control, calibration, plots, progress, cancellation and data export. Core must also run headless.

## Acceptance criteria
First NF release: reproducible spot and sweep NF/gain using both validated receiver configurations, with raw records and profile snapshots.
First noise-parameter release: recover known synthetic parameters, validate fixture transformations, measure multiple independent source impedances and report residuals and uncertainty/limitations; validate against laboratory reference measurements before claiming accuracy.
Power release: verify power correction with known passive networks and a controlled DUT, enforce RF/DC limits and generate contours only inside supported measurement coverage.

Documentation and code comments in English. No hardware commands or changes to live instruments are implied by this specification.
