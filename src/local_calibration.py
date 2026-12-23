"""Direct, sequential Focus tuner characterization; no tuner service required."""
from __future__ import annotations

import csv
import json
import math
import re
import threading
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from calibration_store import calibration_filename, exact_hz
from config_loader import load_config
from make_adaptive_states_mhz import generate_state_rows
from tuner_backend import TunerBackend, TunerConfig
from vna_backend import VnaBackend, VnaConfig

PRESET_MHZ = "432, 433, 434, 868, 1296, 1298, 1420, 2304, 2320, 2400, 3400, 5760"
DENSITY = {"Quick": (10, 60, 16), "Standard": (20, 45, 24), "Dense": (30, 30, 40)}
HEADER = ["f_hz", "x_steps", "y_steps", "s11_re", "s11_im", "s21_re", "s21_im",
          "s12_re", "s12_im", "s22_re", "s22_im", "actual_f_hz"]


class Cancelled(Exception):
    pass


def frequencies(text):
    """Parse MHz values (comma/space separated) with exact integer-Hz resolution."""
    result = []
    for part in re.split(r"[\s,;]+", text.strip()):
        if not part:
            continue
        try:
            hz = Decimal(part) * 1_000_000
            if not hz.is_finite() or hz <= 0 or hz != hz.to_integral_value():
                raise ValueError()
            value = int(hz)
        except (InvalidOperation, ValueError, OverflowError):
            raise ValueError(f"Invalid MHz frequency: {part}") from None
        if value not in result:
            result.append(value)
    if not result:
        raise ValueError("Enter at least one frequency")
    return result


def tuner_profile(cfg, name):
    # enabled controls automatic legacy service use; this tool selects one
    # physical tuner explicitly, including normally disabled profiles.
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid tuner name")
    return next(t for t in cfg["tuners"] if t["name"] == name)


def path_relative(config_path, value):
    return Path(config_path).resolve().parent / value


