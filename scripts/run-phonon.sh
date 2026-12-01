#!/bin/bash
set -euo pipefail

# Default number of MPI processes
NPROC=1

# Usage message
usage() {
    cat <<EOF
Usage: run-phonon.sh [OPTIONS]

Generate displaced supercells using Phonopy and perform
finite-displacement force calculations using ABINIT.

Options:
    -n, --nproc N    Number of MPI processes per ABINIT calculation
                     (default: 1).
    -h, --help       Display this help message and exit.

Examples:
    run-phonon.sh
    run-phonon.sh -n 8
    run-phonon.sh --nproc 8
EOF
}

# Parse command-line arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        -n|--nproc)
            if [[ $# -lt 2 || ! "$2" =~ ^[1-9][0-9]*$ ]]; then
                echo "ERROR: $1 requires a positive integer." >&2
                exit 1
            fi
            NPROC="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown argument '$1'." >&2
            usage >&2
            exit 1
            ;;
    esac
done

# Initialise Conda
source "$(conda info --base)/etc/profile.d/conda.sh"

# Generate displaced supercells
conda activate phonopy

phonopy-init --abinit -d disp.conf -c prim.in --pa P

# Identify displaced supercells
list=$(ls supercell-*.in | grep -oE '[0-9]{3}')

# Prepare displaced supercell calculations
for i in $list; do
    mkdir -p "$i"

    cat "supercell-$i.in" ab_common > "$i/ab.in"
    rm "supercell-$i.in"

    (
        cd "$i"
        ln -sf ../*.psp8 .
    )
done

# Run ABINIT
conda activate abinit

for i in $list; do
    (
        cd "$i"

        echo "=================================================="
        echo "Displacement:  $i"
        echo "MPI processes: $NPROC"
        echo "=================================================="

        ABINIT_NPROC="$NPROC" abinit_local ab.in 2>&1 | tee out
    )
done

# Check calculations
grep -A 1 "Calculation completed" */out
grep "etot is converged" */out

conda deactivate

exit 0
