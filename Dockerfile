FROM condaforge/miniforge3:24.11.3-2

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Single env at /app/env: the server imports scripts in-process, and the job manager
# launches scripts with a bare "python" (resolved via PATH).
# The MCP scripts never import repo/RiboDiffusion or load a checkpoint: sequence
# generation/inverse folding are placeholder ("mock") samplers in the MCP code, and
# structure analysis is pure Biopython/numpy. So no weights, no repo, CPU torch only.
RUN mamba create -y -p /app/env python=3.10 pip && mamba clean -afy
RUN /app/env/bin/pip install --no-cache-dir \
      torch==2.4.1 --index-url https://download.pytorch.org/whl/cpu
RUN /app/env/bin/pip install --no-cache-dir \
      torch-cluster==1.6.3 -f https://data.pyg.org/whl/torch-2.4.0+cpu.html
RUN /app/env/bin/pip install --no-cache-dir \
      fastmcp==2.14.1 "mcp<2" pydantic-settings loguru numpy==2.2.6 scipy==1.15.3 \
      biopython==1.86 torch-geometric==2.6.1 ml_collections==1.1.0

COPY --chmod=a+rX src/ ./src/
COPY --chmod=a+rX scripts/ ./scripts/
COPY --chmod=a+rX configs/ ./configs/
COPY --chmod=a+rX examples/ ./examples/

# Scripts default to cwd-relative output dirs (output_rna_*), so /app itself (not
# recursively) is writable too.
RUN mkdir -p /app/jobs /app/results /app/tmp /app/output_rna_structure_analysis \
      /app/output_rna_sequence_generation /app/output_rna_inverse_folding \
    && chmod a+rwx /app /app/jobs /app/results /app/tmp /app/output_rna_*

ENV HOME=/tmp \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torch_cache \
    RIBODIFFUSION_JOBS_DIR=/app/jobs \
    PATH=/app/env/bin:$PATH
ENTRYPOINT []
CMD ["/app/env/bin/python", "src/server.py"]
