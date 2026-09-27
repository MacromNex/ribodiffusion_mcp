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
python scripts/analyze_rna_structure.py examples/data/R1107.pdb
python scripts/analyze_rna_structure.py examples/data/R1107.pdb --output analysis_results.json
```

### Generate Random RNA Sequences
```bash
python scripts/generate_rna_sequences.py --num_sequences 5 --length 69
python scripts/generate_rna_sequences.py --length 100 --gc_content 0.5 --output generated_seqs
```

### Minimal Inverse Folding
```bash
python scripts/inverse_fold_rna_minimal.py examples/data/R1107.pdb
python scripts/inverse_fold_rna_minimal.py examples/data/R1107.pdb --n_samples 5 --temperature 1.2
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

When running the minimal inverse folding script on R1107.pdb, you should expect:
- **Recovery rate**: ~60-80% depending on temperature and sampling
- **Sequence diversity**: Higher temperature = more diverse sequences
- **Typical runtime**: 30 seconds to 2 minutes for 3-5 samples

For comparison with the full RiboDiffusion model, check the example results in `rna_inverse_folding_results/`.