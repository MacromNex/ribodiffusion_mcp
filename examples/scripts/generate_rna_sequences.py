#!/usr/bin/env python3
"""
Generate multiple RNA sequences with analysis (fast operation).

This script generates RNA sequences of specified lengths and analyzes their
diversity metrics. Useful for testing and creating synthetic datasets.

Usage:
    python generate_rna_sequences.py --num_sequences 10 --length 100
    python generate_rna_sequences.py --length 50 --gc_content 0.5
"""

import argparse
import json
import random
import numpy as np
from collections import Counter
from pathlib import Path


def generate_random_rna_sequence(length, gc_content=None, nucleotide_frequencies=None):
    """
    Generate a random RNA sequence with specified properties.

    Args:
        length: Desired sequence length
        gc_content: Target GC content (0.0-1.0), None for random
        nucleotide_frequencies: Dict with custom frequencies for A,U,G,C

    Returns:
        Generated RNA sequence string
    """
    bases = ['A', 'U', 'G', 'C']

    if nucleotide_frequencies:
        # Use custom frequencies
        total_freq = sum(nucleotide_frequencies.values())
        weights = [nucleotide_frequencies.get(base, 0) / total_freq for base in bases]
    elif gc_content is not None:
        # Calculate weights for desired GC content
        gc_weight = gc_content / 2  # Split equally between G and C
        au_weight = (1 - gc_content) / 2  # Split equally between A and U
        weights = [au_weight, au_weight, gc_weight, gc_weight]  # A, U, G, C
    else:
        # Equal weights
        weights = [0.25, 0.25, 0.25, 0.25]

    # Generate sequence
    sequence = ''.join(np.random.choice(bases, size=length, p=weights))
    return sequence


def analyze_sequence(sequence):
    """
    Analyze RNA sequence composition and properties.

    Args:
        sequence: RNA sequence string

    Returns:
        Dictionary with analysis results
    """
    composition = Counter(sequence)
    length = len(sequence)

    analysis = {
        "length": length,
        "composition": dict(composition),
        "frequencies": {base: count / length for base, count in composition.items()},
        "gc_content": (composition.get('G', 0) + composition.get('C', 0)) / length,
        "purine_content": (composition.get('A', 0) + composition.get('G', 0)) / length,  # A, G
        "pyrimidine_content": (composition.get('U', 0) + composition.get('C', 0)) / length,  # U, C
    }

    return analysis


def calculate_diversity_metrics(sequences):
    """
    Calculate diversity metrics for a set of sequences.

    Args:
        sequences: List of RNA sequence strings

    Returns:
        Dictionary with diversity metrics
    """
    if not sequences:
        return {"error": "No sequences provided"}

    n_sequences = len(sequences)
    if n_sequences == 1:
        return {
            "num_sequences": 1,
            "unique_sequences": 1,
            "diversity_ratio": 1.0,
            "pairwise_similarity": {"mean": 1.0, "std": 0.0}
        }

    # Count unique sequences
    unique_sequences = len(set(sequences))
    diversity_ratio = unique_sequences / n_sequences

    # Calculate pairwise similarities (Hamming distance based)
    similarities = []
    for i in range(n_sequences):
        for j in range(i + 1, n_sequences):
            seq1, seq2 = sequences[i], sequences[j]
            if len(seq1) == len(seq2):
                matches = sum(a == b for a, b in zip(seq1, seq2))
                similarity = matches / len(seq1)
                similarities.append(similarity)

    diversity_metrics = {
        "num_sequences": n_sequences,
        "unique_sequences": unique_sequences,
        "diversity_ratio": diversity_ratio,
        "pairwise_similarity": {
            "mean": np.mean(similarities) if similarities else 0.0,
            "std": np.std(similarities) if similarities else 0.0,
            "min": np.min(similarities) if similarities else 0.0,
            "max": np.max(similarities) if similarities else 1.0,
        }
    }

    return diversity_metrics


