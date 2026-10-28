#!/usr/bin/env python3
"""
RNA Inverse Folding - Generate RNA sequences that fold into given 3D structures (Minimal Version)

This is a minimal implementation of RNA inverse folding functionality without heavy dependencies.
It provides a simplified interface for PDB structure analysis and mock sequence generation.

Dependencies (minimal):
- numpy
- biopython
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

# Try to import biopython, provide fallback if not available
try:
    from Bio.PDB.PDBParser import PDBParser
    from Bio.PDB import PDBIO
    HAS_BIOPYTHON = True
except ImportError:
    HAS_BIOPYTHON = False
    print("Warning: BioPython not available. Using basic PDB parsing.")

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_default_config():
    """Get default configuration for RNA inverse folding"""
    config = {
        'device': 'cpu',
        'seed': 42,
        'data': {
            'num_posenc': 16,
            'num_rbf': 16,
            'knn_num': 30,
            'seq_centered': True
        },
        'eval': {
            'n_samples': 3,
            'sampling_steps': 50
        },
        'sde': {
            'schedule': 'VP',
            'continuous_beta_0': 0.1,
            'continuous_beta_1': 20.0
        },
        'model': {
            'ema_decay': 0.9999
        },
        'output': {
            'save_fasta': True,
            'include_recovery_rate': True,
            'verbose': True
        }
    }
    return config

def load_config(config_file):
    """Load configuration from JSON file"""
    if config_file and os.path.exists(config_file):
        with open(config_file, 'r') as f:
            user_config = json.load(f)
            config = get_default_config()
            # Update config with user settings
            for key, value in user_config.items():
                if isinstance(value, dict) and key in config:
                    config[key].update(value)
                else:
                    config[key] = value
            return config
    return get_default_config()

# =============================================================================
# RNA NUCLEOTIDE MAPPING
# =============================================================================

# RNA nucleotide mappings
NUM_TO_LETTER = ['A', 'G', 'C', 'U']
LETTER_TO_NUM = {'A': 0, 'G': 1, 'C': 2, 'U': 3}

def sequence_to_indices(sequence):
    """Convert RNA sequence to numerical indices"""
    return [LETTER_TO_NUM.get(base.upper(), 0) for base in sequence]

def indices_to_sequence(indices):
    """Convert numerical indices to RNA sequence"""
    return ''.join([NUM_TO_LETTER[int(idx)] for idx in indices])

# =============================================================================
# BASIC PDB PARSING (fallback implementation)
# =============================================================================

def parse_pdb_basic(pdb_file):
    """Basic PDB parsing without BioPython"""
    rna_atoms = []
    current_residue = None

    with open(pdb_file, 'r') as f:
        for line in f:
            if line.startswith('ATOM') or line.startswith('HETATM'):
                atom_name = line[12:16].strip()
                res_name = line[17:20].strip()
                chain_id = line[21].strip()
                res_num = int(line[22:26].strip())
                x = float(line[30:38].strip())
                y = float(line[38:46].strip())
                z = float(line[46:54].strip())

                # Focus on RNA residues
                if res_name in ['A', 'G', 'C', 'U', 'DA', 'DG', 'DC', 'DT']:
                    # Convert DNA to RNA
                    if res_name.startswith('D'):
                        res_name = res_name[1:]
                        if res_name == 'T':
                            res_name = 'U'

                    if res_name in LETTER_TO_NUM:
                        rna_atoms.append({
                            'atom_name': atom_name,
                            'res_name': res_name,
                            'res_num': res_num,
                            'chain_id': chain_id,
                            'coords': [x, y, z]
                        })

    return rna_atoms

def extract_backbone_coordinates(pdb_file):
    """Extract RNA backbone coordinates from PDB file"""
    if HAS_BIOPYTHON:
        return extract_backbone_biopython(pdb_file)
    else:
        return extract_backbone_basic(pdb_file)

def extract_backbone_basic(pdb_file):
    """Extract backbone using basic parsing"""
    atoms = parse_pdb_basic(pdb_file)

    # Group by residue
    residues = {}
    for atom in atoms:
        res_key = (atom['chain_id'], atom['res_num'])
        if res_key not in residues:
            residues[res_key] = {'res_name': atom['res_name'], 'atoms': {}}
        residues[res_key]['atoms'][atom['atom_name']] = atom['coords']

    # Extract backbone coordinates
    sequence = []
    coordinates = []

    for (chain_id, res_num), res_data in sorted(residues.items()):
        res_name = res_data['res_name']
        atoms = res_data['atoms']

        # Try to get key backbone atoms
        backbone_coords = []

        # C4' (sugar backbone)
        if "C4'" in atoms:
            backbone_coords.append(atoms["C4'"])
        elif "C4*" in atoms:  # Alternative naming
            backbone_coords.append(atoms["C4*"])
        else:
            backbone_coords.append([0.0, 0.0, 0.0])  # placeholder

        # C1' (sugar backbone)
        if "C1'" in atoms:
            backbone_coords.append(atoms["C1'"])
        elif "C1*" in atoms:
            backbone_coords.append(atoms["C1*"])
        else:
            backbone_coords.append([0.0, 0.0, 0.0])

        # Glycosidic atom (N9 for purines, N1 for pyrimidines)
        if res_name in ['A', 'G'] and "N9" in atoms:
            backbone_coords.append(atoms["N9"])
        elif res_name in ['C', 'U'] and "N1" in atoms:
            backbone_coords.append(atoms["N1"])
        else:
            backbone_coords.append([0.0, 0.0, 0.0])

        if len(backbone_coords) == 3:
            sequence.append(res_name)
            coordinates.append(backbone_coords)

    return sequence, np.array(coordinates)

def extract_backbone_biopython(pdb_file):
    """Extract backbone using BioPython"""
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure('rna', pdb_file)

    sequence = []
    coordinates = []

    for model in structure:
        for chain in model:
            for residue in chain:
                res_name = residue.get_resname().strip()

                # Convert DNA to RNA
                if res_name.startswith('D'):
                    res_name = res_name[1:]
                    if res_name == 'T':
                        res_name = 'U'

                if res_name in LETTER_TO_NUM:
                    # Get backbone atoms
                    backbone_coords = []

                    # C4' (sugar backbone)
                    if "C4'" in residue:
                        backbone_coords.append(residue["C4'"].get_coord())
                    else:
                        backbone_coords.append([0.0, 0.0, 0.0])

                    # C1' (sugar backbone)
                    if "C1'" in residue:
                        backbone_coords.append(residue["C1'"].get_coord())
                    else:
                        backbone_coords.append([0.0, 0.0, 0.0])

                    # Glycosidic atom
                    if res_name in ['A', 'G'] and "N9" in residue:
                        backbone_coords.append(residue["N9"].get_coord())
                    elif res_name in ['C', 'U'] and "N1" in residue:
                        backbone_coords.append(residue["N1"].get_coord())
                    else:
                        backbone_coords.append([0.0, 0.0, 0.0])

                    if len(backbone_coords) == 3:
                        sequence.append(res_name)
                        coordinates.append(backbone_coords)

    return sequence, np.array(coordinates)

# =============================================================================
# GEOMETRIC FEATURES (simplified)
# =============================================================================

def compute_distances(coordinates):
    """Compute pairwise distances"""
    n = len(coordinates)
    distances = np.zeros((n, n))

    for i in range(n):
        for j in range(i+1, n):
            # Use C4' coordinates for distance calculation
            dist = np.linalg.norm(coordinates[i][0] - coordinates[j][0])
            distances[i, j] = dist
            distances[j, i] = dist

    return distances

def get_knn_neighbors(distances, k=10):
    """Get k-nearest neighbors based on distances"""
    n = len(distances)
    neighbors = []

    for i in range(n):
        # Get indices of k nearest neighbors (excluding self)
        indices = np.argsort(distances[i])
        knn_indices = [idx for idx in indices[:k+1] if idx != i][:k]
        neighbors.append(knn_indices)

    return neighbors

# =============================================================================
# MOCK DIFFUSION SAMPLING
# =============================================================================

def mock_diffusion_sample(structure_data, config, temperature=1.0):
    """Deterministic heuristic sampler; explicitly not a trained model."""
    sequence_length = len(structure_data['sequence'])
    n_samples = config['eval']['n_samples']
    if temperature <= 0:
        raise ValueError("temperature must be greater than zero")

    samples = []
    rng = np.random.default_rng(config['seed'])

    for _ in range(n_samples):
        # Temperature changes concentration without claiming model inference.
        probabilities = np.exp(np.array([0.0, 1.0 / temperature, 2.0 / temperature, 3.0 / temperature]))
        probabilities /= probabilities.sum()
        random_indices = rng.choice(4, size=sequence_length, p=probabilities)
        samples.append(random_indices)

    return samples

# =============================================================================
# OUTPUT FUNCTIONS
# =============================================================================

def save_to_fasta(sequences, original_sequence, pdb_id, output_dir):
    """Save generated sequences to FASTA format"""
    os.makedirs(output_dir, exist_ok=True)

    for i, seq_indices in enumerate(sequences):
        sequence = indices_to_sequence(seq_indices)
        fasta_file = os.path.join(output_dir, f"{pdb_id}_{i}.fasta")

        with open(fasta_file, 'w') as f:
            f.write(f">{pdb_id}_generated_{i}\n")
            f.write(f"{sequence}\n")

        print(f"Saved generated sequence to: {fasta_file}")

    # Also save original sequence for comparison
    original_fasta = os.path.join(output_dir, f"{pdb_id}_original.fasta")
    with open(original_fasta, 'w') as f:
        f.write(f">{pdb_id}_original\n")
        f.write(f"{''.join(original_sequence)}\n")

    print(f"Saved original sequence to: {original_fasta}")

def compute_recovery_rate(generated_sequences, original_sequence):
    """Compute sequence recovery rate"""
    original_indices = sequence_to_indices(original_sequence)

    recovery_rates = []
    for seq_indices in generated_sequences:
        if len(seq_indices) == len(original_indices):
            matches = sum(1 for a, b in zip(seq_indices, original_indices) if a == b)
            recovery_rate = matches / len(original_indices)
            recovery_rates.append(recovery_rate)
        else:
            recovery_rates.append(0.0)

    return recovery_rates

# =============================================================================
# MAIN RNA INVERSE FOLDING FUNCTION
# =============================================================================

def run_rna_inverse_folding(pdb_file, config, output_dir=None, temperature=1.0):
    """
    Main function to run RNA inverse folding on a PDB file

    Args:
        pdb_file: Path to PDB file containing RNA structure
        config: Configuration dictionary
        output_dir: Output directory for results

    Returns:
        Dictionary with results including sequences and recovery rates
    """
    if not os.path.exists(pdb_file):
        raise FileNotFoundError(f"PDB file not found: {pdb_file}")

    # Extract PDB ID
    pdb_id = os.path.basename(pdb_file).replace('.pdb', '')

    # Set up output directory
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(pdb_file), 'rna_inverse_folding_results')

    print(f"Processing PDB file: {pdb_file}")
    print(f"PDB ID: {pdb_id}")

    # Parse PDB structure
    print("Extracting backbone coordinates...")
    sequence, coordinates = extract_backbone_coordinates(pdb_file)

    if len(sequence) == 0:
        raise ValueError("No RNA residues found in PDB file")

    print(f"Found {len(sequence)} RNA residues")
    print(f"Original sequence: {''.join(sequence)}")

    # Compute geometric features
    print("Computing geometric features...")
    distances = compute_distances(coordinates)
    neighbors = get_knn_neighbors(distances, k=min(config['data']['knn_num'], len(sequence)-1))

    # Prepare structure data
    structure_data = {
        'sequence': sequence,
        'coordinates': coordinates,
        'distances': distances,
        'neighbors': neighbors
    }

    # Generate sequences using mock diffusion sampling
    print("Generating RNA sequences...")
    generated_samples = mock_diffusion_sample(
        structure_data, config, temperature=temperature
    )

    # Compute recovery rates
    recovery_rates = compute_recovery_rate(generated_samples, sequence)
    avg_recovery_rate = np.mean(recovery_rates)

    print(f"Generated {len(generated_samples)} sequences")
    print(f"Average recovery rate: {avg_recovery_rate:.4f}")

    # Save results
    if config['output']['save_fasta']:
        fasta_dir = os.path.join(output_dir, 'fasta')
        save_to_fasta(generated_samples, sequence, pdb_id, fasta_dir)

    # Prepare results
    results = {
        'pdb_id': pdb_id,
        'original_sequence': ''.join(sequence),
        'generated_sequences': [indices_to_sequence(seq) for seq in generated_samples],
        'recovery_rates': recovery_rates,
        'average_recovery_rate': avg_recovery_rate,
        'generation_mode': 'heuristic_mock',
        'temperature': temperature,
        'structure_stats': {
            'num_residues': len(sequence),
            'avg_distance': np.mean(distances[distances > 0]),
            'max_distance': np.max(distances)
        },
        'config_used': config
    }

    # Save results to JSON
    results_file = os.path.join(output_dir, f"{pdb_id}_results.json")
    os.makedirs(output_dir, exist_ok=True)
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to: {results_file}")

    return results

# =============================================================================
# COMMAND LINE INTERFACE
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description='RNA Inverse Folding - Generate RNA sequences for 3D structures')
    parser.add_argument('pdb_file', help='Input PDB file with RNA structure')
    parser.add_argument('--config', '-c', help='Configuration file (JSON)')
    parser.add_argument('--output-dir', '-o', help='Output directory')
    parser.add_argument('--n-samples', '-n', type=int, help='Number of sequences to generate')
    parser.add_argument('--seed', type=int, help='Random seed')
    parser.add_argument('--temperature', type=float, default=1.0, help='Heuristic sampling temperature')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    args = parser.parse_args()

    # Set up logging
    if args.verbose:
        logging.basicConfig(level=logging.INFO)

    # Load configuration
    config = load_config(args.config)

    # Override config with command line arguments
    if args.n_samples:
        config['eval']['n_samples'] = args.n_samples
    if args.seed:
        config['seed'] = args.seed

    try:
        # Run RNA inverse folding
        results = run_rna_inverse_folding(
            args.pdb_file, config, args.output_dir, temperature=args.temperature
        )

        print("\n" + "="*60)
        print("RNA INVERSE FOLDING COMPLETED")
        print("="*60)
        print(f"PDB ID: {results['pdb_id']}")
        print(f"Original sequence: {results['original_sequence']}")
        print(f"Generated {len(results['generated_sequences'])} sequences")
        print(f"Average recovery rate: {results['average_recovery_rate']:.4f}")
        print(f"Structure has {results['structure_stats']['num_residues']} residues")

        if args.verbose:
            for i, seq in enumerate(results['generated_sequences']):
                print(f"Generated {i+1}: {seq} (recovery: {results['recovery_rates'][i]:.4f})")

        return 0

    except Exception as e:
        print(f"Error: {str(e)}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == '__main__':
    exit(main())
