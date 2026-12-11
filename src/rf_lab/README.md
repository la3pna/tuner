# M1: local instrument foundation

Run from src with Python 3.10+:
    
    python -m unittest discover -s tests -v
    python -m rf_lab.demo

No hardware is opened by the tests/demo. Existing requirements already include pyserial. The existing Focus tuner service is unchanged.

Use one Session per physical serial/TCP connection and one PrologixAdapter per GPIB adapter. All GpibInstrument instances on the same bus must share that object. This is an in-process lock, not a cross-process lock: do not open the adapter from a second application. Close and explicitly recover the instrument/adapter after ambiguous I/O failure; reconnection alone cannot guarantee stale instrument output has been cleared.

Prologix uses explicit address, EOS, EOI and read timeout settings; CRLF is the default instrument command termination. The adapter control lines use LF. EOI read mode adds an EOT byte (0x04); only ASCII replies without that byte are supported in M1. LF/CR modes assume the selected terminator is the complete response boundary, not part of a multi-line response. Verify the adapter firmware and instrument framing on the bench. No automatic GPIB scan, clear or RF enable is performed.

Reference: https://prologix.biz/resources/frequently-asked-questions/gpib-usb-controller-faq/ and Prologix GPIB-USB Controller User Manual, commands auto, addr, eos, eoi, eot_enable, eot_char, read, read_tmo_ms and savecfg.

The mock NF receiver is not a noise model. HP 8970B/8971 drivers, GUI, automatic transport factory, profile-based resource manager, structured communication logs, cancellation and physical safety controls are subsequent work. Do not use this infrastructure for unattended powered DUT measurements yet.
