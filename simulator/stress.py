"""Run detection on many generated orders and report the score."""
import argparse

from contracts.models import OrderEvent
from simulator.generate import build
from simulator.score import score


def main():
    parser = argparse.ArgumentParser(description="Stress-test detection")
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--noisy", action="store_true")
    parser.add_argument("--shuffle", action="store_true")
    args = parser.parse_args()
    raw, labels = build(args.rounds, args.seed, noisy=args.noisy, shuffle=args.shuffle)
    events = [OrderEvent.model_validate(e) for e in raw]
    result = score(events, labels)
    print(f"Orders: {len(labels)}  Events: {len(events)}")
    print(f"Faults found: {result['found']} of {result['expected']}")
    print(f"Missed: {result['missed'] or 'none'}")
    print(f"False alarms: {result['false_alarms'] or 'none'}")


if __name__ == "__main__":
    main()