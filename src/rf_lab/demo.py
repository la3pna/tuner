"""Offline smoke demo: python -m rf_lab.demo (from src)."""
from .instruments import SimulatedNoiseReceiver
from dataclasses import asdict
import json


def main():
    receiver = SimulatedNoiseReceiver()
    for frequency in (433e6, 868e6, 1296e6):
        receiver.configure(frequency)
        receiver.calibrate()
        row = asdict(receiver.measure())
        row["raw"] = row["raw"].hex()
        print(json.dumps(row))


if __name__ == "__main__":
    main()
