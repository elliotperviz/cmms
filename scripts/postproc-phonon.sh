#!/bin/bash
set -euo pipefail

# Initialise Conda
source "$(conda info --base)/etc/profile.d/conda.sh"

# Generate displaced supercells
conda activate phonopy

# Identify displaced supercells
list=$(ls -d */ | tr -d '/' | grep -Ev 'superc')

# Assemble list of ABINIT output files
force_files=()

for i in $list; do
    force_files+=("$i/ab.abo")
done

# Extract forces
phonopy-init -f "${force_files[@]}"

# Post-process band structure
phonopy --config band.conf -p

# Generate animation
anime_list=$(ls anime_*.conf | sed 's/^anime_//; s/\.conf$//')
for i in $anime_list ; do
	phonopy --config anime_${i}.conf
	mv anime.ascii anime_${i}.ascii
done

# Visualise with V_Sim, if available
if command -v v_sim >/dev/null 2>&1; then
    v_sim anime.ascii
else
    echo "V_Sim not installed or not available in PATH."
fi

conda deactivate

exit 0

