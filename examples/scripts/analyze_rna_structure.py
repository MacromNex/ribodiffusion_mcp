#!/usr/bin/env python3
"""
Analyze RNA structure from PDB file (fast operation).

This script demonstrates basic RNA structure analysis using RiboDiffusion's
data processing pipeline. It extracts structural features and validates
the PDB file for downstream processing.

Usage:
    python analyze_rna_structure.py examples/data/sample.pdb --chain A
"""

import os
import sys
import json
import argparse
from pathlib import Path

# Add repo to Python path
repo_dir = Path(__file__).parent.parent.parent / "repo" / "RiboDiffusion"
sys.path.insert(0, str(repo_dir))

try:
    from datasets.utils import parse_pdb_direct, construct_data_single
    from Bio import PDB
    import numpy as np
    import torch
except ImportError as e:
    print(f"Error importing dependencies: {e}")
    print("Please ensure the conda environment is activated and all packages are installed.")
    sys.exit(1)


def analyze_pdb_structure(pdb_file, chain=None):
    """
    Analyze RNA structure from PDB file.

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
        # Parse PDB file
        print(f"Parsing PDB file: {pdb_file}")
        sequence, coords, mask = parse_pdb_direct(str(pdb_file))

        # Basic structure information
        num_residues = len(sequence)
        valid_residues = mask.sum() if hasattr(mask, 'sum') else len([m for m in mask if m])

        results["analysis"].update({
            "sequence": sequence,
            "num_residues": num_residues,
            "valid_residues": int(valid_residues),
            "sequence_length": len(sequence),
            "coordinate_shape": list(coords.shape) if hasattr(coords, 'shape') else str(coords),
        })

        # Calculate basic geometric properties
        if hasattr(coords, 'shape') and len(coords.shape) == 3:
            # coords should be (L, 3, 3) for [C4', C1', N1/N9] atoms
            c4_prime = coords[:, 0, :]  # Sugar atoms
            c1_prime = coords[:, 1, :]  # Base connection

            # Calculate backbone distances
            if len(c4_prime) > 1:
                distances = []
                for i in range(len(c4_prime) - 1):
                    dist = np.linalg.norm(c4_prime[i+1] - c4_prime[i])
                    distances.append(float(dist))

                results["analysis"].update({
                    "backbone_distances": {
                        "mean": float(np.mean(distances)),
                        "std": float(np.std(distances)),
                        "min": float(np.min(distances)),
                        "max": float(np.max(distances))
                    }
                })

        # Try to construct graph features
        try:
            print("Constructing graph features...")
            data = construct_data_single(sequence, coords, mask)

            results["analysis"]["graph_features"] = {
                "num_nodes": int(data.x.shape[0]) if hasattr(data.x, 'shape') else "N/A",
                "node_feature_dim": int(data.x.shape[1]) if hasattr(data.x, 'shape') else "N/A",
                "num_edges": int(data.edge_index.shape[1]) if hasattr(data.edge_index, 'shape') else "N/A",
                "edge_feature_dim": int(data.edge_attr.shape[1]) if hasattr(data.edge_attr, 'shape') else "N/A",
            }

        except Exception as e:
            results["analysis"]["graph_features"] = {"error": str(e)}

        # Validate sequence content
        valid_bases = set('AUGC')
        sequence_composition = {base: sequence.count(base) for base in valid_bases}
        invalid_bases = [base for base in sequence if base not in valid_bases]

        results["analysis"]["sequence_analysis"] = {
            "composition": sequence_composition,
            "gc_content": (sequence_composition.get('G', 0) + sequence_composition.get('C', 0)) / len(sequence) if sequence else 0,
            "invalid_bases": invalid_bases,
            "is_valid_rna": len(invalid_bases) == 0
        }

    except Exception as e:
        results["status"] = "error"
        results["error"] = str(e)

    return results


def main():
    parser = argparse.ArgumentParser(description="Analyze RNA structure from PDB file")
    parser.add_argument("pdb_file", help="Path to PDB file")
    parser.add_argument("--chain", help="Specific chain to analyze", default=None)
    parser.add_argument("--output", help="Output JSON file", default=None)
    parser.add_argument("--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()

    if not os.path.exists(args.pdb_file):
        print(f"Error: PDB file not found: {args.pdb_file}")
        sys.exit(1)

    # Analyze structure
    results = analyze_pdb_structure(args.pdb_file, args.chain)

    if args.verbose or results["status"] == "error":
        print(json.dumps(results, indent=2))
    else:
        analysis = results["analysis"]
        print(f"RNA Structure Analysis Results:")
        print(f"  Sequence: {analysis.get('sequence', 'N/A')}")
        print(f"  Residues: {analysis.get('num_residues', 'N/A')}")
        print(f"  Valid: {analysis.get('valid_residues', 'N/A')}")
        if "sequence_analysis" in analysis:
            print(f"  GC Content: {analysis['sequence_analysis']['gc_content']:.2%}")
            print(f"  Composition: {analysis['sequence_analysis']['composition']}")
        if "backbone_distances" in analysis:
            bd = analysis["backbone_distances"]
            print(f"  Backbone distances: {bd['mean']:.2f}±{bd['std']:.2f} Å")

    # Save to file if requested
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to: {args.output}")


if __name__ == "__main__":
    main()