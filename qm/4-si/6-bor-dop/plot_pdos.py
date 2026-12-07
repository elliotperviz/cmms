#!/usr/bin/env python3

import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl

plt.rcParams["text.usetex"] = True
mpl.rcParams["font.family"] = "serif"
mpl.rcParams["font.serif"] = ["Computer Modern Roman"]

HA_TO_EV = 27.211386245988

# ==========================================================
# User settings
# ==========================================================

prefix = "ab_nscfo_DS3"

si_atoms = [1, 2, 3, 4, 5, 6, 7]
b_atoms = [8]

emin = -2.0
emax = 2.0

# ==========================================================
# Read total DOS and Fermi energy
# ==========================================================

total_file = f"{prefix}_DOS_TOTAL"

data = np.loadtxt(total_file, comments="#")

energy = data[:, 0]
dos_total = data[:, 1]

with open(total_file, "r") as f:

    for line in f:

        if "Fermi energy" in line:

            efermi = float(line.split(":")[-1])
            break

    else:

        raise ValueError("Fermi energy not found")

# ==========================================================
# Read and sum atomic DOS contributions
# ==========================================================

def sum_pdos(atoms, columns):

    pdos = np.zeros_like(energy)

    for atom in atoms:

        filename = f"{prefix}_DOS_AT{atom:04d}"

        data = np.loadtxt(filename, comments="#")

        if not np.allclose(data[:, 0], energy):
            raise ValueError(f"Inconsistent energy grid: {filename}")

        pdos += np.sum(data[:, columns], axis=1)

    return pdos


# Python column indices:
# 0 = energy
# 1 = s
# 2 = p
# 3 = d
# 4 = f
# 5 = g

# Silicon: all angular momentum channels
dos_si = sum_pdos(si_atoms, [1, 2, 3, 4, 5])

# Boron: p orbitals
dos_b_p = sum_pdos(b_atoms, [2])

# Boron: all other orbitals
dos_b_other = sum_pdos(b_atoms, [1, 3, 4, 5])

# ==========================================================
# Unit conversions
# ==========================================================

energy = (energy - efermi) * HA_TO_EV

dos_total /= HA_TO_EV
dos_si /= HA_TO_EV
dos_b_p /= HA_TO_EV
dos_b_other /= HA_TO_EV

# ==========================================================
# Plot stacked projected DOS
# ==========================================================

fig, ax = plt.subplots(figsize=(6, 4))

contributions = [
    ("Si", dos_si, "#4C72B0"),
    ("B (other)", dos_b_other, "#FDD49E"),
    ("B (p)", dos_b_p, "#D95F02")
]

cumulative_dos = np.zeros_like(energy)

for label, pdos, color in contributions:

    ax.fill_between(
        energy,
        cumulative_dos,
        cumulative_dos + pdos,
        color=color,
        alpha=0.75,
        linewidth=0,
        label=label
    )

    cumulative_dos += pdos

# Total DOS outline

ax.plot(
    energy,
    cumulative_dos,
    color="black",
    linewidth=1.5,
    label="Projected DOS"
)

ax.plot(
    energy,
    dos_total,
    color="black",
    linestyle="--",
    linewidth=1.5,
    label="Total DOS"
)

# Fermi energy

ax.axvline(
    0.0,
    linestyle="--",
    linewidth=1.5,
    color="0.5"
)

# ==========================================================
# Formatting
# ==========================================================

ax.set_xlabel(r"$E-E_{\mathrm{F}}$ (eV)", fontsize=18)
ax.set_ylabel(r"DOS (states/eV)", fontsize=18)

ax.set_xlim(emin, emax)

mask = (energy >= emin) & (energy <= emax)

dos_max = max(
    np.max(dos_total[mask]),
    np.max(cumulative_dos[mask])
)

ax.set_ylim(0, 1.1 * dos_max)

ax.tick_params(axis="both", labelsize=16)

ax.legend(
    fontsize=13,
    frameon=False,
    loc="upper right"
)

plt.tight_layout()
plt.savefig("pdos.pdf")
plt.close()

# ==========================================================
# Export species-resolved DOS
# ==========================================================

np.savetxt(
    "species_dos.dat",
    np.column_stack((
        energy,
        dos_total,
        dos_si,
        dos_b_other,
        dos_b_p,
        cumulative_dos
    )),
    header="E-EF Total Si B_other B_p Projected_total"
)
