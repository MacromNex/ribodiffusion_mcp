#!/usr/bin/env python3
"""
RNA Sequence Generation - Generate multiple RNA sequences with analysis

This script generates multiple RNA sequences based on structural constraints
and performs comprehensive analysis including diversity metrics, structural
predictions, and quality assessment.

Dependencies (minimized):
- numpy
- torch (optional)
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Core imports
import numpy as np

# Optional imports
try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logging.warning("PyTorch not available - using NumPy-only implementations")

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_default_config():
    """Get default configuration for RNA sequence generation"""
    config = {
        "generation": {
            "num_sequences": 10,
            "sequence_length": 50,
            "min_length": 10,
            "max_length": 200,
            "seed": 42
        },
        "composition": {
            "nucleotide_frequencies": {
                "A": 0.25,
                "G": 0.25,
                "C": 0.25,
                "U": 0.25
            },
            "gc_content_target": 0.5,
            "gc_tolerance": 0.1,
            "avoid_homopolymers": True,
            "max_homopolymer_length": 4
        },
        "constraints": {
            "enforce_secondary_structure": False,
            "target_structure": None,
            "structure_weight": 0.5,
            "minimum_stem_length": 4,
            "maximum_loop_length": 10
        },
        "diversity": {
            "compute_diversity": True,
            "diversity_metrics": ["hamming", "edit_distance", "gc_variance"],
            "minimum_diversity": 0.3,
            "ensure_uniqueness": True
        },
        "analysis": {
            "compute_properties": True,
            "predict_folding": False,  # Requires external tools
            "thermodynamic_analysis": False,
            "validate_sequences": True
        },
        "output": {
            "save_fasta": True,
            "save_json": True,
            "save_analysis": True,
            "include_metadata": True
        }
    }
    return config

# =============================================================================
# RNA SEQUENCE UTILITIES
# =============================================================================

# RNA nucleotide constants
NUCLEOTIDES = ['A', 'G', 'C', 'U']
NUCLEOTIDE_TO_INDEX = {'A': 0, 'G': 1, 'C': 2, 'U': 3}
INDEX_TO_NUCLEOTIDE = {0: 'A', 1: 'G', 2: 'C', 3: 'U'}

# Base pairing rules
WATSON_CRICK_PAIRS = {
    'A': 'U', 'U': 'A',
    'G': 'C', 'C': 'G'
}

WOBBLE_PAIRS = {
    'G': 'U', 'U': 'G'
}

def validate_rna_sequence(sequence):
    """Validate that a sequence contains only valid RNA nucleotides"""
    valid_chars = set(NUCLEOTIDES)
    return all(c in valid_chars for c in sequence.upper())

def calculate_gc_content(sequence):
    """Calculate GC content of RNA sequence"""
    gc_count = sequence.count('G') + sequence.count('C')
    return gc_count / len(sequence) if sequence else 0.0

def find_homopolymers(sequence, min_length=3):
    """Find homopolymer runs in sequence"""
    homopolymers = []
    current_char = None
    current_length = 0
    start_pos = 0

    for i, char in enumerate(sequence):
        if char == current_char:
            current_length += 1
        else:
            if current_length >= min_length:
                homopolymers.append({
                    'nucleotide': current_char,
                    'length': current_length,
                    'start': start_pos,
                    'end': i - 1
                })
            current_char = char
            current_length = 1
            start_pos = i

    # Check final run
    if current_length >= min_length:
        homopolymers.append({
            'nucleotide': current_char,
            'length': current_length,
            'start': start_pos,
            'end': len(sequence) - 1
        })

    return homopolymers

def calculate_sequence_properties(sequence):
    """Calculate various properties of RNA sequence"""
    length = len(sequence)
    composition = {nt: sequence.count(nt) for nt in NUCLEOTIDES}
    frequencies = {nt: count/length for nt, count in composition.items()}

    properties = {
        'length': length,
        'composition': composition,
        'frequencies': frequencies,
        'gc_content': calculate_gc_content(sequence),
        'purine_content': (composition['A'] + composition['G']) / length,
        'pyrimidine_content': (composition['C'] + composition['U']) / length,
        'homopolymers': find_homopolymers(sequence),
        'complexity': calculate_sequence_complexity(sequence)
    }

    return properties

def calculate_sequence_complexity(sequence, k=4):
    """Calculate sequence complexity using k-mer diversity"""
    if len(sequence) < k:
        return 0.0

    kmers = set()
    for i in range(len(sequence) - k + 1):
        kmer = sequence[i:i+k]
        kmers.add(kmer)

    max_possible = min(4**k, len(sequence) - k + 1)
    complexity = len(kmers) / max_possible
    return complexity

# =============================================================================
# SEQUENCE GENERATION
# =============================================================================

def generate_random_sequence(length, frequencies=None, seed=None):
    """Generate a random RNA sequence with specified nucleotide frequencies"""
    if seed is not None:
        np.random.seed(seed)

    if frequencies is None:
        frequencies = {'A': 0.25, 'G': 0.25, 'C': 0.25, 'U': 0.25}

    # Create weighted nucleotide array
    nucleotides = []
    weights = []
    for nt in NUCLEOTIDES:
        nucleotides.append(nt)
        weights.append(frequencies.get(nt, 0.25))

    # Normalize weights
    weights = np.array(weights)
    weights = weights / weights.sum()

    # Generate sequence
    sequence = np.random.choice(nucleotides, size=length, p=weights)
    return ''.join(sequence)

def generate_constrained_sequence(length, config, seed=None):
    """Generate RNA sequence with compositional constraints"""
    max_attempts = 1000
    attempt = 0

    while attempt < max_attempts:
        if seed is not None:
            sequence_seed = seed + attempt
        else:
            sequence_seed = None

        sequence = generate_random_sequence(
            length,
            config["composition"]["nucleotide_frequencies"],
            sequence_seed
        )

        # Check GC content constraint
        gc_content = calculate_gc_content(sequence)
        target_gc = config["composition"]["gc_content_target"]
        tolerance = config["composition"]["gc_tolerance"]

        if abs(gc_content - target_gc) > tolerance:
            attempt += 1
            continue

        # Check homopolymer constraint
        if config["composition"]["avoid_homopolymers"]:
            max_homo = config["composition"]["max_homopolymer_length"]
            homopolymers = find_homopolymers(sequence, max_homo + 1)
            if homopolymers:
                attempt += 1
                continue

        # All constraints satisfied
        return sequence

    # If we couldn't generate a valid sequence, return best attempt
    logging.warning(f"Could not generate sequence satisfying all constraints after {max_attempts} attempts")
    return sequence

def generate_diverse_sequences(num_sequences, length, config):
    """Generate a diverse set of RNA sequences"""
    sequences = []
    seed_base = config["generation"]["seed"]

    for i in range(num_sequences):
        attempts = 0
        max_attempts = 100

        while attempts < max_attempts:
            sequence = generate_constrained_sequence(
                length, config, seed=seed_base + i * 1000 + attempts
            )

            # Check uniqueness if required
            if config["diversity"]["ensure_uniqueness"]:
                if sequence not in sequences:
                    sequences.append(sequence)
                    break
            else:
                sequences.append(sequence)
                break

            attempts += 1

        if attempts >= max_attempts:
            logging.warning(f"Could not generate unique sequence {i+1}")
            if not config["diversity"]["ensure_uniqueness"]:
                sequences.append(sequence)

    return sequences

# =============================================================================
# DIVERSITY ANALYSIS
# =============================================================================

def hamming_distance(seq1, seq2):
    """Calculate Hamming distance between two sequences"""
    if len(seq1) != len(seq2):
        return float('inf')
    return sum(c1 != c2 for c1, c2 in zip(seq1, seq2))

def edit_distance(seq1, seq2):
    """Calculate edit distance (Levenshtein) between sequences"""
    m, n = len(seq1), len(seq2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if seq1[i-1] == seq2[j-1]:
                dp[i][j] = dp[i-1][j-1]
            else:
                dp[i][j] = 1 + min(dp[i-1][j], dp[i][j-1], dp[i-1][j-1])

    return dp[m][n]

def analyze_sequence_diversity(sequences, config):
    """Analyze diversity metrics for a set of sequences"""
    n = len(sequences)
    if n < 2:
        return {"error": "Need at least 2 sequences for diversity analysis"}

    # Calculate pairwise distances
    hamming_distances = []
    edit_distances = []

    for i in range(n):
        for j in range(i + 1, n):
            hamming_dist = hamming_distance(sequences[i], sequences[j])
            edit_dist = edit_distance(sequences[i], sequences[j])

            if hamming_dist != float('inf'):
                hamming_distances.append(hamming_dist)
            edit_distances.append(edit_dist)

    # Calculate GC content variance
    gc_contents = [calculate_gc_content(seq) for seq in sequences]
    gc_variance = np.var(gc_contents) if len(gc_contents) > 1 else 0.0

    # Sequence length statistics
    lengths = [len(seq) for seq in sequences]

    diversity_metrics = {
        "num_sequences": n,
        "hamming_distance": {
            "mean": np.mean(hamming_distances) if hamming_distances else 0,
            "std": np.std(hamming_distances) if hamming_distances else 0,
            "min": np.min(hamming_distances) if hamming_distances else 0,
            "max": np.max(hamming_distances) if hamming_distances else 0
        },
        "edit_distance": {
            "mean": np.mean(edit_distances),
            "std": np.std(edit_distances),
            "min": np.min(edit_distances),
            "max": np.max(edit_distances)
        },
        "gc_content": {
            "mean": np.mean(gc_contents),
            "std": np.std(gc_contents),
            "variance": gc_variance,
            "min": np.min(gc_contents),
            "max": np.max(gc_contents)
        },
        "sequence_lengths": {
            "mean": np.mean(lengths),
            "std": np.std(lengths),
            "min": np.min(lengths),
            "max": np.max(lengths)
        },
        "uniqueness": len(set(sequences)) / len(sequences)
    }

    return diversity_metrics

# =============================================================================
# OUTPUT FUNCTIONS
# =============================================================================

def save_sequences_fasta(sequences, output_path, prefix="seq"):
    """Save sequences to FASTA format"""
    with open(output_path, 'w') as f:
        for i, seq in enumerate(sequences):
            f.write(f">{prefix}_{i+1:03d}\n")
            f.write(f"{seq}\n")

def save_analysis_json(analysis_results, output_path):
    """Save analysis results to JSON"""
    # Convert numpy types for JSON serialization
    def convert_numpy(obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, dict):
            return {k: convert_numpy(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_numpy(v) for v in obj]
        else:
            return obj

    converted_results = convert_numpy(analysis_results)

    with open(output_path, 'w') as f:
        json.dump(converted_results, f, indent=2)

# =============================================================================
# MAIN GENERATION FUNCTION
# =============================================================================

def generate_rna_sequences(output_dir=None, config=None):
    """
    Main RNA sequence generation function

    Args:
        output_dir (str): Output directory for results
        config (dict): Configuration parameters

    Returns:
        dict: Generation results with sequences and analysis
    """
    # Setup configuration
    if config is None:
        config = get_default_config()

    num_sequences = config["generation"]["num_sequences"]
    sequence_length = config["generation"]["sequence_length"]
    if not isinstance(num_sequences, int) or not 1 <= num_sequences <= 10000:
        return {
            "error": "num_sequences must be an integer between 1 and 10000",
            "status": "failed",
        }
    if not isinstance(sequence_length, int) or not 1 <= sequence_length <= 10000:
        return {
            "error": "sequence_length must be an integer between 1 and 10000",
            "status": "failed",
        }

    # Setup output directory
    if output_dir is None:
        output_dir = f"output_rna_sequence_generation"

    os.makedirs(output_dir, exist_ok=True)

    logging.info(f"Generating RNA sequences")
    logging.info(f"Configuration: {config['generation']}")

    # Generate sequences
    try:
        sequences = generate_diverse_sequences(num_sequences, sequence_length, config)
        logging.info(f"Generated {len(sequences)} sequences")

    except Exception as e:
        logging.error(f"Error generating sequences: {e}")
        return {"error": str(e), "status": "failed"}

    # Initialize results
    results = {
        "status": "success",
        "generation_config": config["generation"],
        "composition_config": config["composition"],
        "output_dir": output_dir,
        "sequences": sequences,
        "num_sequences": len(sequences)
    }

    # Analyze sequence properties
    if config["analysis"]["compute_properties"]:
        try:
            sequence_properties = []
            for i, seq in enumerate(sequences):
                props = calculate_sequence_properties(seq)
                props["sequence_id"] = i + 1
                sequence_properties.append(props)

            results["sequence_properties"] = sequence_properties
            logging.info(f"Computed properties for all sequences")

        except Exception as e:
            logging.error(f"Error computing sequence properties: {e}")
            results["properties_error"] = str(e)

    # Analyze diversity
    if config["diversity"]["compute_diversity"]:
        try:
            diversity_analysis = analyze_sequence_diversity(sequences, config)
            results["diversity_analysis"] = diversity_analysis
            logging.info(f"Computed diversity analysis")

        except Exception as e:
            logging.error(f"Error computing diversity: {e}")
            results["diversity_error"] = str(e)

    # Save outputs
    try:
        # Save FASTA file
        if config["output"]["save_fasta"]:
            fasta_path = os.path.join(output_dir, "generated_sequences.fasta")
            save_sequences_fasta(sequences, fasta_path)
            results["fasta_file"] = fasta_path

        # Save analysis JSON
        if config["output"]["save_analysis"]:
            analysis_path = os.path.join(output_dir, "sequence_analysis.json")
            save_analysis_json(results, analysis_path)
            results["analysis_file"] = analysis_path

        # Save main results
        if config["output"]["save_json"]:
            results_path = os.path.join(output_dir, "generation_results.json")
            save_analysis_json(results, results_path)
            results["results_file"] = results_path

        logging.info(f"Results saved to: {output_dir}")

    except Exception as e:
        logging.error(f"Error saving results: {e}")
        results["save_error"] = str(e)

    return results

# =============================================================================
# COMMAND LINE INTERFACE
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="RNA Sequence Generation - Generate diverse RNA sequences with analysis"
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for results (default: auto-generated)"
    )
    parser.add_argument(
        "--num-sequences",
        type=int,
        default=10,
        help="Number of sequences to generate (default: 10)"
    )
    parser.add_argument(
        "--sequence-length",
        type=int,
        default=50,
        help="Length of each sequence (default: 50)"
    )
    parser.add_argument(
        "--gc-content",
        type=float,
        default=0.5,
        help="Target GC content (default: 0.5)"
    )
    parser.add_argument(
        "--gc-tolerance",
        type=float,
        default=0.1,
        help="GC content tolerance (default: 0.1)"
    )
    parser.add_argument(
        "--config",
        default=None,
        help="JSON configuration file (optional)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument(
        "--unique-only",
        action="store_true",
        help="Generate only unique sequences"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Setup logging
    log_level = logging.INFO if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )

    # Load or create configuration
    if args.config:
        with open(args.config, 'r') as f:
            config = json.load(f)
    else:
        config = get_default_config()

    # Update config with command line arguments
    config["generation"]["num_sequences"] = args.num_sequences
    config["generation"]["sequence_length"] = args.sequence_length
    config["generation"]["seed"] = args.seed
    config["composition"]["gc_content_target"] = args.gc_content
    config["composition"]["gc_tolerance"] = args.gc_tolerance
    config["diversity"]["ensure_uniqueness"] = args.unique_only

    # Run RNA sequence generation
    try:
        results = generate_rna_sequences(
            output_dir=args.output_dir,
            config=config
        )

        if results.get("status") == "success":
            print(f"✓ RNA sequence generation completed successfully")
            print(f"✓ Generated {results['num_sequences']} sequences")
            print(f"✓ Sequence length: {config['generation']['sequence_length']}")
            if "diversity_analysis" in results:
                diversity = results["diversity_analysis"]
                print(f"✓ Mean Hamming distance: {diversity['hamming_distance']['mean']:.1f}")
                print(f"✓ Sequence uniqueness: {diversity['uniqueness']:.2%}")
            print(f"✓ Results saved to: {results['output_dir']}")
        else:
            print(f"✗ RNA sequence generation failed: {results.get('error')}")
            sys.exit(1)

    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        print(f"✗ RNA sequence generation failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
