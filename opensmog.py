#!/usr/bin/env python3
import argparse
from pathlib import Path

from OpenSMOG import SBM
from openmm import XmlSerializer


def main():
    parser = argparse.ArgumentParser(
        description="Build an OpenMM System from SMOG 2 -OpenSMOG output."
    )
    parser.add_argument("--gro", type=Path, required=True)
    parser.add_argument("--top", type=Path, required=True)
    parser.add_argument("--xml", type=Path, required=True, help="OpenSMOG input XML")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        model = SBM(
            name=args.top.stem,
            time_step=0.002,
            collision_rate=1.0,
            temperature=50.0,
            r_cutoff=1.2,
            cmm=False,
        )
        model.loadSystem(
            Grofile=str(args.gro),
            Topfile=str(args.top),
            Xmlfile=str(args.xml),
        )
        args.output.write_text(
            XmlSerializer.serialize(model.system), encoding="utf-8"
        )
    except Exception as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
