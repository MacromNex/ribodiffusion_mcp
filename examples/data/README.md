# RiboDiffusion Example Data

This directory contains example data and configuration files for testing RiboDiffusion MCP tools.

## Files

### Structure Data
- `R1107.pdb` - Example RNA 3D structure (69 residues) from the original RiboDiffusion repository
- `inference_ribodiffusion.py` - Configuration file for RiboDiffusion inference settings

### Example Results
- `rna_inverse_folding_results/` - Directory containing example output from RiboDiffusion:
  - `R1107_results.json` - Complete results with recovery rates and statistics
  - `fasta/R1107_original.fasta` - Original sequence extracted from PDB
  - `fasta/R1107_0.fasta` - First generated sequence variant
  - `fasta/R1107_1.fasta` - Second generated sequence variant

## Usage Examples

### Analyze RNA Structure
```bash
python scripts/rna_structure_analysis.py examples/data/R1107.pdb
python scripts/rna_structure_analysis.py examples/data/R1107.pdb --output-dir analysis_results
```

### Generate Random RNA Sequences
```bash
python scripts/rna_sequence_generation.py --num-sequences 5 --sequence-length 69
python scripts/rna_sequence_generation.py --num-sequences 10 --sequence-length 100 --gc-content 0.5 --output-dir generated_seqs
```

### Minimal Inverse Folding
```bash
python scripts/inverse_fold_rna_minimal.py examples/data/R1107.pdb
python scripts/rna_inverse_folding_minimal.py examples/data/R1107.pdb --n-samples 5 --temperature 1.2
```

## Data Description

### R1107.pdb
- **Source**: Protein Data Bank (PDB ID: 1107)
- **Type**: RNA 3D structure
- **Length**: 69 nucleotides
- **Resolution**: X-ray crystallography data
- **Usage**: Standard test case for RNA inverse folding algorithms

### Configuration Parameters
The `inference_ribodiffusion.py` file contains key parameters:
- Model architecture: GVPTransCond (Graph Vector Propagation + Transformer)
- Sampling: Ancestral sampling with 200 steps
- Features: K-NN graph construction (k=10), RBF edge features
- Device: Configurable CUDA/CPU support

## Expected Results

The minimal inverse-folding tool is a heuristic mock, not trained-model inference.
It should be used only to exercise the MCP and output pipeline.

The stored `rna_inverse_folding_results/` files were also produced by the
heuristic path and are not an official-model oracle. Real-model results require
an external official checkpoint.
