#!/usr/bin/env python3
"""
RNA Utils - Shared utilities for RNA analysis scripts

This module provides common functionality used across RNA analysis scripts,
including nucleotide mappings, configuration loading, and basic sequence operations.
"""

import os
import json
import numpy as np

# =============================================================================
# RNA NUCLEOTIDE MAPPINGS
# =============================================================================

# Standard RNA nucleotide mappings
NUM_TO_LETTER = ['A', 'G', 'C', 'U']
LETTER_TO_NUM = {'A': 0, 'G': 1, 'C': 2, 'U': 3}

def sequence_to_indices(sequence):
    """Convert RNA sequence string to numerical indices"""
    return [LETTER_TO_NUM.get(base.upper(), 0) for base in sequence]

def indices_to_sequence(indices):
    """Convert numerical indices to RNA sequence string"""
    return ''.join([NUM_TO_LETTER[int(idx)] for idx in indices])

def validate_rna_sequence(sequence):
    """Validate that sequence contains only valid RNA nucleotides"""
    valid_bases = set('AGCU')
    sequence_upper = sequence.upper()
    invalid_bases = set(sequence_upper) - valid_bases

    if invalid_bases:
        return False, f"Invalid nucleotides found: {invalid_bases}"

    return True, "Valid RNA sequence"

# =============================================================================
# SEQUENCE ANALYSIS UTILITIES
# =============================================================================

def compute_gc_content(sequence):
    """Compute GC content of RNA sequence"""
    sequence_upper = sequence.upper()
    gc_count = sequence_upper.count('G') + sequence_upper.count('C')
    return gc_count / len(sequence) if len(sequence) > 0 else 0.0

def compute_nucleotide_frequencies(sequence):
    """Compute frequency of each nucleotide in sequence"""
    sequence_upper = sequence.upper()
    length = len(sequence)

    if length == 0:
        return {'A': 0.0, 'G': 0.0, 'C': 0.0, 'U': 0.0}

    frequencies = {
        'A': sequence_upper.count('A') / length,
        'G': sequence_upper.count('G') / length,
        'C': sequence_upper.count('C') / length,
        'U': sequence_upper.count('U') / length
    }

    return frequencies

def compute_sequence_complexity(sequence):
    """Compute sequence complexity metrics"""
    if len(sequence) == 0:
        return {'entropy': 0.0, 'max_homopolymer': 0}

    # Shannon entropy
    freqs = list(compute_nucleotide_frequencies(sequence).values())
    entropy = -sum(f * np.log2(f) for f in freqs if f > 0)

    # Maximum homopolymer length
    max_homo = 1
    current_homo = 1

    for i in range(1, len(sequence)):
        if sequence[i].upper() == sequence[i-1].upper():
            current_homo += 1
            max_homo = max(max_homo, current_homo)
        else:
            current_homo = 1

    return {
        'entropy': entropy,
        'max_homopolymer': max_homo
    }

# =============================================================================
# CONFIGURATION UTILITIES
# =============================================================================

def load_json_config(config_file, default_config=None):
    """
    Load configuration from JSON file with fallback to default

    Args:
        config_file: Path to JSON configuration file
        default_config: Default configuration dictionary

    Returns:
        Configuration dictionary
    """
    if default_config is None:
        default_config = {}

    if not config_file or not os.path.exists(config_file):
        return default_config

    try:
        with open(config_file, 'r') as f:
            user_config = json.load(f)

        # Deep merge with default config
        merged_config = default_config.copy()
        for key, value in user_config.items():
            if isinstance(value, dict) and key in merged_config and isinstance(merged_config[key], dict):
                merged_config[key].update(value)
            else:
                merged_config[key] = value

        return merged_config

    except (json.JSONDecodeError, IOError) as e:
        print(f"Warning: Could not load config file {config_file}: {e}")
        return default_config

