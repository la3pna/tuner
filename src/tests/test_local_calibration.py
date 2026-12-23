import csv
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_calibration import frequencies, make_plan, characterize, Cancelled, HISTORICAL_MODE, HISTORICAL_MHZ, read_states
from calibration_store import CalibrationStore, calibration_filename, CalRow

SRC = Path(__file__).resolve().parents[1]


class FakeTuner:
    def __init__(self):
        self.homed = False
        self.moves = []
    def idn(self): return "Focus fake"
    def home_all(self): self.homed = True
    def is_homed(self): return self.homed
    def goto_x(self, x):
        assert self.homed
        self.moves.append(("x", x))
        return x
    def goto_y(self, y):
        self.moves.append(("y", y))
        return y


class FakeVna:
    def __init__(self, offset=0): self.offset = offset
    def idn(self): return "LibreVNA fake"
    def measure_s2p(self, f):
        return f+self.offset, .1+.2j, .8+.1j, .7-.1j, .3-.4j


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.config = self.root / "config.json"
        shutil.copy(SRC / "config.json", self.config)
        shutil.copytree(SRC / "states", self.root / "states")
        self.tuner = FakeTuner()

    def factory(self, cfg, profile, stack):
        return self.tuner, FakeVna()

    def test_frequency_parse(self):
        self.assertEqual(frequencies("433, 1296.25; 433"), [433000000,1296250000])
        for invalid in ("", "-3", "nan", "433.0000001", "0"):
            with self.assertRaises(ValueError):
                frequencies(invalid)

    def test_bounds_and_counts(self):
        for name, ymax in (("tuner1",2920),("tuner2",2980)):
            _, _, plan, limits = make_plan(self.config,name,[433000000,5760000000])
            self.assertEqual(limits,(200,14550,50,ymax))
            for states in plan.values():
                self.assertEqual(len(states),len(set(states)))
                self.assertTrue(all(200<=x<=14550 and 50<=y<=ymax for x,y in states))
        self.assertEqual(len(make_plan(self.config,"tuner2",[433000000])[2][433000000]),157)

    def test_historical_scaled_preserves_count_and_order(self):
        original = read_states(self.root / "states/historical/states_433MHz_adaptive.csv")
        fs = frequencies(HISTORICAL_MHZ)
        for name, ymax in (("tuner1",2920),("tuner2",2980)):
            _, _, plan, bounds = make_plan(self.config,name,fs,HISTORICAL_MODE)
            self.assertEqual(sum(map(len,plan.values())),3030)
            self.assertEqual(len(plan[433000000]),157)
            self.assertEqual(plan[433000000][0],(200,50))
            expected = [(round(200 + x*14350/14600),round(50 + y*(ymax-50)/3030)) for x,y in original]
            self.assertEqual(plan[433000000],expected)
            for states in plan.values():
                self.assertEqual(len(states),len(set(states)))
                self.assertTrue(all(200<=x<=14550 and 50<=y<=ymax for x,y in states))
        with self.assertRaisesRegex(ValueError,"No archived"):
            make_plan(self.config,"tuner2",[434000000],HISTORICAL_MODE)
        with self.assertRaisesRegex(ValueError,"exact archived"):
            make_plan(self.config,"tuner2",[433250000],HISTORICAL_MODE)

    def test_historical_manifest(self):
        run=characterize(self.config,"tuner2",2,[433000000],HISTORICAL_MODE,
                         backend_factory=self.factory)
        data=json.loads((run/"manifest.json").read_text())
        source=data["frequencies"]["433000000"]["state_source"]
        self.assertEqual(source["file"],"states_433MHz_adaptive.csv")
        self.assertEqual(source["original_bounds"],[0,14600,0,3030])
        self.assertEqual(source["scaled_bounds"],[200,14550,50,2980])
        import hashlib
        self.assertEqual(source["sha256"],hashlib.sha256(
            (self.root/"states/historical/states_433MHz_adaptive.csv").read_bytes()).hexdigest())

    def test_original_archive_hashes(self):
        import hashlib
        archive=SRC/"states/historical"
        for line in (archive/"SHA256SUMS.txt").read_text().splitlines():
            sha,name=line.split("  ",1)
            self.assertEqual(hashlib.sha256((archive/name).read_bytes()).hexdigest(),sha)

    def test_complete_and_readback(self):
        events=[]
        run=characterize(self.config,"tuner2",2,[433000000,433250000],"Quick",
                         backend_factory=self.factory,notify=events.append)
        self.assertEqual(run.parent.parent.name,"tuner2")
        self.assertEqual(run.parent.name,"port2")
        data=json.loads((run/"manifest.json").read_text())
        self.assertEqual(data["status"],"complete")
        self.assertTrue(self.tuner.homed)
        self.assertEqual(data["gamma_with_other_port_matched"],"S22")
        store=CalibrationStore(str(run))
        for f in (433000000,433250000):
            path,rows=store.load_freq(f)
            self.assertEqual(Path(path).name,calibration_filename(f))
            self.assertEqual(len(rows),data["frequencies"][str(f)]["planned"])
            self.assertEqual(rows[0].s22,.3-.4j)
        self.assertEqual(next(e["gamma"] for e in events if e["type"]=="point"),.3-.4j)
        with self.assertRaises(FileNotFoundError):
            store.load_freq(433100000)

    def test_cancel_preserves_partial(self):
        stop=threading.Event()
        def notify(e):
            if e["type"]=="point": stop.set()
        with self.assertRaises(Cancelled):
            characterize(self.config,"tuner2",1,[433000000],"Quick",
                         backend_factory=self.factory,notify=notify,cancel=stop)
        run=next((self.root/"cal/tuner2/port1").iterdir())
        manifest=json.loads((run/"manifest.json").read_text())
        self.assertEqual(manifest["status"],"cancelled")
        self.assertEqual(manifest["frequencies"]["433000000"]["measured"],1)
        self.assertFalse((run/"f_0433MHz.csv").exists())
        with (run/"f_0433MHz.partial.csv").open() as h:
            self.assertEqual(len(list(csv.DictReader(h))),1)

    def test_wrong_frequency_fails(self):
        with self.assertRaises(RuntimeError):
            characterize(self.config,"tuner1",2,[433000000],"Quick",
                         backend_factory=lambda cfg,p,s:(self.tuner,FakeVna(100)))
        run=next((self.root/"cal/tuner1/port2").iterdir())
        self.assertEqual(json.loads((run/"manifest.json").read_text())["status"],"failed")
        self.assertFalse((run/"f_0433MHz.csv").exists())

    def test_legacy_store_exact_frequency(self):
        store=CalibrationStore(str(self.root/"legacy"))
        r=CalRow(200,50,0j,1+0j,1+0j,0j)
        store.save_freq(433000000,[r])
        store.save_freq(433250000,[r])
        fresh=CalibrationStore(str(self.root/"legacy"))
        self.assertEqual(fresh.load_freq(433000000)[1],[r])
        self.assertEqual(fresh.load_freq(433250000)[1],[r])
        with self.assertRaises(FileNotFoundError):
            fresh.load_freq(433100000)


if __name__=="__main__":
    unittest.main()
