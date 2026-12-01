#!/usr/bin/env python3
"""
Compute the electronic band gap from ABINIT ASCII outputs.

Usage:
    compute_gap.py ab.abo abo_DS1_EIG
    compute_gap.py ab.abo abo_DS2_EIG
    compute_gap.py ab.abo abo_DS2_EIG --unit hartree
    compute_gap.py ab.abo abo_DS2_EIG --dump-csv bands.csv

Dependencies:
    Python standard library only.

Supports:
    Non-spin-polarised semiconductors and insulators
    with integer band filling.
"""

import argparse
import csv
import math
import re
import sys


HARTREE_TO_EV = 27.211386245988

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?"


def to_float(value):
    """Convert a number, including Fortran D notation."""

    return float(value.replace("D", "E").replace("d", "e"))


def get_dataset_index(eig_path):
    """Determine the dataset index from the EIG filename."""

    match = re.search(r"_DS(\d+)_EIG", eig_path)

    return int(match.group(1)) if match else None


def parse_abo(abo_path, dataset):
    """Read electronic parameters from ABINIT DatasetInfo blocks."""

    with open(abo_path, "r", encoding="utf-8",
              errors="ignore") as fh:

        text = fh.read()

    blocks = re.findall(
        r"^---\s+!DatasetInfo[ \t]*\n(.*?)^\.\.\.",
        text,
        flags=re.MULTILINE | re.DOTALL
    )

    if not blocks:
        raise ValueError(
            "No DatasetInfo blocks found in ABINIT output."
        )

    def extract(block, variable):

        match = re.search(
            rf"\b{re.escape(variable)}\s*:\s*({NUMBER})",
            block
        )

        if match is None:
            raise ValueError(
                f"Could not determine '{variable}' "
                "from DatasetInfo block."
            )

        return to_float(match.group(1))

    datasets = {}

    for block in blocks:

        dtset = int(extract(block, "dtset"))

        datasets[dtset] = block

    if dataset is None:

        if len(datasets) == 1:
            dataset = next(iter(datasets))
        else:
            raise ValueError(
                "Could not identify dataset from EIG filename. "
                f"Available datasets: {sorted(datasets)}"
            )

    if dataset not in datasets:
        raise ValueError(
            f"Dataset {dataset} not found in ABINIT output. "
            f"Available datasets: {sorted(datasets)}"
        )

    block = datasets[dataset]

    nelect = extract(block, "nelect")
    nsppol = int(extract(block, "nsppol"))
    nspinor = int(extract(block, "nspinor"))
    occopt = int(extract(block, "occopt"))

    if occopt != 1:
        print(
            f"Warning: occopt={occopt}. "
            "Band edges will be determined from nominal "
            "band filling rather than actual occupations.",
            file=sys.stderr
        )
    
    return nelect, nsppol, nspinor

def determine_nocc(nelect, nsppol, nspinor):
    """Determine the number of occupied bands."""

    if nsppol != 1 or nspinor != 1:
        raise ValueError(
            "This script currently supports only "
            "non-spin-polarised scalar calculations "
            "(nsppol=1, nspinor=1)."
        )

    nocc_float = nelect / 2.0
    nocc = round(nocc_float)

    if not math.isclose(
        nocc_float, nocc, rel_tol=0.0, abs_tol=1e-6
    ):
        raise ValueError(
            f"Electron count {nelect} is inconsistent "
            "with integer band filling."
        )

    return nocc


def parse_eigen_ascii(eig_path):
    """Read eigenvalues and k-point coordinates."""

    header_re = re.compile(
        r"kpt#\s*(\d+)\s*,\s*nband\s*=\s*(\d+)",
        re.IGNORECASE
    )

    kpoint_re = re.compile(
        rf"\bkpt\s*=\s*({NUMBER})\s+"
        rf"({NUMBER})\s+({NUMBER})",
        re.IGNORECASE
    )

    with open(eig_path, "r", encoding="utf-8",
              errors="ignore") as fh:

        lines = fh.readlines()

    kpts = []
    i = 0

    while i < len(lines):

        header = header_re.search(lines[i])

        if not header:
            i += 1
            continue

        knum = int(header.group(1))
        nband = int(header.group(2))

        coord_match = kpoint_re.search(lines[i])

        if coord_match:
            coords = tuple(
                to_float(x) for x in coord_match.groups()
            )
        else:
            coords = None

        evs = []
        j = i + 1

        while j < len(lines) and len(evs) < nband:

            if header_re.search(lines[j]):
                break

            evs.extend(
                to_float(x)
                for x in re.findall(NUMBER, lines[j])
            )

            j += 1

        if len(evs) != nband:
            raise ValueError(
                f"Expected {nband} eigenvalues at "
                f"k-point {knum}, found {len(evs)}."
            )

        kpts.append({
            "kpt_index": knum,
            "coords": coords,
            "nband": nband,
            "eigenvalues": evs
        })

        i = j

    if not kpts:
        raise ValueError("No k-points found in EIG file.")

    return kpts


def same_kpoint(k1, k2, tol=1e-5):
    """Compare k-points modulo reciprocal lattice vectors."""

    if k1["coords"] is None or k2["coords"] is None:
        return k1["kpt_index"] == k2["kpt_index"]

    for x, y in zip(k1["coords"], k2["coords"]):

        diff = x - y
        diff -= round(diff)

        if abs(diff) > tol:
            return False

    return True


