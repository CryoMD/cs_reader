#!/usr/bin/env python3
"""Run Martinize 2 and serialize its Martini 2.2 topology for CryoMD."""

import argparse
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import NamedTemporaryFile

from martini_openmm.martini import MartiniTopFile
from openmm import CustomNonbondedForce, XmlSerializer, app, unit


def main():
    parser = argparse.ArgumentParser(
        description="Generate a Martini PDB, GROMACS topology and OpenMM System.",
        usage="%(prog)s --xml SYSTEM_XML -f INPUT -o TOP -x PDB [Martinize 2 options]",
        allow_abbrev=False,
    )
    parser.add_argument("--xml", type=Path, required=True)
    parser.add_argument("-f", type=Path, required=True, help="Atomistic input PDB")
    parser.add_argument("-o", type=Path, required=True, help="Martinize topology output")
    parser.add_argument("-x", type=Path, required=True, help="Martinize PDB output")
    parser.add_argument("-ff", default="martini3001", choices=["martini3001", "martini22"])
    args, options = parser.parse_known_args()
    if len({path.resolve() for path in (args.xml, args.o, args.x)}) != 3:
        parser.error("PDB, topology and XML outputs must have distinct paths")

    martinize_args = ["-f", str(args.f), *options, "-o", str(args.o), "-x", str(args.x), "-ff", args.ff]
    temporary = None
    try:
        if "__compiled__" in globals():
            from martinize2_entry import entry

            sys.argv = ["martinize2", *martinize_args]
            entry()
        else:
            subprocess.run(["martinize2", *martinize_args], check=True)

        parameter_dir = Path(__file__).resolve().parent
        if args.ff == "martini3001":
            parameters = "martini_v3.0.0.itp"
            destination = args.o.parent / parameters
            source = parameter_dir / parameters
            if destination.resolve() != source.resolve():
                copyfile(source, destination)
            args.o.write_text(
                args.o.read_text().replace('#include "martini.itp"', f'#include "{parameters}"')
            )

        pdb = app.PDBFile(str(args.x))
        # The parser requires box dimensions during construction. The exported
        # isolated system uses the same Martini cutoff without periodic images.
        topology = MartiniTopFile(
            str(args.o),
            unitCellDimensions=(3, 3, 3) * unit.nanometer,
            includeDir=str(parameter_dir),
        )
        system = topology.create_system(remove_com_motion=False)
        for force in system.getForces():
            if isinstance(force, CustomNonbondedForce):
                if force.getNonbondedMethod() == CustomNonbondedForce.CutoffPeriodic:
                    force.setNonbondedMethod(CustomNonbondedForce.CutoffNonPeriodic)
        if system.usesPeriodicBoundaryConditions():
            raise ValueError("the generated topology still requires periodic boundaries")
        if system.getNumParticles() != pdb.topology.getNumAtoms():
            raise ValueError("Martini topology and PDB particle counts differ")

        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=args.xml.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(XmlSerializer.serialize(system))
        os.replace(temporary, args.xml)
    except Exception as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