def read_states(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [(int(r["x_steps"]), int(r["y_steps"])) for r in csv.DictReader(f)]
    if not rows:
        raise ValueError(f"Empty state table: {path}")
    return list(dict.fromkeys(rows))


def make_plan(config_path, name, freqs, density="Standard"):
    cfg = load_config(str(config_path))
    profile = tuner_profile(cfg, name)
    state_dir = path_relative(config_path, cfg.get("paths", {}).get("state_sets_dir", "states"))
    reference = read_states(state_dir / f"states_{name}.csv")
    xmin, xmax = min(x for x, y in reference), max(x for x, y in reference)
    ymin, ymax = min(y for x, y in reference), max(y for x, y in reference)
    if xmin < 0 or ymin < 0 or xmax <= xmin or ymax <= ymin:
        raise ValueError("Invalid reference state limits")
    # Never expand beyond the existing per-tuner reference mesh.
    # Same adaptive algorithm and traversal as previous scripts.
    plan = {}
    for f in freqs:
        f = exact_hz(f)
        if density == "Existing CSV":
            states = reference
        else:
            ny, phase, nx = DENSITY[density]
            rows, _ = generate_state_rows(f / 1e6, xmax_used=xmax, ymax=ymax,
                                          n_y=ny, phase_step_deg=phase, max_x_levels=nx)
            states = list(dict.fromkeys((max(xmin, r["x_steps"]), max(ymin, r["y_steps"]))
                                        for r in rows))
        if not states or any(not (xmin <= x <= xmax and ymin <= y <= ymax) for x, y in states):
            raise ValueError("Generated position outside reference limits")
        plan[f] = states
    return cfg, profile, plan, (xmin, xmax, ymin, ymax)


def create_backends(cfg, profile, stack):
    mode = profile.get("transport", "tcp").lower()
    if mode not in ("tcp", "serial"):
        raise ValueError("Unsupported tuner transport")
    conn = profile.get(mode, {})
    motion = profile.get("motion", {})
    tuner = TunerBackend(TunerConfig(
        mode=mode, host=conn.get("host", "127.0.0.1"),
        port=int(conn.get("port", 12001)) if mode == "tcp" else 12001,
        com=conn.get("port", "COM6") if mode == "serial" else "COM6",
        baud=int(conn.get("baud", 115200)),
        eol=str(conn.get("eol", "\n")).encode().decode("unicode_escape"),
        io_timeout_s=float(conn.get("io_timeout_s", .25)),
        query_timeout_s=float(conn.get("query_timeout_s", 2)),
        motion_ok_timeout_s=float(motion.get("motion_ok_timeout_s", 300)),
        move_verify_retries=int(motion.get("move_verify_retries", 2)),
        retry_delay_s=float(motion.get("retry_delay_s", .2)),
        post_home_delay_s=float(motion.get("post_home_delay_s", .1))))
    stack.callback(tuner.close)
    v = cfg["vna"]
    if not v.get("enabled", True):
        raise ValueError("VNA is disabled in configuration")
    scpi, m = v.get("scpi", {}), v.get("measure_one_point", {})
    vna = VnaBackend(VnaConfig(
        host=scpi.get("host", "127.0.0.1"), port=int(scpi.get("port", 19542)),
        trace_port=int(scpi.get("trace_port", 19001)),
        power_dbm=float(m.get("power_dbm", -10)), ifbw_hz=float(m.get("ifbw_hz", 10000)),
        avg=int(m.get("avg", 1)), span_hz=float(m.get("span_hz", 200000)),
        points=int(m.get("points", 3)), sweep_timeout_s=float(m.get("sweep_timeout_s", 8))))
    stack.callback(vna.close)
    return tuner, vna


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_manifest(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(path)


def characterize(config_path, name, dut_port, freqs, density="Standard", *,
                 cancel=None, notify=lambda event: None, backend_factory=create_backends):
    """Save each measured row to a partial CSV; publish only a complete frequency."""
    if dut_port not in (1, 2):
        raise ValueError("DUT-facing VNA port must be 1 or 2")
    cancel = cancel or threading.Event()
    cfg, profile, plan, limits = make_plan(config_path, name, freqs, density)
    if not plan:
        raise ValueError("No frequencies")
    if float(cfg.get("lookup", {}).get("z0_ohm", 50)) != 50:
        raise ValueError("LibreVNA calibration requires the 50-ohm reference impedance")
    m = cfg["vna"].get("measure_one_point", {})
    span = float(m.get("span_hz", 200000))
    pts = int(m.get("points", 3))
    if pts < 3 or pts % 2 == 0 or not math.isfinite(span) or span <= 0:
        raise ValueError("VNA needs an odd number of points >=3 and positive span")
    if min(plan) <= span / 2:
        raise ValueError("Sweep start must be positive")
    root = path_relative(config_path, cfg.get("paths", {}).get("cal_dir", "cal"))
    run = root / name / f"port{dut_port}" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run.mkdir(parents=True, exist_ok=False)
    manifest = {"schema": 1, "tuner": name, "dut_facing_vna_port": dut_port,
                "gamma_with_other_port_matched": f"S{dut_port}{dut_port}",
                "reference_impedance_ohm": cfg.get("lookup", {}).get("z0_ohm", 50),
                "started_utc": utc(), "status": "running", "density": density,
                "reference_mesh_limits": limits, "tuner_profile": profile, "vna": cfg["vna"],
                "frequencies": {str(f): {"planned": len(s), "measured": 0, "status": "pending"}
                                for f, s in plan.items()}}
    mp = run / "manifest.json"
    write_manifest(mp, manifest)
    notify({"type": "run", "path": str(run)})
    total = sum(map(len, plan.values()))
    done = 0
    start = time.monotonic()

    def check():
        if cancel.is_set():
            raise Cancelled("Stopped by operator")

    try:
        check()
        with ExitStack() as stack:
            tuner, vna = backend_factory(cfg, profile, stack)
            manifest["tuner_idn"], manifest["vna_idn"] = tuner.idn(), vna.idn()
            if not manifest["tuner_idn"] or not manifest["vna_idn"]:
                raise RuntimeError("Missing instrument identification")
            write_manifest(mp, manifest)
            check()
            notify({"type": "status", "message": "Homing tuner..."})
            tuner.home_all()
            if not tuner.is_homed():
                raise RuntimeError("Tuner did not report both axes homed")
            for f, states in plan.items():
                check()
                item = manifest["frequencies"][str(f)]
                item["status"] = "running"
                final = run / calibration_filename(f)
                partial = final.with_suffix(".partial.csv")
                notify({"type": "frequency", "frequency": f, "count": len(states)})
                with partial.open("x", newline="") as handle:
                    writer = csv.writer(handle)
                    writer.writerow(HEADER)
                    for x, y in states:
                        check()
                        xf = tuner.goto_x(x)
                        check()
                        yf = tuner.goto_y(y)
                        if (xf, yf) != (x, y):
                            raise RuntimeError("Tuner position verification failed")
                        check()
                        picked, *sparams = vna.measure_s2p(f)
                        if not math.isfinite(picked) or abs(picked - f) > 1:
                            raise RuntimeError(f"VNA returned {picked} Hz, expected {f} Hz")
                        if len(sparams) != 4 or not all(math.isfinite(z.real) and math.isfinite(z.imag) for z in sparams):
                            raise RuntimeError("Invalid S-parameters from VNA")
                        writer.writerow([f, x, y] + [v for z in sparams for v in (z.real, z.imag)] + [picked])
                        handle.flush()
                        item["measured"] += 1
                        done += 1
                        gamma = sparams[0 if dut_port == 1 else 3]
                        notify({"type": "point", "frequency": f, "done": done, "total": total,
                                "index": item["measured"], "count": len(states), "x": x, "y": y,
                                "gamma": gamma, "elapsed": time.monotonic() - start})
                partial.replace(final)
                item.update(status="complete", file=final.name)
                write_manifest(mp, manifest)
            manifest["status"] = "complete"
    except BaseException as exc:
        manifest["status"] = "cancelled" if isinstance(exc, Cancelled) else "failed"
        manifest["error"] = str(exc)
        for item in manifest["frequencies"].values():
            if item["status"] == "running":
                item["status"] = manifest["status"]
        raise
    finally:
        manifest["finished_utc"] = utc()
        write_manifest(mp, manifest)
    return run
