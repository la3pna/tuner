# Instrument drivers

Direct local Python communication; no instrument server. Separate transport, physical instance, driver and measurement role. Multiple instruments of the same model are allowed.

Transport contract: open, close, write bytes, read bytes, atomic query, configurable termination and timeout. Prologix transactions must lock the adapter across address selection, command and response; avoid uncontrolled auto-read and preserve raw bytes in logs. Do not assume every legacy HP instrument supports SCPI or *IDN?.

Driver contract: connect, disconnect, identify when supported, capabilities, configuration schema, validate settings, status and model-specific safe operations. Capability interfaces include signal source (frequency/power/RF enable), NF receiver (configure, calibrate, measure), power meter (channel reading), DC supply/meter and VNA. Manual instruments may request operator input and label it as manual; unsupported capabilities must be explicit.

HP 8970B standalone and HP 8970B + HP 8971 are distinct receiver system profiles using a common NF workflow. The latter may depend on a selectable LO; confirm actual conversion plan and control commands against manuals and bench tests. Do not assume the 8971 is independently GPIB-controllable. Candidate drivers include HP 8662A, HP 3457A, HP 438A and other generators as required; addresses are editable, never inferred from model.

GUI: register instances, assign roles, edit transport settings, test communication, save profiles, show driver capabilities and export local command logs. Do not send arbitrary identification commands automatically to unknown hardware.

Safety: one owner per physical resource, bounded timeouts, safe cancellation, explicit RF/DC enable, local limits and independent hardware protection where needed. Test with mock transports before connecting real equipment.