def save_json_results(results, output_path, indent=2):
    """
    Save results dictionary to JSON file with proper formatting

    Args:
        results: Dictionary to save
        output_path: Output file path
        indent: JSON indentation level
    """
    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Convert numpy arrays to lists for JSON serialization
    def convert_for_json(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, dict):
            return {k: convert_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [convert_for_json(item) for item in obj]
        else:
            return obj

    json_compatible = convert_for_json(results)

    with open(output_path, 'w') as f:
        json.dump(json_compatible, f, indent=indent)

# =============================================================================
# FILE I/O UTILITIES
# =============================================================================

def ensure_output_dir(output_dir, prefix="output"):
    """
    Ensure output directory exists, create with default name if not provided

    Args:
        output_dir: Desired output directory or None
        prefix: Prefix for auto-generated directory name

    Returns:
        Path to output directory
    """
    if output_dir is None:
        # Generate automatic directory name with timestamp
        import time
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        output_dir = f"{prefix}_{timestamp}"

    os.makedirs(output_dir, exist_ok=True)
    return output_dir

def save_fasta_sequences(sequences, sequence_ids, output_path):
    """
    Save sequences to FASTA format

    Args:
        sequences: List of sequence strings
        sequence_ids: List of sequence identifiers
        output_path: Output FASTA file path
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w') as f:
        for seq_id, sequence in zip(sequence_ids, sequences):
            f.write(f">{seq_id}\n")
            f.write(f"{sequence}\n")

# =============================================================================
# DISTANCE AND GEOMETRY UTILITIES
# =============================================================================

def compute_pairwise_distances(coordinates):
    """
    Compute pairwise distances between coordinate sets

    Args:
        coordinates: Array of shape (N, 3) containing 3D coordinates

    Returns:
        Distance matrix of shape (N, N)
    """
    coordinates = np.array(coordinates)
    n = len(coordinates)
    distances = np.zeros((n, n))

    for i in range(n):
        for j in range(i+1, n):
            dist = np.linalg.norm(coordinates[i] - coordinates[j])
            distances[i, j] = dist
            distances[j, i] = dist

    return distances

def find_contacts(distances, threshold=4.5):
    """
    Find contacts based on distance threshold

    Args:
        distances: Distance matrix
        threshold: Distance threshold for contacts

    Returns:
        List of contact pairs (i, j, distance)
    """
    contacts = []
    n = len(distances)

    for i in range(n):
        for j in range(i+1, n):
            if distances[i, j] <= threshold:
                contacts.append((i, j, distances[i, j]))

    return contacts

# =============================================================================
# LOGGING UTILITIES
# =============================================================================

def setup_logging(verbose=False, log_file=None):
    """
    Set up logging configuration

    Args:
        verbose: Enable verbose logging
        log_file: Optional log file path

    Returns:
        Logger instance
    """
    import logging

    level = logging.INFO if verbose else logging.WARNING

    handlers = [logging.StreamHandler()]
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        handlers.append(logging.FileHandler(log_file))

    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=handlers
    )

    return logging.getLogger(__name__)

# =============================================================================
# VERSION AND METADATA
# =============================================================================

__version__ = "1.0.0"
__author__ = "RNA Analysis Pipeline"
__description__ = "Shared utilities for RNA sequence and structure analysis"

def get_library_info():
    """Get information about the RNA utils library"""
    return {
        'name': 'rna_utils',
        'version': __version__,
        'author': __author__,
        'description': __description__,
        'functions': [
            'sequence_to_indices', 'indices_to_sequence', 'validate_rna_sequence',
            'compute_gc_content', 'compute_nucleotide_frequencies', 'compute_sequence_complexity',
            'load_json_config', 'save_json_results', 'ensure_output_dir', 'save_fasta_sequences',
            'compute_pairwise_distances', 'find_contacts', 'setup_logging'
        ],
        'constants': ['NUM_TO_LETTER', 'LETTER_TO_NUM']
    }

if __name__ == '__main__':
    # Demo functionality when run directly
    print("RNA Utils Library")
    print("=" * 50)

    info = get_library_info()
    for key, value in info.items():
        print(f"{key}: {value}")

    print("\nTesting basic functionality:")

    # Test sequence conversion
    test_seq = "AUGCUGAU"
    indices = sequence_to_indices(test_seq)
    converted_back = indices_to_sequence(indices)
    print(f"Original: {test_seq}")
    print(f"Indices: {indices}")
    print(f"Converted back: {converted_back}")

    # Test sequence analysis
    gc_content = compute_gc_content(test_seq)
    frequencies = compute_nucleotide_frequencies(test_seq)
    complexity = compute_sequence_complexity(test_seq)

    print(f"GC content: {gc_content:.2f}")
    print(f"Frequencies: {frequencies}")
    print(f"Complexity: {complexity}")