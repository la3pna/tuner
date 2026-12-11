# Noise parameter extraction

Goal: determine Fmin, Rn (ohm), and complex Gamma_opt at the DUT input plane versus frequency. Use linear noise factors for calculations.

F(Gamma_s) = Fmin + (4*Rn/Z0)*|Gamma_s-Gamma_opt|^2 / ((1-|Gamma_s|^2)*|1+Gamma_opt|^2).

NF_dB = 10*log10(F). Gamma_s is the impedance looking toward the source from the DUT, not its conjugate. Four independent real observations are the mathematical minimum; use an overdetermined, well-conditioned set of source states covering attainable Gamma. Support full calibrated table and selectable subsets; repeated states estimate repeatability.

## Measurement model
Measure or characterize source hot/cold ENR and reflection, tuner full S2P, input/output fixture S2P, physical temperatures, DUT S2P at appropriate bias and receiver gain/noise response. Model passive network thermal noise using C=k*T*(I-S*S^H) per Hz for consistent power-wave normalization, uniform temperature and passive networks. Cascade noise and scattering networks with mismatch accounted for; do not apply a simple matched insertion-loss correction to arbitrary source states. Source and receiver characterization may limit identifiability; mark approximations explicitly.

## Fit and validation
Fit corrected linear F using weighted least squares or a validated equivalent noise-wave fit. Enforce physical constraints (Fmin>=1, Rn>=0, |Gamma_opt|<1 for the intended conventional passive-source model); report rank, conditioning, residuals, excluded points, uncertainty and boundary solutions. Reject poorly conditioned data. Use simulated known parameters, independent holdout states and a reference DUT for validation. Compare simplified correction against the complete model.

## Output
Report NFmin in dB, Rn in ohms, Gamma_opt magnitude/phase and Zopt, frequency and reference plane. Plot measured points, residuals and constant-NF circles; distinguish extrapolation from measured coverage. Export raw data, corrected data and Touchstone noise parameters only with consistent S-parameters, reference impedance and format-specific units (Touchstone 1.x Rn normalized to Z0). Verify round-trip import.

This is a design specification, not a validated implementation. Receiver command availability and the final correction algorithm require bench verification.
