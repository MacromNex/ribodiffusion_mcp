#!/usr/bin/env python3
"""
Batch RNA Inverse Folding - Process multiple PDB files for sequence generation
"""

import os
import sys
import json
import argparse
import random
import logging
from pathlib import Path

from rna_inverse_folding_minimal import (
    get_default_config,
    run_rna_inverse_folding,
)

def main():
    parser = argparse.ArgumentParser(description='Batch RNA Inverse Folding')
    parser.add_argument('--input-file', action='append', required=True, help='PDB file; repeat for batches')
    parser.add_argument('--n-samples', type=int, default=1, help='Number of sequences per structure')
    parser.add_argument('--output-dir', required=True, help='Output directory for results')

    args = parser.parse_args()

    input_files = list(args.input_file)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"✓ Processing {len(input_files)} files in batch")
    print(f"✓ Input files: {input_files}")
    print(f"✓ Samples per structure: {args.n_samples}")
    print(f"✓ Output directory: {output_dir}")

    failures = [path for path in input_files if not Path(path).is_file()]
    if failures:
        print(f"Missing input files: {failures}", file=sys.stderr)
        return 1

    results = {
        "status": "completed",
        "batch_id": str(output_dir.name),
        "num_files": len(input_files),
        "n_samples": args.n_samples,
        "input_files": input_files,
        "results": []
    }

    for i, pdb_file in enumerate(input_files):
        print(f"✓ Processing file {i+1}/{len(input_files)}: {pdb_file}")

        config = get_default_config()
        config["eval"]["n_samples"] = args.n_samples
        try:
            single = run_rna_inverse_folding(
                pdb_file,
                config,
                output_dir=str(output_dir / "analyses" / Path(pdb_file).stem),
            )
        except Exception as exc:
            print(f"Failed to fold {pdb_file}: {exc}", file=sys.stderr)
            return 1
        file_result = {"file": pdb_file, **single}

        results["results"].append(file_result)

    # Save batch results
    results_file = output_dir / "batch_inverse_folding_results.json"
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)

    # Save sequences in FASTA format
    fasta_file = output_dir / "batch_sequences.fasta"
    with open(fasta_file, 'w') as f:
        for file_result in results["results"]:
            for seq in file_result["generated_sequences"]:
                f.write(f">{seq['sequence_id']}|{file_result['file']}|recovery={seq['recovery_rate']}\n")
                f.write(f"{seq['sequence']}\n")

    print(f"✓ Batch inverse folding completed")
    print(f"✓ Results saved to: {results_file}")
    print(f"✓ Sequences saved to: {fasta_file}")
    print(f"✓ Total files processed: {len(input_files)}")
    print(f"✓ Total sequences generated: {len(input_files) * args.n_samples}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
