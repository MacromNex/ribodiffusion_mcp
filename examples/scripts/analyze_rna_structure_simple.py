#!/usr/bin/env python3
"""
Analyze RNA structure from PDB file (simplified version).

This script provides basic RNA structure analysis without complex dependencies.
It extracts structural features and validates the PDB file.

Usage:
    python analyze_rna_structure_simple.py examples/data/R1107.pdb --chain A
"""

import os
import sys
import json
import argparse
from pathlib import Path
import time

try:
    from Bio import PDB
    import numpy as np
except ImportError as e:
    print(f"Error importing dependencies: {e}")
    print("Please ensure biopython and numpy are installed.")
    sys.exit(1)


def analyze_pdb_structure(pdb_file, chain=None):
    """
    Analyze RNA structure from PDB file (simplified version).

    Args:
        pdb_file: Path to PDB file
        chain: Specific chain to analyze (default: all chains)

    Returns:
        Dictionary with structure analysis results
    """
    results = {
        "status": "success",
        "pdb_file": str(pdb_file),
        "chain": chain,
        "analysis": {}
    }

    try:
        # Parse PDB structure
        parser = PDB.PDBParser(QUIET=True)
        structure = parser.get_structure('rna', pdb_file)

        # Extract sequence and coordinates
        sequence = ""
        coordinates = []
        atom_types = []
        residue_count = 0

        for model in structure:
            for chain_obj in model:
                if chain and chain_obj.id != chain:
                    continue

                for residue in chain_obj:
                    if residue.id[0] == ' ':  # Only standard residues
                        residue_count += 1

                        # Get residue name and convert to single letter
                        res_name = residue.resname.strip()
                        if res_name in ['A', 'U', 'G', 'C', 'T']:
                            sequence += res_name
                        elif res_name in ['ADE', 'URA', 'GUA', 'CYT', 'THY']:
                            res_map = {'ADE': 'A', 'URA': 'U', 'GUA': 'G', 'CYT': 'C', 'THY': 'T'}
                            sequence += res_map[res_name]
                        else:
                            sequence += 'N'  # Unknown nucleotide

                        # Get coordinates (focusing on key atoms)
                        residue_coords = []
                        residue_atoms = []

                        for atom in residue:
                            if atom.id in ["C1'", "P", "N1", "N9"]:  # Key RNA atoms
                                residue_coords.append(atom.coord)
                                residue_atoms.append(atom.id)

                        if residue_coords:
                            coordinates.append(residue_coords)
                            atom_types.append(residue_atoms)

        # Calculate basic structural properties
        if coordinates:
            all_coords = np.array([coord for residue_coords in coordinates for coord in residue_coords])

            # Center of mass
            center_of_mass = np.mean(all_coords, axis=0)

            # Radius of gyration
            distances = np.sqrt(np.sum((all_coords - center_of_mass) ** 2, axis=1))
            radius_of_gyration = np.sqrt(np.mean(distances ** 2))

            # Bounding box
            min_coords = np.min(all_coords, axis=0)
            max_coords = np.max(all_coords, axis=0)

            results["analysis"] = {
                "sequence": sequence,
                "length": len(sequence),
                "valid_residues": residue_count,
                "coordinate_shape": [len(coordinates), len(coordinates[0]) if coordinates else 0, 3],
                "geometric_properties": {
                    "center_of_mass": center_of_mass.tolist(),
                    "radius_of_gyration": float(radius_of_gyration),
                    "bounding_box": {
                        "min": min_coords.tolist(),
                        "max": max_coords.tolist(),
                        "size": (max_coords - min_coords).tolist()
                    }
                }
            }

            # Basic secondary structure analysis (distance-based)
            secondary_structure = analyze_secondary_structure(coordinates, sequence)
            results["analysis"]["secondary_structure"] = secondary_structure

    except Exception as e:
        results["status"] = "error"
        results["error"] = str(e)

    return results


