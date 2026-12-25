# Local Focus tuner calibration

This is the new direct calibration workflow. The legacy TCP tuner service is
not required. LibreVNA-GUI must still run with its native SCPI and live VNA
trace interface enabled (normally ports 19542 and 19001).

## Start (Windows)

1. Update the repository and install Python with Tkinter.
2. In the `src` directory: `python -m pip install -r requirements.txt`.
3. Check tuner COM/IP and LibreVNA settings in `src/config.json`.
4. Double-click `src/Calibrate_tuner.bat`, or run `python calibrate_tuner.py`.
5. Select the physically connected tuner. Only the explicitly chosen tuner
   is opened; the legacy service's enabled flag does not prevent manual selection.
6. Select the VNA port that will face the DUT in the eventual system. The other
   port is the noise source or receiver side. Connect RF cables accordingly.
7. Calibrate LibreVNA with SOLT over the required frequencies and the full small
   sweep around each point. Verify that calibration remains active when the VNA
   changes sweep range; do not change cables or adapters afterwards.
8. Optionally test connections (independent tuner IDN, LibreVNA SCPI IDN and trace TCP port; no motion).
9. Confirm travel limits and preparation, then start.

Do not run the old tuner service, another calibration instance, or other
instrument control software against these instruments during a run. Stop
or finish the first tuner before connecting the second tuner to the VNA.
The stop button waits for the current instrument command; it is not an
emergency motor stop. Confirm the physical motion has stopped after any
communication failure before reconnecting.

## Frequencies and density

Preset in MHz: 432, 433, 434, 868, 1296, 1298, 1420, 2304, 2320,
2400, 3400, 5760. Edit the list freely; decimals use a dot, separated by
comma, semicolon or space. Frequencies must be positive integer Hz.
Only frequencies actually supported by the VNA and tuner should be selected.

Quick / Standard / Dense use the existing adaptive state generation,
with different phase/depth spacing and point caps. Existing CSV uses the
original complete per-tuner state list. The adaptive planner respects the
min/max values from the checked-in per-tuner reference meshes (X 200..14550;
Y 50..2920 or 2980). Verify these against your individual tuner and current
probe before motion; the reference files are not hardware limit sensors.
For a new tuner provide its own verified states file in the configured
state_sets_dir. Adaptive ordering follows the old generator, not a new
backlash correction. Adaptive point counts are capped, so verify coverage,
especially at higher frequencies; use denser settings if necessary.

## Storage and recovery

Each run gets its own directory under the configured cal directory, relative
to config.json, e.g. `cal/tuner2/port2/<UTC-run-id>/`. The manifest records
identity, RF orientation, configuration, plans, limits, status and point
counts. Every measured row is flushed as it arrives. An interrupted
frequency leaves a `.partial.csv` file, never published as a complete table.
Completed frequency files are retained even if a later frequency fails.
Automatic resume is not implemented; start a new run after checking the setup.

All four complex S parameters are retained in the legacy CSV column layout
with an added actual_f_hz column. Whole-MHz filenames remain compatible;
fractional MHz uses an exact Hz filename. The returned VNA center frequency
must agree to within 1 Hz and is separately recorded. CalibrationStore
validates requested frequencies instead of rounding to adjacent MHz.

The live polar reflection plot shows S11 or S22 depending on the selected
DUT-facing port, **with the other port matched**. It is not yet a
fixture-corrected impedance or a full Smith grid. Samples outside the unit
circle may indicate calibration problems.

Legacy lookup_engine uses S22, so only port2 data should be used with that
unmodified lookup; port1 and actual non-matched terminations need an
orientation-aware adapter. The manifest and full S2P data support this
future integration.

## Command line

Plan without hardware:
```sh
python calibrate_tuner.py --tuner tuner2 --frequencies "433,1296" --plan
```

Run after the same physical preparation as in the GUI:
```sh
python calibrate_tuner.py --tuner tuner2 --dut-port 2 --frequencies "433,1296" --density Quick --confirm
```

First laboratory validation: use Quick and just 433 MHz, test identification,
verify motion and a few measured points against the LibreVNA display, then
inspect the resulting CSV before a longer batch. No physical hardware was
available for automated development tests.

## Historical states

Use **Archived frequencies** to select the ten original frequency-labeled
adaptive lists from March 2026 and enable **Historical (scaled)**.
The files are preserved under `src/states/historical/`, with checksums.
The original adaptive grids exceed the current per-tuner reference bounds,
so this optional mode scales each axis into its selected tuner envelope, keeps
the original traversal order and rejects any duplicate scaled coordinates.
It does not extend the travel envelope or replay original physical positions.
No interpolation or substitution of a neighboring frequency is allowed.
For 432, 434, 1296, 2304 MHz or any other frequency without an exact archived
adaptive file, use the regular generated modes. The two alternative 1 GHz
meshes and test mesh are archived but are not automatically selected.
The regular Standard mode remains unchanged.


## Diagnosing connection timeouts

The supplied configuration uses tuner1 TCP 192.168.1.181:12001 and
tuner2 TCP 192.168.1.182:12001. LibreVNA SCPI is 127.0.0.1:19542 and
the VNA live data TCP port is 19001 by default.

Use **Test connections** to check each endpoint independently or run:

```sh
python calibrate_tuner.py --tuner tuner1 --test-connections
```

The results distinguish connection errors from an instrument that accepts
a connection but does not answer *IDN?. The trace check verifies TCP
reachability only, not live data content. The diagnostic does not move the
tuner or change the VNA sweep. Close the old tuner service and any serial
or TCP console using these instruments before testing.

On Windows PowerShell, for tuner1:

```powershell
Test-NetConnection 192.168.1.181 -Port 12001
Test-NetConnection 127.0.0.1 -Port 19542
Test-NetConnection 127.0.0.1 -Port 19001
```

If the tuner TCP test fails with a correct IP, check the controller's port,
network interface/subnet, firewall, and other clients occupying the
controller. If TCP succeeds but IDN fails, examine the controller's
response and configured EOL; the existing LF default is kept unchanged.

The tuner TCP controller may greet new connections with
`OK tuner ready (SCPI-ish). Type HELP or ?`. This confirms TCP connectivity,
not an identification reply. The driver ignores that greeting and requires
the documented four-field identification reply to `*IDN?` before motion.
