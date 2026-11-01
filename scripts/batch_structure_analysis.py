#!/usr/bin/env python3
"""
Batch RNA Structure Analysis - Process multiple PDB files
"""

import os
import sys
import argparse
import logging
from pathlib import Path

from rna_structure_analysis import analyze_rna_structure
from rna_utils import save_json_results

def main():
    parser = argparse.ArgumentParser(description='Batch RNA Structure Analysis')
    parser.add_argument('--input-file', action='append', required=True, help='PDB file to analyze; repeat for batches')
    parser.add_argument('--output-dir', required=True, help='Output directory for results')

    args = parser.parse_args()

    input_files = list(args.input_file)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"✓ Processing {len(input_files)} files in batch")
    print(f"✓ Input files: {input_files}")
    print(f"✓ Output directory: {output_dir}")

    failures = [path for path in input_files if not Path(path).is_file()]
    if failures:
        print(f"Missing input files: {failures}", file=sys.stderr)
        return 1

    results = {
        "status": "completed",
        "batch_id": str(output_dir.name),
        "num_files": len(input_files),
        "input_files": input_files,
        "results": []
    }

    for i, pdb_file in enumerate(input_files):
        print(f"✓ Processing file {i+1}/{len(input_files)}: {pdb_file}")

        analysis_dir = output_dir / "analyses" / Path(pdb_file).stem
        try:
            analysis = analyze_rna_structure(
                pdb_file=pdb_file,
                output_dir=str(analysis_dir),
                compute_contacts=True,
                compute_secondary_structure=False,
            )
        except Exception as exc:
            print(f"Failed to analyze {pdb_file}: {exc}", file=sys.stderr)
            return 1
        if analysis.get("status") != "success":
            print(f"Failed to analyze {pdb_file}: {analysis.get('error')}", file=sys.stderr)
            return 1
        file_result = {"file": pdb_file, **analysis}
        results["results"].append(file_result)

    # Save batch results
    results_file = output_dir / "batch_results.json"
    temporary_results_file = output_dir / f".{results_file.name}.tmp"
    try:
        save_json_results(results, str(temporary_results_file))
        os.replace(temporary_results_file, results_file)
    finally:
        temporary_results_file.unlink(missing_ok=True)

    print(f"✓ Batch analysis completed")
    print(f"✓ Results saved to: {results_file}")
    print(f"✓ Total files processed: {len(input_files)}")
    print(f"✓ Output directory: {output_dir}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
