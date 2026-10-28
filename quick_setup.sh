#!/bin/bash
# Quick setup script for RiboDiffusion MCP
# RNA structure analysis and inverse folding using generative diffusion models

set -e
cd "$(dirname "$0")"

echo "Setting up RiboDiffusion MCP..."

# Create conda/mamba environment with Python 3.10
(command -v mamba >/dev/null 2>&1 && mamba create -p ./env python=3.10 -y) || \
(command -v conda >/dev/null 2>&1 && conda create -p ./env python=3.10 -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv instead" && python3 -m venv ./env)

# Install Python dependencies
./env/bin/pip install loguru click pandas numpy tqdm

# Install MCP dependencies
./env/bin/pip install --ignore-installed fastmcp

# Install scientific dependencies
./env/bin/pip install biopython scipy ml_collections absl-py dm-tree

# Install PyTorch (CPU version)
./env/bin/pip install torch==2.9.1+cpu torchvision --index-url https://download.pytorch.org/whl/cpu

# Install PyTorch Geometric and the extension wheels required by the full model.
./env/bin/pip install torch-geometric torch-cluster torch-scatter \
  -f https://data.pyg.org/whl/torch-2.9.0+cpu.html

# Install ESM
./env/bin/pip install fair-esm

echo "Setup complete for RiboDiffusion MCP!"
echo "To activate: conda activate ./env"
