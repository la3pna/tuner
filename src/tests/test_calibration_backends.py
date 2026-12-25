import socket
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuner_backend import TunerBackend, TunerConfig
from vna_backend import VnaBackend, VnaConfig
from local_calibration import test_connections as probe_connections, tuner_settings, vna_settings
from config_loader import load_config
SRC = Path(__file__).resolve().parents[1]


class BackendTests(unittest.TestCase):
    def test_tcp_read_timeout_does_not_poison_next_read(self):
        first, second = socket.socketpair()
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        with patch("tuner_backend.socket.create_connection", return_value=first):
            tuner = TunerBackend(TunerConfig(mode="tcp", io_timeout_s=.001))
        self.addCleanup(tuner.close)
        self.assertEqual(tuner._read_line_once(), "")
        second.sendall(b"O")
        self.assertEqual(tuner._read_line_once(), "")
        second.sendall(b"K\r\n")
        self.assertEqual(tuner._read_line_once(), "OK")

    def test_tuner_idn_skips_greeting_without_consuming_next_reply(self):
        first, second = socket.socketpair()
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        second.settimeout(.1)
        with patch("tuner_backend.socket.create_connection", return_value=first):
            tuner = TunerBackend(TunerConfig(mode="tcp", io_timeout_s=.001, query_timeout_s=.1))
        self.addCleanup(tuner.close)
        second.sendall(b"OK tuner ready (SCPI-ish). Type HELP or ?\r\n"
                       b"Focus,304,TEST,1.0\r\n")
        self.assertEqual(tuner.idn(), "Focus,304,TEST,1.0")
        self.assertEqual(second.recv(1024), b"*IDN?\n")
        second.sendall(b"OK\r\n")
        tuner.home_all()
        self.assertEqual(second.recv(1024), b":MOT:HOME:ALL\n")

    def test_tuner_greeting_alone_is_not_a_successful_idn(self):
        first, second = socket.socketpair()
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        with patch("tuner_backend.socket.create_connection", return_value=first):
            tuner = TunerBackend(TunerConfig(mode="tcp", io_timeout_s=.001, query_timeout_s=.01))
        self.addCleanup(tuner.close)
        second.sendall(b"OK tuner ready (SCPI-ish). Type HELP or ?\n")
        with self.assertRaisesRegex(TimeoutError, "No \\*IDN"):
            tuner.idn()

    def test_connection_diagnostics_continue_after_tuner_timeout(self):
        vna = MagicMock()
        vna.idn.return_value = "LibreVNA"
        log = []
        with patch("local_calibration.TunerBackend", side_effect=TimeoutError("timed out")), \
             patch("local_calibration.VnaBackend", return_value=vna), \
             patch("local_calibration.socket.create_connection") as trace:
            results = probe_connections(SRC/"config.json", "tuner1", notify=log.append)
        self.assertEqual([ok for ok,_ in results], [False,True,True])
        self.assertIn("192.168.1.181:12001", results[0][1])
        self.assertIn("connect", results[0][1])
        self.assertIn("timed out", results[0][1])
        self.assertIn("127.0.0.1:19542", results[1][1])
        trace.assert_called_once_with(("127.0.0.1",19001), timeout=3)
        vna.close.assert_called_once()

    def test_connection_diagnostics_distinguish_query_timeout_and_trace_failure(self):
        tuner, vna = MagicMock(), MagicMock()
        tuner.idn.return_value = "Focus"
        vna.idn.side_effect = TimeoutError("timed out")
        with patch("local_calibration.TunerBackend", return_value=tuner), \
             patch("local_calibration.VnaBackend", return_value=vna), \
             patch("local_calibration.socket.create_connection", side_effect=ConnectionRefusedError("refused")):
            results = probe_connections(SRC/"config.json", "tuner2", notify=lambda _:None)
        self.assertEqual([ok for ok,_ in results], [True,False,False])
        self.assertIn("192.168.1.182:12001", results[0][1])
        self.assertIn("*IDN?", results[1][1])
        self.assertIn("19001", results[2][1])
        tuner.home_all.assert_not_called()
        tuner.close.assert_called_once()
        vna.close.assert_called_once()

    def test_vna_rejects_mixed_sweep_and_uses_correct_grid(self):
        cfg=VnaConfig(points=3,span_hz=200000)
        vna=VnaBackend.__new__(VnaBackend)
        vna.cfg=cfg
        vna.scpi=None
        f=433000000
        def point(i, hz):
            return {"pointNum":i,"frequency":hz,"measurements":{
                k+"_"+suffix: (.25 if suffix=="real" else 0)
                for k in ("S11","S21","S12","S22") for suffix in ("real","imag")}}
        points=iter([point(1,f),point(0,f-100000),point(1,f+10),
                     point(2,f+100000),point(0,f-100000),point(1,f),point(2,f+100000)])
        class Stream:
            def __init__(self,*a): pass
            def drain(self,*a): pass
            def close(self): pass
            def read_json(self,*a): return next(points)
        with patch.object(vna,"_setup",return_value=(f-100000,f+100000,3)), \
             patch("vna_backend.wait_opc"), patch("vna_backend._TraceStream",Stream):
            self.assertEqual(vna.measure_s2p(f),(f,.25+0j,.25+0j,.25+0j,.25+0j))


if __name__=="__main__":
    unittest.main()
