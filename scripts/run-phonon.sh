#!/bin/bash
set -euo pipefail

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
    rm supercell-$i.in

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
        abinit_local ab.in | tee out
    )
done

# Check calculations
grep -A 1 "Calculation completed" */out
grep "etot is converged" */out

conda deactivate

exit 0

