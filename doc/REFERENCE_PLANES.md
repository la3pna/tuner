# Reference planes

Define the tuner calibration plane and the desired DUT input/output planes separately. Fixture models are independent per side. Store port orientation, Z0, frequency grid, temperature and calibration identity.

For a matched line of one-way delay tau and one-way loss L_dB, Gamma_DUT = Gamma_tuner * exp(-j*4*pi*f*tau) * 10^(-L_dB/10). Physical length l and velocity factor VF give tau = l/(c*VF). This assumes a matched line; a mismatched fixture needs a full two-port model.

For a fixture with port 1 facing DUT and port 2 facing tuner:
Gamma_DUT = S11 + S12*S21*Gamma_tuner/(1-S22*Gamma_tuner).
Inverse: Gamma_tuner = (Gamma_DUT-S11)/(S12*S21+S22*(Gamma_DUT-S11)).
Reject singular or unreachable solutions; do not clamp silently. For nonideal termination of the tuner, compute its looking-in reflection using its complete S matrix and termination reflection before applying fixture transformation.

Support none, physical length/VF, electrical delay and loss, S2P and cascaded S2P. Validate frequency coverage, orientation and reference impedance; no silent extrapolation. Existing src/de-embed/load_pull_embedding.py is the starting point. Reconcile its gamma JSON format with full S2P CSV calibration without discarding data.

Noise correction is not merely phase rotation: passive fixture loss adds thermal noise; use its physical temperature and S matrix. Output fixture and receiver corrections are separate from source impedance transformation. Power correction must distinguish incident and net delivered power and account for termination mismatch.

Tests: matched thru, known delay, known attenuator, asymmetric fixture with swapped ports, inverse round-trip, singularity, out-of-range frequency and independently measured fixture.