def format_energy(energy, unit):

    if unit == "ev":
        return f"{energy * HARTREE_TO_EV:.6f} eV"

    return f"{energy:.8e} Ha"


def format_kpoint(coords):

    if coords is None:
        return "Unavailable"

    return "(" + ", ".join(f"{x:.6f}" for x in coords) + ")"


def main():

    parser = argparse.ArgumentParser(
        description="Compute band gaps from ABINIT ASCII outputs."
    )

    parser.add_argument(
        "abo",
        help="Path to ABINIT output file"
    )

    parser.add_argument(
        "eig",
        help="Path to ABINIT eigenvalue file"
    )

    parser.add_argument(
        "--unit",
        choices=["ev", "hartree"],
        default="ev",
        help="Output energy unit (default: ev)"
    )

    parser.add_argument(
        "--tol",
        type=float,
        default=1e-5,
        help="Energy tolerance in Hartree (default: 1e-5)"
    )

    parser.add_argument(
        "--dump-csv",
        default=None,
        help="Write k-point-resolved band edges to CSV"
    )

    args = parser.parse_args()

    try:

        dataset = get_dataset_index(args.eig)

        nelect, nsppol, nspinor = parse_abo(
            args.abo, dataset
        )

        nocc = determine_nocc(
            nelect, nsppol, nspinor
        )

        kpts = parse_eigen_ascii(args.eig)

        for kpt in kpts:

            if not 0 < nocc < kpt["nband"]:
                raise ValueError(
                    f"Insufficient bands at k-point "
                    f"{kpt['kpt_index']}."
                )

            evs = kpt["eigenvalues"]

            kpt["vbm"] = evs[nocc - 1]
            kpt["cbm"] = evs[nocc]

            kpt["direct_gap"] = (
                kpt["cbm"] - kpt["vbm"]
            )

    except (OSError, ValueError) as err:

        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)

    # Global band extrema.

    vbm_k = max(kpts, key=lambda k: k["vbm"])
    cbm_k = min(kpts, key=lambda k: k["cbm"])

    vbm = vbm_k["vbm"]
    cbm = cbm_k["cbm"]

    gap = cbm - vbm

    # Account for energetically equivalent extrema.

    vbm_candidates = [
        k for k in kpts
        if abs(k["vbm"] - vbm) <= args.tol
    ]

    cbm_candidates = [
        k for k in kpts
        if abs(k["cbm"] - cbm) <= args.tol
    ]

    direct = any(
        same_kpoint(vk, ck)
        for vk in vbm_candidates
        for ck in cbm_candidates
    )

    # Minimum direct gap.

    direct_k = min(kpts, key=lambda k: k["direct_gap"])

    print("Electronic structure:")
    print(f"  Dataset: {dataset}")
    print(f"  Number of electrons: {nelect:g}")
    print(f"  Number of occupied bands: {nocc}")
    print(f"  Number of k-points: {len(kpts)}")
    print(f"  nsppol: {nsppol}")
    print(f"  nspinor: {nspinor}")

    print("\nGlobal results:")

    print(
        f"  VBM: kpt #{vbm_k['kpt_index']}, "
        f"band #{nocc}"
    )

    print(f"    k-point: {format_kpoint(vbm_k['coords'])}")
    print(f"    Energy: {format_energy(vbm, args.unit)}")

    print(
        f"  CBM: kpt #{cbm_k['kpt_index']}, "
        f"band #{nocc + 1}"
    )

    print(f"    k-point: {format_kpoint(cbm_k['coords'])}")
    print(f"    Energy: {format_energy(cbm, args.unit)}")

    print(f"  Fundamental gap: {format_energy(gap, args.unit)}")

    if gap < -args.tol:
        print("  Nature: overlapping valence/conduction bands")

    elif gap <= args.tol:
        print("  Nature: zero gap within numerical tolerance")

    else:
        print(f"  Nature: {'direct' if direct else 'indirect'}")

    print(
        "  Minimum direct gap: "
        f"{format_energy(direct_k['direct_gap'], args.unit)}"
    )

    print(f"    kpt #{direct_k['kpt_index']}")
    print(f"    k-point: {format_kpoint(direct_k['coords'])}")

    # Optional CSV output.

    if args.dump_csv:

        factor = (
            HARTREE_TO_EV if args.unit == "ev" else 1.0
        )

        with open(args.dump_csv, "w", newline="") as fh:

            writer = csv.writer(fh)

            writer.writerow([
                "kpt_index",
                "kx", "ky", "kz",
                "vbm_band",
                "cbm_band",
                f"vbm_{args.unit}",
                f"cbm_{args.unit}",
                f"direct_gap_{args.unit}"
            ])

            for k in kpts:

                coords = k["coords"] or ("", "", "")

                writer.writerow([
                    k["kpt_index"],
                    *coords,
                    nocc,
                    nocc + 1,
                    k["vbm"] * factor,
                    k["cbm"] * factor,
                    k["direct_gap"] * factor
                ])

        print(f"\nResults written to {args.dump_csv}")


if __name__ == "__main__":
    main()
