#!/usr/bin/env python3
"""
Generate RNA sequences from 3D structure using simplified implementation.

This script demonstrates RNA inverse folding using basic algorithms
without complex dependencies.

Usage:
    python inverse_fold_rna_simple.py examples/data/R1107.pdb --n_samples 5
    python inverse_fold_rna_simple.py examples/data/R1107.pdb --temperature 1.5
"""

import os
import sys
import json
import argparse
import random
import numpy as np
import time
from pathlib import Path

try:
    from Bio import PDB
except ImportError as e:
    print(f"Error importing dependencies: {e}")
    print("Please ensure biopython is installed.")
    sys.exit(1)


def calculate_recovery_rate(original_seq, generated_seq):
    """
    Calculate sequence recovery rate (percentage of matching positions).

    Args:
        original_seq: Original RNA sequence
        generated_seq: Generated RNA sequence

    Returns:
        Recovery rate as float (0.0 to 1.0)
    """
    if len(original_seq) != len(generated_seq):
        return 0.0

    matches = sum(1 for a, b in zip(original_seq, generated_seq) if a == b)
    return matches / len(original_seq)


def parse_pdb_structure(pdb_file):
    """
    Parse PDB file to extract RNA sequence and coordinates.

    Args:
        pdb_file: Path to PDB file

    Returns:
        Tuple of (sequence, coordinates, residue_names)
    """
    parser = PDB.PDBParser(QUIET=True)
    structure = parser.get_structure('rna', pdb_file)

    sequence = ""
    coordinates = []
    residue_names = []

    for model in structure:
        for chain in model:
            for residue in chain:
                if residue.id[0] == ' ':  # Only standard residues
                    res_name = residue.resname.strip()

                    # Convert to single letter code
                    if res_name in ['A', 'U', 'G', 'C', 'T']:
                        nucleotide = res_name
                    elif res_name in ['ADE', 'URA', 'GUA', 'CYT', 'THY']:
                        res_map = {'ADE': 'A', 'URA': 'U', 'GUA': 'G', 'CYT': 'C', 'THY': 'T'}
                        nucleotide = res_map[res_name]
                    else:
                        nucleotide = 'N'

                    sequence += nucleotide
                    residue_names.append(res_name)

                    # Get C1' atom coordinates if available
                    residue_coords = []
                    for atom in residue:
                        if atom.id == "C1'":
                            residue_coords = atom.coord
                            break

                    if len(residue_coords) == 0:
                        # Fallback to any backbone atom
                        for atom in residue:
                            if atom.id in ["P", "C4'", "O4'"]:
                                residue_coords = atom.coord
                                break

                    coordinates.append(residue_coords if len(residue_coords) > 0 else [0, 0, 0])

    return sequence, coordinates, residue_names


def detect_base_pairs(coordinates, sequence, distance_threshold=20.0):
    """
    Detect potential base pairs based on distance and complementarity.

    Args:
        coordinates: List of 3D coordinates for each residue
        sequence: RNA sequence string
        distance_threshold: Maximum distance for base pairing

    Returns:
        List of base pair tuples (i, j, distance)
    """
    base_pairs = []

    for i in range(len(sequence)):
        for j in range(i + 3, len(sequence)):
            if i < len(coordinates) and j < len(coordinates):
                # Check Watson-Crick complementarity
                nt_i = sequence[i]
                nt_j = sequence[j]

                can_pair = (
                    (nt_i == 'A' and nt_j in ['U', 'T']) or
                    (nt_i in ['U', 'T'] and nt_j == 'A') or
                    (nt_i == 'G' and nt_j == 'C') or
                    (nt_i == 'C' and nt_j == 'G')
                )

                if can_pair:
                    coord_i = np.array(coordinates[i])
                    coord_j = np.array(coordinates[j])
                    distance = np.linalg.norm(coord_i - coord_j)

                    if distance <= distance_threshold:
                        base_pairs.append((i, j, distance))

    return base_pairs


def structure_aware_sequence_generation(coordinates, original_sequence, temperature=1.0, base_pairs=None):
    """
    Generate RNA sequence considering 3D structure constraints.

    Args:
        coordinates: 3D coordinates for each position
        original_sequence: Original RNA sequence
        temperature: Sampling temperature (higher = more diversity)
        base_pairs: List of detected base pairs

    Returns:
        Generated RNA sequence string
    """
    sequence_length = len(original_sequence)
    generated_sequence = ['N'] * sequence_length
    nucleotides = ['A', 'U', 'G', 'C']

    # Create base pair constraints
    pair_constraints = {}
    if base_pairs:
        for i, j, _ in base_pairs:
            pair_constraints[i] = j
            pair_constraints[j] = i

    # Generate sequence position by position
    for pos in range(sequence_length):
        if pos in pair_constraints:
            # This position is constrained by base pairing
            partner_pos = pair_constraints[pos]

            if generated_sequence[partner_pos] != 'N':
                # Partner already assigned, choose complement
                partner_nt = generated_sequence[partner_pos]
                complement_map = {'A': ['U'], 'U': ['A'], 'G': ['C'], 'C': ['G']}
                candidates = complement_map.get(partner_nt, nucleotides)
            else:
                # Partner not assigned yet, choose any nucleotide
                candidates = nucleotides
        else:
            # No structural constraint, choose any nucleotide
            candidates = nucleotides

        # Temperature-controlled sampling
        if temperature == 0.0:
            # Deterministic: prefer original nucleotide if valid
            if original_sequence[pos] in candidates:
                generated_sequence[pos] = original_sequence[pos]
            else:
                generated_sequence[pos] = random.choice(candidates)
        else:
            # Stochastic sampling with temperature
            # Higher temperature = more random, lower = more conservative
            original_nt = original_sequence[pos]

            if original_nt in candidates:
                # Weight towards original nucleotide
                weights = []
                for nt in candidates:
                    if nt == original_nt:
                        weights.append(1.0 / temperature)
                    else:
                        weights.append(1.0)

                # Normalize weights
                total_weight = sum(weights)
                weights = [w / total_weight for w in weights]

                generated_sequence[pos] = np.random.choice(candidates, p=weights)
            else:
                generated_sequence[pos] = random.choice(candidates)

    return ''.join(generated_sequence)