def analyze_secondary_structure(coordinates, sequence):
    """
    Simple secondary structure analysis based on distances.

    Args:
        coordinates: List of residue coordinates
        sequence: RNA sequence

    Returns:
        Dictionary with secondary structure information
    """
    if not coordinates or len(coordinates) < 2:
        return {"base_pairs": [], "stems": []}

    base_pairs = []

    # Simple distance-based base pair detection
    for i in range(len(coordinates)):
        for j in range(i + 3, len(coordinates)):  # At least 3 residues apart
            if i < len(sequence) and j < len(sequence):
                # Check if nucleotides can pair (Watson-Crick)
                nt_i = sequence[i]
                nt_j = sequence[j]

                can_pair = (
                    (nt_i == 'A' and nt_j in ['U', 'T']) or
                    (nt_i in ['U', 'T'] and nt_j == 'A') or
                    (nt_i == 'G' and nt_j == 'C') or
                    (nt_i == 'C' and nt_j == 'G')
                )

                if can_pair and coordinates[i] and coordinates[j]:
                    # Calculate distance between C1' atoms (if available)
                    coord_i = np.array(coordinates[i][0])  # First atom
                    coord_j = np.array(coordinates[j][0])  # First atom
                    distance = np.linalg.norm(coord_i - coord_j)

                    # Typical base pair distance is around 10-20 Å
                    if 8.0 <= distance <= 25.0:
                        base_pairs.append({
                            "i": i,
                            "j": j,
                            "distance": float(distance),
                            "type": f"{nt_i}-{nt_j}"
                        })

    # Identify stems (consecutive base pairs)
    stems = []
    if base_pairs:
        base_pairs.sort(key=lambda x: x["i"])
        current_stem = [base_pairs[0]]

        for bp in base_pairs[1:]:
            # Check if this base pair extends the current stem
            last_bp = current_stem[-1]
            if (bp["i"] == last_bp["i"] + 1 and bp["j"] == last_bp["j"] - 1):
                current_stem.append(bp)
            else:
                if len(current_stem) >= 2:  # At least 2 base pairs for a stem
                    stems.append(current_stem)
                current_stem = [bp]

        if len(current_stem) >= 2:
            stems.append(current_stem)

    return {
        "base_pairs": base_pairs[:20],  # Limit to first 20
        "stems": [[bp["i"] for bp in stem] for stem in stems[:10]]  # Limit to first 10 stems
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze RNA structure from PDB file")
    parser.add_argument("pdb_file", help="Path to PDB file")
    parser.add_argument("--chain", help="Specific chain to analyze")
    parser.add_argument("--output", help="Output JSON file")

    args = parser.parse_args()

    if not os.path.exists(args.pdb_file):
        print(f"Error: PDB file {args.pdb_file} not found")
        sys.exit(1)

    print(f"Analyzing RNA structure from: {args.pdb_file}")
    if args.chain:
        print(f"Focusing on chain: {args.chain}")

    start_time = time.time()
    results = analyze_pdb_structure(args.pdb_file, args.chain)
    execution_time = time.time() - start_time

    results["execution_time"] = execution_time

    if results["status"] == "success":
        analysis = results["analysis"]
        print(f"✅ Analysis completed successfully in {execution_time:.2f} seconds")
        print(f"Sequence length: {analysis.get('length', 'N/A')}")
        print(f"Valid residues: {analysis.get('valid_residues', 'N/A')}")
        if "geometric_properties" in analysis:
            print(f"Radius of gyration: {analysis['geometric_properties']['radius_of_gyration']:.2f} Å")
        if "secondary_structure" in analysis:
            print(f"Predicted base pairs: {len(analysis['secondary_structure']['base_pairs'])}")
            print(f"Stems identified: {len(analysis['secondary_structure']['stems'])}")
    else:
        print(f"❌ Analysis failed: {results.get('error', 'Unknown error')}")

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to: {args.output}")

    return results


if __name__ == "__main__":
    main()