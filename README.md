# RiboDiffusion MCP

> RNA structure analysis, sequence generation, and a heuristic inverse-folding demo

The trained RiboDiffusion diffusion model is **not bundled** with this repository.
The asynchronous `submit_rna_inverse_folding` path requires an external official
checkout and `ckpts/exp_inf.pth`; it reports `unavailable` rather than returning
random sequences when the checkpoint is absent.

## Table of Contents
- [Overview](#overview)
- [Installation](#installation)
- [Local Usage (Scripts)](#local-usage-scripts)
- [MCP Server Installation](#mcp-server-installation)
- [Using with Claude Code](#using-with-claude-code)
- [Using with Gemini CLI](#using-with-gemini-cli)
- [Available Tools](#available-tools)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)

## Overview

RiboDiffusion MCP provides RNA structure analysis, sequence generation, and inverse folding capabilities using generative diffusion models. This MCP server enables both interactive analysis and batch processing of RNA sequences and structures through a comprehensive set of tools.

### Features
- **RNA Inverse Folding**: Generate RNA sequences that fold into given 3D structures
- **Structure Analysis**: Comprehensive analysis of RNA structures from PDB files
- **Sequence Generation**: Generate diverse RNA sequences with composition constraints
- **Batch Processing**: Process multiple files simultaneously
- **Job Management**: Background processing for long-running tasks
- **Dual API**: Synchronous tools (≤10 minutes) and asynchronous submit tools (>10 minutes)

### Directory Structure
```
./
├── README.md                           # This file
├── env/                                # Local Python environment
├── repo/RiboDiffusion/                 # Optional external official checkout
├── examples/                           # MCP examples and demos
│   ├── scripts/                        # Standalone Python scripts
│   │   ├── analyze_rna_structure.py    # RNA structure analysis
│   │   ├── generate_rna_sequences.py   # RNA sequence generation
│   │   └── inverse_fold_rna_minimal.py # Minimal inverse folding
│   └── data/                          # Example data
│       ├── R1107.pdb                  # Example RNA structure
│       ├── rna_inverse_folding_results/ # Example results
│       └── inference_ribodiffusion.py  # Config file
├── reports/                            # Setup and analysis reports
└── ...                                # Source files only; jobs use external storage
```

Job data is not stored in the checkout. It lives in
`RIBODIFFUSION_JOBS_DIR`, defaulting to
`/data1024/macromnex/runtime/ribodiffusion_mcp/jobs`.

---

## Installation

### Prerequisites
- Conda or Mamba (mamba recommended for faster installation)
- Python 3.10+
- Git

### Quick Setup

The easiest way to set up the environment is using the provided setup script:

```bash
cd ribodiffusion_mcp
bash quick_setup.sh
```

This will automatically:
- Create a Python 3.10 conda/mamba environment
- Install core MCP and scientific packages
- Install PyTorch, PyTorch Geometric extension wheels, and ESM
- Install all required dependencies

### Manual Installation (Alternative)

If you prefer manual installation:

```bash
# Create Python 3.10 environment
mamba create -p ./env python=3.10 -y
mamba activate ./env

# Install core MCP and scientific packages
pip install loguru click pandas numpy tqdm
pip install fastmcp --force-reinstall
pip install biopython scipy ml_collections absl-py dm-tree

# Install PyTorch ecosystem (CPU version)
pip install torch==2.9.1+cpu torchvision --index-url https://download.pytorch.org/whl/cpu
pip install torch-geometric torch-cluster torch-scatter \
  -f https://data.pyg.org/whl/torch-2.9.0+cpu.html

# Install ESM (protein/RNA language model)
pip install fair-esm
```

### Optional Dependencies

Visualization libraries can be installed for downstream analysis, but this
repository does not currently implement plot generation:
```bash
pip install matplotlib seaborn
```

---

## Local Usage (Scripts)

You can use the scripts directly without MCP for local processing.

### Available Scripts

| Script | Description | Example |
|--------|-------------|---------|
| `rna_inverse_folding_minimal.py` | Generate RNA sequences from 3D structures | See below |
| `rna_structure_analysis.py` | Analyze RNA structures from PDB files | See below |
| `rna_sequence_generation.py` | Generate diverse RNA sequences | See below |
| `batch_inverse_folding.py` | Batch inverse folding processing | See below |
| `batch_structure_analysis.py` | Batch structure analysis | See below |

### Script Examples

#### RNA Inverse Folding

```bash
# Activate environment
mamba activate ./env

# Run inverse folding on a PDB structure
python scripts/rna_inverse_folding_minimal.py \
  examples/data/sample_rna.pdb \
  --n-samples 3 \
  --output-dir results/inverse_folding \
  --verbose
```

**Parameters:**
- Input: PDB file with RNA structure (required)
- `--n-samples`: Number of sequence samples to generate (default: 3)
- `--output-dir`: Output directory for results
- `--temperature`: Heuristic sampling temperature (default: 1.0)
- `--config`: Configuration file (optional)
- `--verbose`: Detailed logging

#### RNA Structure Analysis

```bash
python scripts/rna_structure_analysis.py \
  examples/data/sample_rna.pdb \
  --output-dir results/structure_analysis \
  --config configs/rna_structure_analysis.json
```

**Parameters:**
- Input: PDB file with RNA structure (required)
- `--output-dir`: Output directory for analysis results
- `--chain`: Specific chain to analyze (default: all chains)
- `--config`: Configuration file for analysis parameters
- `--compute-contacts` / `--no-compute-contacts`: Toggle contact analysis
- `--compute-secondary-structure`: Returns an explicit unsupported error

#### RNA Sequence Generation

```bash
python scripts/rna_sequence_generation.py \
  --num-sequences 5 \
  --sequence-length 50 \
  --gc-content 0.6 \
  --output-dir results/sequences
```

**Parameters:**
- `--num-sequences`: Number of sequences to generate (default: 10)
- `--sequence-length`: Length of each sequence (default: 50)
- `--gc-content`: Target GC content (default: 0.5)
- `--config`: Configuration file for detailed parameters
- `--output-dir`: Output directory for generated sequences

---

## MCP Server Installation

### Option 1: Using fastmcp 4.x

```bash
# Print a ready-to-paste MCP configuration
fastmcp install mcp-json src/server.py --name RiboDiffusion \
  --env PYTHONPATH="$(pwd)"

# Or print the equivalent stdio command
fastmcp install stdio src/server.py --name RiboDiffusion --project "$(pwd)"

# Run locally over stdio
fastmcp run src/server.py
```

### Option 2: Manual Installation for Claude Code

```bash
# Add MCP server to Claude Code
claude mcp add RiboDiffusion -- $(pwd)/env/bin/python $(pwd)/src/server.py

# Verify installation
claude mcp list
```

### Option 3: Configure in settings.json

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "RiboDiffusion": {
      "command": "/absolute/path/to/ribodiffusion_mcp/env/bin/python",
      "args": ["/absolute/path/to/ribodiffusion_mcp/src/server.py"]
    }
  }
}
```

---

## Using with Claude Code

After installing the MCP server, you can use it directly in Claude Code.

### Quick Start

```bash
# Start Claude Code
claude
```

### Example Prompts

#### Tool Discovery
```
What tools are available from RiboDiffusion?
```

#### Basic Structure Analysis
```
Use analyze_rna_structure with input file @examples/data/sample_rna.pdb
```

#### Sequence Generation
```
Generate 5 RNA sequences of length 100 with GC content 0.6 using generate_rna_sequences
```

#### Inverse Folding
```
Run inverse_fold_rna_minimal on @examples/data/sample_rna.pdb with n_samples=3
```

#### Long-Running Tasks (Submit API)
```
Submit rna inverse folding for @examples/data/sample_rna.pdb with 10 samples
Then check the job status
```

#### Batch Processing
```
Submit batch structure analysis for these files:
- @examples/data/sample_rna.pdb
- @examples/data/another_structure.pdb
```

### Using @ References

In Claude Code, use `@` to reference files and directories:

| Reference | Description |
|-----------|-------------|
| `@examples/data/sample_rna.pdb` | Reference a specific PDB file |
| `@configs/rna_inverse_folding.json` | Reference a config file |
| `@results/` | Reference output directory |

---

## Using with Gemini CLI

### Configuration

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "RiboDiffusion": {
      "command": "/absolute/path/to/ribodiffusion_mcp/env/bin/python",
      "args": ["/absolute/path/to/ribodiffusion_mcp/src/server.py"]
    }
  }
}
```

### Example Prompts

```bash
# Start Gemini CLI
gemini

# Example prompts (same as Claude Code)
> What tools are available?
> Use analyze_rna_structure with file examples/data/sample_rna.pdb
```

---

## Available Tools

### Quick Operations (Sync API)

These tools return results immediately (< 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `analyze_rna_structure` | Analyze RNA structures from PDB files | `pdb_file`, `chain`, `output_file`, `compute_contacts`, `compute_secondary_structure` |
| `generate_rna_sequences` | Generate diverse RNA sequences with constraints | `num_sequences`, `sequence_length`, `nucleotide_frequencies`, `output_file` |
| `inverse_fold_rna_minimal` | Fast RNA inverse folding with minimal dependencies | `pdb_file`, `n_samples`, `output_file`, `temperature` |

### Long-Running Tasks (Submit API)

These tools return a job_id for tracking (> 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `submit_rna_inverse_folding` | Full diffusion model inverse folding | `pdb_file`, `output_dir`, `n_samples`, `sampling_steps`, `device`, `job_name` |
| `submit_sequence_generation` | Large-scale sequence generation | `num_sequences`, `sequence_length`, `output_dir`, `job_name` |
| `submit_batch_structure_analysis` | Batch PDB processing | `input_files`, `output_dir`, `job_name` |
| `submit_batch_inverse_folding` | Batch inverse folding | `input_files`, `output_dir`, `n_samples`, `job_name` |

### Job Management Tools

| Tool | Description |
|------|-------------|
| `get_job_status` | Check job progress |
| `get_job_result` | Get results when completed |
| `get_job_log` | View execution logs |
| `cancel_job` | Cancel running job |
| `list_jobs` | List all jobs |

### Utility Tools

| Tool | Description |
|------|-------------|
| `validate_pdb_file` | Validate PDB file format and content |
| `get_example_data` | Get information about example datasets |

---

## Example Scripts

The supported interfaces are under `scripts/`. Files under `examples/scripts/`
are legacy demonstrations and are not covered by the MCP tool contract.

---

## Examples

### Example 1: RNA Structure Analysis

**Goal:** Analyze the structural properties of an RNA molecule

**Using Script:**
```bash
python scripts/rna_structure_analysis.py \
  examples/data/sample_rna.pdb \
  --output-dir results/analysis \
  --compute-contacts
```

**Using MCP (in Claude Code):**
```
Use analyze_rna_structure to process @examples/data/sample_rna.pdb with compute_contacts=true and save results to results/analysis/
```

**Expected Output:**
- Structural statistics (distances, angles, contacts)
- GC content and sequence composition
- JSON file with detailed analysis results

### Example 2: RNA Sequence Generation

**Goal:** Generate diverse RNA sequences with specific composition

**Using Script:**
```bash
python scripts/rna_sequence_generation.py \
  --num-sequences 10 \
  --sequence-length 75 \
  --gc-content 0.55 \
  --config configs/rna_sequence_generation.json
```

**Using MCP (in Claude Code):**
```
Generate 10 RNA sequences of length 75 with GC content 0.55 using generate_rna_sequences
```

**Expected Output:**
- FASTA file with 10 unique sequences
- Diversity metrics and composition analysis
- JSON file with generation statistics

### Example 3: RNA Inverse Folding

**Goal:** Generate RNA sequences that fold into a given structure

**Using Script:**
```bash
python scripts/rna_inverse_folding_minimal.py \
  examples/data/sample_rna.pdb \
  --n-samples 5 \
  --temperature 1.0 \
  --output-dir results/inverse_folding
```

**Using MCP (in Claude Code):**
```
Run inverse_fold_rna_minimal on @examples/data/sample_rna.pdb with n_samples=5 and temperature=1.0
```

**Expected Output:**
- FASTA file with generated sequences
- Recovery rate analysis
- JSON file with folding statistics

### Example 4: Batch Processing

**Goal:** Process multiple RNA structures simultaneously

**Using Script:**
```bash
python scripts/batch_structure_analysis.py \
  --input-file examples/data/sample_rna.pdb \
  --input-file examples/data/R1107.pdb \
  --output-dir results/batch_analysis
```

**Using MCP (in Claude Code):**
```
Submit batch structure analysis for all PDB files in @examples/data/ and save to results/batch_analysis/
```

**Expected Output:**
- Individual analysis for each structure
- Summary statistics across all files
- Job tracking and status updates

---

## Demo Data

The `examples/data/` directory contains sample data for testing:

| File | Description | Use With |
|------|-------------|----------|
| `sample_rna.pdb` | Small RNA structure for testing | `analyze_rna_structure`, `inverse_fold_rna_minimal` |
| `sample_sequence.fasta` | RNA sequence for validation | Validation tools |
| `rna_inverse_folding_results/` | Example output directory | Reference for expected results |

---

## Configuration Files

The `configs/` directory contains configuration templates:

| Config | Description | Key Parameters |
|--------|-------------|----------------|
| `rna_inverse_folding.json` | Inverse folding parameters | `sampling.n_samples`, `sampling.steps`, `device` |
| `rna_structure_analysis.json` | Structure analysis settings | `analysis.compute_contacts`, `structure.contact_threshold` |
| `rna_sequence_generation.json` | Sequence generation constraints | `generation.num_sequences`, `composition.gc_content_target` |

### Config Example

```json
{
  "generation": {
    "num_sequences": 10,
    "sequence_length": 50
  },
  "composition": {
    "gc_content_target": 0.5,
    "avoid_homopolymers": true
  },
  "output": {
    "save_fasta": true,
    "save_json": true
  }
}
```

---

## Troubleshooting

### Environment Issues

**Problem:** Environment not found
```bash
# Recreate environment using quick_setup.sh
bash quick_setup.sh
```

**Problem:** Import errors
```bash
# Verify installation
python -c "import numpy, pathlib; print('Dependencies OK')"
python -c "from src.server import mcp; print('MCP server OK')"
```

### MCP Issues

**Problem:** Server not found in Claude Code
```bash
# Check MCP registration
claude mcp list

# Re-add if needed
claude mcp remove RiboDiffusion
claude mcp add RiboDiffusion -- $(pwd)/env/bin/python $(pwd)/src/server.py
```

**Problem:** Tools not working
```bash
# Test server directly
python - <<'PY'
import asyncio
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def main():
    transport = StdioTransport(
        command=sys.executable,
        args=[str(Path("src/server.py").resolve())],
        cwd=str(Path.cwd()),
    )
    async with Client(transport) as client:
        tools = await client.list_tools()
        print([tool.name for tool in tools])


asyncio.run(main())
PY
```

### Job Issues

**Problem:** Job stuck in pending
```bash
# Check the configured job directory
JOBS_DIR="${RIBODIFFUSION_JOBS_DIR:-/data1024/macromnex/runtime/ribodiffusion_mcp/jobs}"
mkdir -p "$JOBS_DIR"
ls -la "$JOBS_DIR"

# View recent job logs
find "$JOBS_DIR" -name "job.log" -type f -exec tail -20 {} \;
```

**Problem:** Job failed
```
Use get_job_log with job_id "<job_id>" and tail 100 to see error details
```

### Common Script Issues

**Problem:** PDB file not found
- Verify file path exists: `ls -la examples/data/sample_rna.pdb`
- Use absolute paths if relative paths fail

**Problem:** Permission errors
```bash
# Fix permissions on scripts
chmod +x scripts/*.py
```

**Problem:** Missing dependencies for full models
```bash
# Install optional dependencies
pip install torch scipy matplotlib
```

---

## Development

### Running Tests

```bash
# Activate environment
mamba activate ./env

# Test individual scripts
python scripts/rna_structure_analysis.py examples/data/sample_rna.pdb

# Test MCP server
python test_server.py

# Test specific tools
python test_sync_tools.py
```

### Starting Dev Server

```bash
# FastMCP 4.x development entry point
fastmcp run src/server.py --reload
```

### Adding New Tools

1. Add script to `scripts/` directory
2. Add tool definition to `src/server.py`
3. Add configuration to `configs/` directory
4. Test with `python test_tools.py`

---

## Performance Notes

### Tool Performance

| Tool Type | Expected Runtime | Scalability |
|-----------|------------------|-------------|
| Structure Analysis | 30 seconds - 2 minutes | Single PDB file |
| Sequence Generation | 1 - 5 minutes | Up to 100 sequences |
| Inverse Folding (Minimal) | 30 seconds - 2 minutes | Single structure |
| Batch Operations | 10+ minutes | Multiple files |

### System Requirements

- **Memory**: 2-4 GB RAM for basic operations
- **Storage**: 100 MB for installation, additional space for results
- **CPU**: Single-core sufficient, multi-core benefits batch processing

---

## License

Based on RiboDiffusion research project. See original repository for licensing details.

## Credits

- **RiboDiffusion**: Original research and implementation
- **MCP Integration**: Extracted and adapted for Model Context Protocol
- **FastMCP**: MCP server framework

---

## Support

For issues with:
- **MCP Integration**: Check troubleshooting section above
- **Original RiboDiffusion**: See [RiboDiffusion repository](https://github.com/ml4bio/RiboDiffusion)
- **FastMCP**: See [FastMCP documentation](https://github.com/jlowin/fastmcp)

## Version

**Version**: 1.0.0
**Last Updated**: 2025-12-25
**Status**: Audit-fixed development build; real-model L3 not verified.
