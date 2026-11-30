# RiboDiffusion MCP

**RNA 3D structure analysis (with placeholder inverse-folding tools) via Docker**

An MCP (Model Context Protocol) server built around the RiboDiffusion project for RNA structure analysis and structure-based sequence design. The image is CPU-only:
- Analyze RNA PDB structures: chains, sequences, GC content, C1'-C1' distance and contact maps
- Validate PDB files for RNA analysis compatibility
- Browse bundled example structures
- Sequence generation and inverse-folding tools (currently placeholder samplers, not the RiboDiffusion model)
- Background job submission and tracking

> **Current status:** only structure analysis (`analyze_rna_structure`, `validate_pdb_file`) produces real results. Sequence generation, inverse folding, and batch analysis return placeholder or mock output (see [Troubleshooting](#troubleshooting)).

## Quick Start with Docker

### Approach 1: Pull Pre-built Image from GitHub
```bash
docker pull ghcr.io/macromnex/ribodiffusion_mcp:latest
claude mcp add ribodiffusion -- docker run -i --rm --user `id -u`:`id -g` -v `pwd`:`pwd` ghcr.io/macromnex/ribodiffusion_mcp:latest
```

### Approach 2: Build Docker Image Locally
```bash
git clone https://github.com/MacromNex/ribodiffusion_mcp.git
cd ribodiffusion_mcp
docker build -t ribodiffusion_mcp:latest .
claude mcp add ribodiffusion -- docker run -i --rm --user `id -u`:`id -g` -v `pwd`:`pwd` ribodiffusion_mcp:latest
```

**Note:** Run from your project directory; `` `pwd` `` is mounted so the server can read your inputs and write outputs.
Use absolute paths under that directory for input and output files.

**Docker notes:** CPU-only image. The MCP scripts do not load the RiboDiffusion checkpoint (sequence generation and inverse folding use placeholder samplers in the MCP code), so no model weights are included; structure analysis is fully functional.

**Requirements:**
- Docker
- Claude Code installed

**About the Docker Flags:**
- `-i` — Interactive mode for Claude Code
- `--rm` — Automatically remove container after exit
- `` --user `id -u`:`id -g` `` — Runs the container as your current user, so output files are owned by you (not root)
- `-v` — Mounts your project directory so the container can access your data

---

## Verify Installation

After adding the MCP server, you can verify it's working:

```bash
# List registered MCP servers
claude mcp list

# You should see 'ribodiffusion' in the output
```

In Claude Code, you can now use all 14 RiboDiffusion tools:
- `analyze_rna_structure` — Analyze an RNA structure from a PDB file
- `validate_pdb_file` — Validate a PDB file for RNA structure analysis compatibility
- `get_example_data` — List available example datasets for testing
- `generate_rna_sequences` — Generate multiple RNA sequences with analysis (placeholder sampler)
- `inverse_fold_rna_minimal` — Generate RNA sequences from a 3D structure, minimal implementation (placeholder sampler)
- `submit_rna_inverse_folding` — Submit RNA inverse folding as a background job
- `submit_sequence_generation` — Submit large-scale RNA sequence generation as a background job
- `submit_batch_structure_analysis` — Submit batch RNA structure analysis for multiple PDB files
- `submit_batch_inverse_folding` — Submit batch RNA inverse folding for multiple structures
- `get_job_status` — Get the status of a submitted job
- `get_job_result` — Get the results of a completed job
- `get_job_log` — Get log output from a running or completed job
- `cancel_job` — Cancel a running job
- `list_jobs` — List all submitted jobs

---

## Next Steps

- **Detailed documentation**: See [detail.md](detail.md) for comprehensive guides on:
  - Local conda environment setup (alternative to Docker)
  - Standalone scripts and the working-scripts summary
  - Full tool reference and verified examples
  - Demo data and configuration files
  - Performance notes and development

---

## Usage Examples

Once registered, you can use the RiboDiffusion tools directly in Claude Code. Here are some common workflows:

### Example 1: Structure Analysis

```
I have an RNA structure at /path/to/rna.pdb. Use analyze_rna_structure to report its chains, sequence, length, and GC content, compute contacts, and save the results to /path/to/results/rna_analysis.json.
```

### Example 2: Validate Before Analysis

```
Use validate_pdb_file to check whether /path/to/structures/target.pdb is compatible with RNA analysis. If it is valid, run analyze_rna_structure on chain A only.
```

### Example 3: Compare Structures One by One

```
I have three RNA structures in /path/to/structures/ (a.pdb, b.pdb, c.pdb). Run analyze_rna_structure on each one and give me a table comparing residue count, GC content, and number of contacts.
```

---

## Troubleshooting

**Docker not found?**
```bash
docker --version  # Install Docker if missing
```

**Claude Code not found?**
```bash
# Install Claude Code
npm install -g @anthropic-ai/claude-code
```

**Generated or inverse-folded sequences look random?**
- Known limitation: this MCP never loads the RiboDiffusion model or its checkpoint. `generate_rna_sequences`, `inverse_fold_rna_minimal`, `submit_sequence_generation`, `submit_rna_inverse_folding`, and `submit_batch_inverse_folding` use random placeholder samplers. Their sequences are not real RiboDiffusion designs. `submit_rna_inverse_folding` also fails with an argument error.

**Batch analysis returns identical-looking results?**
- Known limitation: `submit_batch_structure_analysis` returns hard-coded mock values (e.g. 25 residues, `((((....))))`) instead of analysing the files. Call `analyze_rna_structure` once per file instead.

**Output files missing on the host?**
- Scripts default to output folders inside the container. Pass `output_file` as an absolute path under your mounted project directory.

---

## License

Based on [RiboDiffusion](https://github.com/ml4bio/RiboDiffusion) — MIT
