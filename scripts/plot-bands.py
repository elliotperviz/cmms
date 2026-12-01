#!/usr/bin/env python3

# Backup script in case xmgrace is not working

import argparse
import re
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt


def read_agr(filename):
    """Read electronic band structure data from an ABINIT Grace file."""

    bands = []
    current_band = []
    ticks = {}
    labels = {}
    limits = {}
    ylabel = "Band Energy [eV]"
    reading_data = False

    with open(filename) as f:
        for line in f:

            line = line.strip()

            if not line or line.startswith("#"):
                continue

            # Axis limits
            match = re.match(
                r"@world\s+(xmin|xmax|ymin|ymax)\s+(\S+)",
                line
            )

            if match:
                limits[match.group(1)] = float(match.group(2))
                continue

            # High-symmetry k-point positions
            match = re.match(
                r"@xaxis\s+tick\s+major\s+(\d+)\s*,\s*(\S+)",
                line
            )

            if match:
                ticks[int(match.group(1))] = float(match.group(2))
                continue

            # High-symmetry k-point labels
            match = re.match(
                r'@xaxis\s+ticklabel\s+(\d+)\s*,\s*"(.*)"',
                line
            )

            if match:
                labels[int(match.group(1))] = match.group(2)
                continue

            # Energy-axis label
            match = re.match(r'@yaxis\s+label\s+"(.*)"', line)

            if match:
                ylabel = match.group(1)
                continue

            # Beginning of a band dataset
            if line.lower().startswith("@target"):

                if current_band:
                    bands.append(np.array(current_band))
                    current_band = []

                reading_data = False
                continue

            if line.lower() == "@type xy":
                reading_data = True
                continue

            # End of a band dataset
            if line == "&":

                if current_band:
                    bands.append(np.array(current_band))
                    current_band = []

                reading_data = False
                continue

            if line.startswith("@"):
                continue

            # Read k-point index and energy
            if reading_data:
                values = line.split()

                if len(values) >= 2:
                    current_band.append([
                        float(values[0]),
                        float(values[1])
                    ])

    if current_band:
        bands.append(np.array(current_band))

    if not bands:
        raise ValueError("No band datasets found in the AGR file.")

    return bands, ticks, labels, limits, ylabel


def main():

    parser = argparse.ArgumentParser(
        description="Plot ABINIT electronic bands from a Grace AGR file."
    )

    parser.add_argument(
        "filename",
        help="Input ABINIT EBANDS.agr file"
    )

    parser.add_argument(
        "--ylim", nargs=2, type=float,
        metavar=("EMIN", "EMAX"),
        help="Energy-axis limits in eV"
    )

    parser.add_argument(
        "--labels", nargs="+",
        help="High-symmetry point labels, e.g. G M K G"
    )

    parser.add_argument(
        "--shift", type=float, default=0.0,
        help="Additional energy reference to subtract in eV"
    )

    parser.add_argument(
        "--color", default="black",
        help="Band colour (default: black)"
    )

    parser.add_argument(
        "--linewidth", type=float, default=1.2,
        help="Band linewidth (default: 1.2)"
    )

    parser.add_argument(
        "--figsize", nargs=2, type=float, default=[6, 5],
        metavar=("WIDTH", "HEIGHT"),
        help="Figure dimensions in inches"
    )

    parser.add_argument(
        "-o", "--output",
        help="Output filename, e.g. bands.pdf or bands.png"
    )

    parser.add_argument(
        "--dpi", type=int, default=300,
        help="Output resolution (default: 300)"
    )

    args = parser.parse_args()

    bands, ticks, labels, limits, ylabel = read_agr(args.filename)

    fig, ax = plt.subplots(figsize=args.figsize)

    # Plot individual bands
    for band in bands:

        ax.plot(
            band[:, 0],
            band[:, 1] - args.shift,
            color=args.color,
            linewidth=args.linewidth
        )

    # Actual k-point range
    xmin = min(np.min(band[:, 0]) for band in bands)
    xmax = max(np.max(band[:, 0]) for band in bands)

    # High-symmetry point positions
    positions = sorted(set(ticks.values()) | {xmin, xmax})

    ax.set_xticks(positions)

    # High-symmetry point labels
    if args.labels:

        if len(args.labels) != len(positions):
            parser.error(
                f"Expected {len(positions)} labels for "
                f"k-point positions {positions}."
            )

        ticklabels = args.labels

    else:

        label_map = {
            position: labels.get(index, f"{position:g}")
            for index, position in ticks.items()
        }

        ticklabels = [
            label_map.get(position, f"{position:g}")
            for position in positions
        ]

    ticklabels = [
        r"$\Gamma$" if label.lower() in ("g", "gamma")
        else label
        for label in ticklabels
    ]

    ax.set_xticklabels(ticklabels)

    # Vertical lines at high-symmetry points
    for position in positions[1:-1]:
        ax.axvline(
            position,
            color="grey",
            linewidth=0.8
        )

    # Original Fermi energy
    ax.axhline(
        -args.shift,
        color="grey",
        linestyle="--",
        linewidth=0.8
    )

    ax.set_xlim(xmin, xmax)

    # Energy-axis limits
    if args.ylim:
        ax.set_ylim(args.ylim)

    elif "ymin" in limits and "ymax" in limits:
        ax.set_ylim(
            limits["ymin"] - args.shift,
            limits["ymax"] - args.shift
        )

    if args.shift == 0:
        ax.set_ylabel(r"$E-E_{\mathrm{F}}$ (eV)")
    else:
        ax.set_ylabel(r"$E-E_{\mathrm{ref}}$ (eV)")

    ax.tick_params(direction="in", labelsize=12)
    ax.yaxis.label.set_size(13)

    fig.tight_layout()

    print(f"Input file: {args.filename}")
    print(f"Number of bands: {len(bands)}")
    print(f"Number of k-points: {len(bands[0])}")
    print(f"High-symmetry indices: {positions}")
    print(f"High-symmetry labels: {ticklabels}")

    if args.output:
        fig.savefig(
            args.output,
            dpi=args.dpi,
            bbox_inches="tight"
        )
        print(f"Saved: {args.output}")

    else:
        plt.show()


if __name__ == "__main__":
    main()