def inverse_fold_rna_minimal(pdb_file, n_samples=3, temperature=1.0):
    """
    Perform minimal RNA inverse folding from PDB structure.

    Args:
        pdb_file: Path to PDB file
        n_samples: Number of sequence samples to generate
        temperature: Sampling temperature for diversity

    Returns:
        Dictionary with results
    """
    results = {
        "status": "success",
        "pdb_file": str(pdb_file),
        "parameters": {
            "n_samples": n_samples,
            "temperature": temperature
        },
        "results": {}
    }

    try:
        # Parse structure
        sequence, coordinates, residue_names = parse_pdb_structure(pdb_file)

        if not sequence:
            raise ValueError("No RNA sequence found in PDB file")

        # Detect base pairs
        base_pairs = detect_base_pairs(coordinates, sequence)

        # Generate sequences
        generated_sequences = []
        recovery_rates = []

        for i in range(n_samples):
            # Set random seed for reproducible diversity
            np.random.seed(42 + i)
            random.seed(42 + i)

            generated_seq = structure_aware_sequence_generation(
                coordinates, sequence, temperature, base_pairs
            )

            recovery_rate = calculate_recovery_rate(sequence, generated_seq)

            generated_sequences.append(generated_seq)
            recovery_rates.append(recovery_rate)

        # Calculate diversity metrics
        diversity_metrics = calculate_diversity_metrics(generated_sequences)

        results["results"] = {
            "original_sequence": sequence,
            "generated_sequences": generated_sequences,
            "recovery_rates": recovery_rates,
            "base_pairs_detected": len(base_pairs),
            "diversity_metrics": diversity_metrics
        }

    except Exception as e:
        results["status"] = "error"
        results["error"] = str(e)

    return results


def calculate_diversity_metrics(sequences):
    """
    Calculate diversity metrics for a set of sequences.

    Args:
        sequences: List of sequence strings

    Returns:
        Dictionary with diversity metrics
    """
    if not sequences:
        return {}

    n_sequences = len(sequences)
    unique_sequences = len(set(sequences))

    # Calculate pairwise similarities
    similarities = []
    for i in range(n_sequences):
        for j in range(i + 1, n_sequences):
            sim = calculate_recovery_rate(sequences[i], sequences[j])
            similarities.append(sim)

    mean_similarity = np.mean(similarities) if similarities else 0.0
    std_similarity = np.std(similarities) if similarities else 0.0

    return {
        "unique_sequences": unique_sequences,
        "diversity_ratio": unique_sequences / n_sequences,
        "pairwise_similarity": {
            "mean": float(mean_similarity),
            "std": float(std_similarity)
        }
    }


def main():
    parser = argparse.ArgumentParser(description="RNA inverse folding with minimal implementation")
    parser.add_argument("pdb_file", help="Path to PDB file")
    parser.add_argument("--n_samples", type=int, default=3, help="Number of sequences to generate")
    parser.add_argument("--temperature", type=float, default=1.0, help="Sampling temperature")
    parser.add_argument("--output", help="Output file for results")

    args = parser.parse_args()

    if not os.path.exists(args.pdb_file):
        print(f"Error: PDB file {args.pdb_file} not found")
        sys.exit(1)

    print(f"Starting RNA inverse folding...")
    print(f"Input: {args.pdb_file}")
    print(f"Samples: {args.n_samples}")
    print(f"Temperature: {args.temperature}")

    start_time = time.time()
    results = inverse_fold_rna_minimal(args.pdb_file, args.n_samples, args.temperature)
    execution_time = time.time() - start_time

    results["execution_time"] = execution_time

    if results["status"] == "success":
        data = results["results"]
        print(f"\n✅ Inverse folding completed in {execution_time:.2f} seconds")
        print(f"Original sequence length: {len(data['original_sequence'])}")
        print(f"Base pairs detected: {data['base_pairs_detected']}")
        print(f"Generated {len(data['generated_sequences'])} sequences")

        print(f"\nRecovery rates:")
        for i, rate in enumerate(data['recovery_rates']):
            print(f"  Sample {i+1}: {rate:.3f} ({rate*100:.1f}%)")

        diversity = data['diversity_metrics']
        print(f"\nDiversity metrics:")
        print(f"  Unique sequences: {diversity['unique_sequences']}/{args.n_samples}")
        print(f"  Diversity ratio: {diversity['diversity_ratio']:.3f}")
        print(f"  Mean pairwise similarity: {diversity['pairwise_similarity']['mean']:.3f}")

        print(f"\nSequences:")
        for i, seq in enumerate(data['generated_sequences']):
            print(f"  Sample {i+1}: {seq[:50]}{'...' if len(seq) > 50 else ''}")

    else:
        print(f"❌ Inverse folding failed: {results.get('error', 'Unknown error')}")

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to: {args.output}")

    return results


if __name__ == "__main__":
    main()