import socket
import unittest
from unittest.mock import patch
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuner_backend import TunerBackend, TunerConfig
from vna_backend import VnaBackend, VnaConfig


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
