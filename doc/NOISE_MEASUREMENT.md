# Noise figure measurement

Primary workflow: direct NF and gain with HP 8970B; extended receiver profile with HP 8971 and selectable LO where required. Ordinary NF must work without a tuner.

1. Select receiver profile, noise source ENR table, DUT, frequencies and averaging.
2. Validate frequency coverage, receiver configuration, LO/conversion settings and calibration dependencies.
3. Perform receiver calibration with operator prompts for physical reconnection.
4. Connect DUT and measure spot, list or sweep. Record frequency, raw instrument readings, gain, NF, bias/current if available, timestamp, status and calibration identity.
5. Apply only corrections justified by the configured topology. Preserve raw and corrected values separately.
6. Plot NF/gain, export CSV and metadata; support production serial numbers and repeated runs.

For ideal matched Y-factor measurement Y=P_hot/P_cold and equivalent input noise temperature Te=(Th-Y*Tc)/(Y-1); F=1+Te/T0 with T0=290 K. This is not a complete mismatched receiver model. ENR and source temperatures must be consistent. Reject invalid Y or missing calibration rather than fabricating NF.

For source pull, add a calibrated source tuner and fixture model. Obtain source hot/cold reflection and ENR/temperature information where available. Receiver contribution must be corrected for DUT gain and output mismatch. A receiver-reported NF/gain alone may be insufficient for full correction; determine accessible hot/cold or equivalent readings and calibration modes from HP manuals and bench testing.

Do not claim validated sub-dB accuracy until reference measurements and uncertainty assessment are complete.
