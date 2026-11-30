#!/usr/bin/env bash

set -euo pipefail

usage() {
    echo "Usage: $(basename "$0") <DOS_FILE> [DOS_FILE ...]"
    echo
    echo "Shift ABINIT DOS energies relative to the Fermi level"
    echo "and convert the energy axis from Hartree to eV."
    echo
    echo "Supports total and atom-projected DOS files."
    echo "All DOS and integrated DOS columns are preserved."
    echo
    echo "Options:"
    echo "  -h, --help    Display this help message"
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    usage
    exit 0
fi

if [[ $# -eq 0 ]]; then
    usage >&2
    exit 1
fi

for FILE in "$@"; do

    if [[ ! -f "$FILE" ]]; then
        echo "ERROR: File '$FILE' does not exist." >&2
        exit 1
    fi

    # Generate output filename
    BASENAME="$(basename "$FILE")"
    OUTPUT="DOS_${BASENAME#*DOS_}_SHIFTED"

    # Extract Fermi energy and header line number
    efermi=$(awk '/Fermi energy/ {print $5; exit}' "$FILE")
    ln=$(awk '/energy\(Ha\)/ {print NR; exit}' "$FILE")

    if [[ -z "$efermi" || -z "$ln" ]]; then
        echo "ERROR: Could not identify Fermi energy or DOS header in $FILE." >&2
        exit 1
    fi

    # Shift energies and preserve all DOS columns
    awk -v ef="$efermi" -v ln="$ln" -v ha2ev=27.211386 '
    BEGIN {
        printf "# Original Fermi energy = %.8f eV\n", ef * ha2ev
        printf "# Energies shifted relative to Fermi level\n"
        printf "# DOS columns retain their original units\n"
    }

    NR == ln {
        sub(/energy\(Ha\)/, "energy(eV)")
        print
        next
    }

    NR > ln {
        if (NF == 0 || $1 ~ /^#/) {
            print
            next
        }

        printf "%.8f", ($1-ef)*ha2ev

        for (i=2; i<=NF; i++) {
            printf " %s", $i
        }

        printf "\n"
    }
    ' "$FILE" > "$OUTPUT"

    echo "$FILE -> $OUTPUT"

done