def generate_rna_sequences(num_sequences=10, sequence_length=50, gc_content=None,
                         nucleotide_frequencies=None, output_file=None):
    """
    Generate multiple RNA sequences with comprehensive analysis.

    Args:
        num_sequences: Number of sequences to generate
        sequence_length: Length of each sequence
        gc_content: Target GC content (None for random)
        nucleotide_frequencies: Custom nucleotide frequencies
        output_file: Optional path to save results

    Returns:
        Dictionary with generated sequences and analysis
    """
    # Set random seed for reproducibility
    random.seed(42)
    np.random.seed(42)

    print(f"Generating {num_sequences} RNA sequences of length {sequence_length}...")

    # Generate sequences
    sequences = []
    individual_analyses = []

    for i in range(num_sequences):
        sequence = generate_random_rna_sequence(
            sequence_length,
            gc_content=gc_content,
            nucleotide_frequencies=nucleotide_frequencies
        )
        sequences.append(sequence)

        # Analyze each sequence
        analysis = analyze_sequence(sequence)
        individual_analyses.append(analysis)

    # Calculate overall diversity metrics
    diversity_metrics = calculate_diversity_metrics(sequences)

    # Aggregate statistics
    all_gc_contents = [analysis["gc_content"] for analysis in individual_analyses]
    aggregate_stats = {
        "gc_content": {
            "mean": np.mean(all_gc_contents),
            "std": np.std(all_gc_contents),
            "min": np.min(all_gc_contents),
            "max": np.max(all_gc_contents),
        }
    }

    # Combine results
    results = {
        "status": "success",
        "parameters": {
            "num_sequences": num_sequences,
            "sequence_length": sequence_length,
            "target_gc_content": gc_content,
            "nucleotide_frequencies": nucleotide_frequencies,
        },
        "sequences": sequences,
        "individual_analyses": individual_analyses,
        "diversity_metrics": diversity_metrics,
        "aggregate_statistics": aggregate_stats,
        "metadata": {
            "total_nucleotides": num_sequences * sequence_length,
            "generation_method": "random_sampling"
        }
    }

    # Save to file if requested
    if output_file:
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to: {output_file}")

        # Also save as FASTA
        fasta_file = output_file.replace('.json', '.fasta')
        with open(fasta_file, 'w') as f:
            for i, seq in enumerate(sequences):
                f.write(f">generated_sequence_{i+1}\n{seq}\n")
        print(f"Sequences saved to: {fasta_file}")

    return results


def main():
    parser = argparse.ArgumentParser(description="Generate RNA sequences with analysis")
    parser.add_argument("--num_sequences", type=int, default=10,
                       help="Number of sequences to generate (default: 10)")
    parser.add_argument("--length", type=int, default=50,
                       help="Length of each sequence (default: 50)")
    parser.add_argument("--gc_content", type=float, default=None,
                       help="Target GC content (0.0-1.0, default: random)")
    parser.add_argument("--output", help="Output file prefix for results")
    parser.add_argument("--frequencies", help="Custom nucleotide frequencies as JSON")

    args = parser.parse_args()

    # Parse custom frequencies if provided
    nucleotide_frequencies = None
    if args.frequencies:
        try:
            nucleotide_frequencies = json.loads(args.frequencies)
        except json.JSONDecodeError:
            print("Error: Invalid JSON format for frequencies")
            return

    # Validate GC content
    if args.gc_content is not None and not (0.0 <= args.gc_content <= 1.0):
        print("Error: GC content must be between 0.0 and 1.0")
        return

    # Generate sequences
    output_file = args.output + ".json" if args.output else None

    results = generate_rna_sequences(
        num_sequences=args.num_sequences,
        sequence_length=args.length,
        gc_content=args.gc_content,
        nucleotide_frequencies=nucleotide_frequencies,
        output_file=output_file
    )

    # Print summary
    print("\nGeneration Results:")
    print(f"  Generated {results['parameters']['num_sequences']} sequences")
    print(f"  Sequence length: {results['parameters']['sequence_length']}")
    print(f"  Unique sequences: {results['diversity_metrics']['unique_sequences']}")
    print(f"  Diversity ratio: {results['diversity_metrics']['diversity_ratio']:.2%}")

    agg_stats = results['aggregate_statistics']
    print(f"  GC content: {agg_stats['gc_content']['mean']:.2%} ± {agg_stats['gc_content']['std']:.2%}")

    div_metrics = results['diversity_metrics']['pairwise_similarity']
    print(f"  Pairwise similarity: {div_metrics['mean']:.3f} ± {div_metrics['std']:.3f}")

    # Show first few sequences
    print(f"\nFirst 3 sequences:")
    for i, seq in enumerate(results['sequences'][:3]):
        analysis = results['individual_analyses'][i]
        print(f"  {i+1}: {seq[:30]}{'...' if len(seq) > 30 else ''} (GC: {analysis['gc_content']:.2%})")


if __name__ == "__main__":
    main()