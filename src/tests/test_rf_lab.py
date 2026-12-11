import json
import tempfile
import threading
import unittest
from pathlib import Path

from rf_lab.transport import Session, TextInstrument
from rf_lab.prologix import GpibSettings, PrologixAdapter
from rf_lab.instruments import SimulatedNoiseReceiver
from rf_lab.profiles import load_profiles, DriverRegistry


class FakeTransport:
    def __init__(self, response=b""):
        self.response = bytearray(response)
        self.writes = []
        self.closed = False

    def write(self, data):
        self.writes.append(data)

    def read(self, count, timeout):
        data = bytes(self.response[:count])
        del self.response[:count]
        return data

    def close(self):
        self.closed = True


class TransportTests(unittest.TestCase):
    def test_direct_query(self):
        fake = FakeTransport(b"OK\r\n")
        io = TextInstrument(Session(fake), rx_end=b"\r\n")
        self.assertEqual(io.query(b"TEST?"), b"OK")
        self.assertEqual(fake.writes, [b"TEST?\r\n"])

    def test_timeout_poison(self):
        fake = FakeTransport(b"partial")
        io = TextInstrument(Session(fake))
        with self.assertRaises(TimeoutError):
            io.query(b"TEST?")
        with self.assertRaises(RuntimeError):
            io.query(b"TEST?")
        io.session.close()
        self.assertTrue(fake.closed)

    def test_gpib_eoi(self):
        fake = FakeTransport(b"1.0,20.0\r\n\x04")
        adapter = PrologixAdapter(Session(fake))
        self.assertEqual(adapter.query(GpibSettings(8), b"TEST?"),
                         b"1.0,20.0\r\n")
        self.assertIn(b"++addr 8\n", fake.writes)
        self.assertIn(b"++auto 0\n", fake.writes)
        self.assertEqual(fake.writes[-1], b"++read eoi\n")

    def test_gpib_lf(self):
        fake = FakeTransport(b"OK\n")
        adapter = PrologixAdapter(Session(fake))
        self.assertEqual(adapter.query(GpibSettings(8, read_mode="lf"),
                                       b"TEST?"), b"OK")
        self.assertEqual(fake.writes[-1], b"++read 10\n")

    def test_address_validation(self):
        with self.assertRaises(ValueError):
            GpibSettings(31)

    def test_command_escape(self):
        self.assertEqual(PrologixAdapter._payload(b"++TEST"), b"\x1b+\x1b+TEST\n")
        with self.assertRaises(ValueError):
            PrologixAdapter._payload(b"TEST\n")

    def test_shared_adapter_serializes(self):
        fake = FakeTransport(b"A\x04B\x04")
        adapter = PrologixAdapter(Session(fake))
        barrier = threading.Barrier(2)
        results = {}
        def run(address):
            barrier.wait()
            results[address] = adapter.query(GpibSettings(address), b"TEST?")
        threads = [threading.Thread(target=run, args=(a,)) for a in (8, 22)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(set(results.values()), {b"A", b"B"})
        addresses = [i for i,v in enumerate(fake.writes) if v.startswith(b"++addr ")]
        reads = [i for i,v in enumerate(fake.writes) if v == b"++read eoi\n"]
        self.assertLess(addresses[0], reads[0])
        self.assertLess(reads[0], addresses[1])
        self.assertLess(addresses[1], reads[1])


class ReceiverTests(unittest.TestCase):
    def test_calibration_required(self):
        receiver = SimulatedNoiseReceiver()
        with self.assertRaises(RuntimeError):
            receiver.measure()
        receiver.configure(433e6)
        receiver.calibrate()
        self.assertTrue(receiver.measure().simulated)
        receiver.configure(868e6)
        with self.assertRaises(RuntimeError):
            receiver.measure()

    def test_profile_and_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profiles.json"
            path.write_text(json.dumps({"version":1,"instruments":[
                {"id":"nf","driver":"mock","transport":"simulated","resource":"local"}],
                "roles":{"noise_receiver":"nf"}}))
            profiles, roles = load_profiles(path)
            registry = DriverRegistry()
            registry.register("mock", lambda p, io: SimulatedNoiseReceiver())
            receiver = registry.create(profiles[roles["noise_receiver"]])
            self.assertIsInstance(receiver, SimulatedNoiseReceiver)


if __name__ == "__main__":
    unittest.main()
