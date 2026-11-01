#!/usr/bin/env python3
"""
MCP Server for RiboDiffusion

Provides both synchronous and asynchronous (submit) APIs for RNA structure analysis,
sequence generation, and inverse folding using RiboDiffusion models.
"""

from fastmcp import FastMCP
from pathlib import Path
from typing import Optional, List, Union
import sys
import json
import logging

# Setup paths
SCRIPT_DIR = Path(__file__).parent.resolve()
MCP_ROOT = SCRIPT_DIR.parent
SCRIPTS_DIR = MCP_ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))

from jobs.manager import job_manager

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create MCP server
mcp = FastMCP("RiboDiffusion")

# ==============================================================================
# Job Management Tools (for async operations)
# ==============================================================================

@mcp.tool()
def get_job_status(job_id: str) -> dict:
    """
    Get the status of a submitted job.

    Args:
        job_id: The job ID returned from a submit_* function

    Returns:
        Dictionary with job status, timestamps, and any errors
    """
    return job_manager.get_job_status(job_id)

@mcp.tool()
def get_job_result(job_id: str) -> dict:
    """
    Get the results of a completed job.

    Args:
        job_id: The job ID of a completed job

    Returns:
        Dictionary with the job results or error if not completed
    """
    return job_manager.get_job_result(job_id)

@mcp.tool()
def get_job_log(job_id: str, tail: int = 50) -> dict:
    """
    Get log output from a running or completed job.

    Args:
        job_id: The job ID to get logs for
        tail: Number of lines from end (default: 50, use 0 for all)

    Returns:
        Dictionary with log lines and total line count
    """
    return job_manager.get_job_log(job_id, tail)

@mcp.tool()
def cancel_job(job_id: str) -> dict:
    """
    Cancel a running job.

    Args:
        job_id: The job ID to cancel

    Returns:
        Success or error message
    """
    return job_manager.cancel_job(job_id)

@mcp.tool()
def list_jobs(status: Optional[str] = None) -> dict:
    """
    List all submitted jobs.

    Args:
        status: Filter by status (pending, running, completed, failed, cancelled)

    Returns:
        List of jobs with their status
    """
    return job_manager.list_jobs(status)

# ==============================================================================
# Synchronous Tools (for fast operations < 10 min)
# ==============================================================================

@mcp.tool()
def analyze_rna_structure(
    pdb_file: str,
    chain: Optional[str] = None,
    output_file: Optional[str] = None,
    compute_contacts: bool = True,
    compute_secondary_structure: bool = False
) -> dict:
    """
    Analyze RNA structure from PDB file (fast operation).

    Fast operation suitable for single structures (~30 seconds to 2 minutes).
    For batch processing of multiple structures, use submit_batch_structure_analysis.

    Args:
        pdb_file: Path to PDB file containing RNA structure
        chain: Specific chain to analyze (default: all chains)
        output_file: Optional path to save analysis results
        compute_contacts: Whether to compute inter-residue contacts
        compute_secondary_structure: Whether to predict secondary structure

    Returns:
        Dictionary with structure analysis results and metadata

    Example:
        analyze_rna_structure("examples/data/sample.pdb", chain="A")
    """
    try:
        # Import the script's main function
        import sys
        sys.path.insert(0, str(SCRIPTS_DIR))

        # Import and run the analysis
        from rna_structure_analysis import analyze_rna_structure
        from rna_structure_analysis import get_default_config as structure_config

        result = analyze_rna_structure(
            pdb_file=pdb_file,
            chain_id=chain,
            output_dir=output_file,
            config=structure_config(),
            compute_contacts=compute_contacts,
            compute_secondary_structure=compute_secondary_structure,
        )

        # Import numpy for JSON conversion
        import numpy as np

        # Convert numpy arrays to lists for JSON serialization
        def convert_for_json(obj):
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, dict):
                return {k: convert_for_json(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_for_json(v) for v in obj]
            else:
                return obj

        return convert_for_json(result)
    except FileNotFoundError as e:
        return {"status": "error", "error": f"File not found: {e}"}
    except ValueError as e:
        return {"status": "error", "error": f"Invalid input: {e}"}
    except Exception as e:
        logger.error(f"Structure analysis failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def generate_rna_sequences(
    num_sequences: int = 10,
    sequence_length: int = 50,
    nucleotide_frequencies: Optional[dict] = None,
    output_file: Optional[str] = None
) -> dict:
    """
    Generate multiple RNA sequences with analysis (fast operation).

    Fast operation suitable for sequence generation (~1-5 minutes).
    For large-scale generation, use submit_sequence_generation.

    Args:
        num_sequences: Number of sequences to generate
        sequence_length: Length of each sequence
        nucleotide_frequencies: Custom nucleotide frequencies (A,U,G,C)
        output_file: Optional path to save generated sequences

    Returns:
        Dictionary with generated sequences, diversity metrics, and analysis

    Example:
        generate_rna_sequences(num_sequences=5, sequence_length=100)
    """
    try:
        # Import the script's main function
        from rna_sequence_generation import generate_rna_sequences, get_default_config

        if not isinstance(num_sequences, int) or not 1 <= num_sequences <= 10000:
            return {"status": "error", "error": "num_sequences must be between 1 and 10000"}
        if not isinstance(sequence_length, int) or not 1 <= sequence_length <= 10000:
            return {"status": "error", "error": "sequence_length must be between 1 and 10000"}
        config = get_default_config()
        config["generation"]["num_sequences"] = num_sequences
        config["generation"]["sequence_length"] = sequence_length
        if nucleotide_frequencies is not None:
            config["composition"]["nucleotide_frequencies"] = nucleotide_frequencies

        result = generate_rna_sequences(
            output_dir=output_file,
            config=config
        )

        # Import numpy for JSON conversion
        import numpy as np

        # Convert numpy arrays/types to JSON serializable types
        def convert_for_json(obj):
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, dict):
                return {k: convert_for_json(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_for_json(v) for v in obj]
            else:
                return obj

        return convert_for_json(result)
    except ValueError as e:
        return {"status": "error", "error": f"Invalid parameters: {e}"}
    except Exception as e:
        logger.error(f"Sequence generation failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def inverse_fold_rna_minimal(
    pdb_file: str,
    output_file: Optional[str] = None,
    n_samples: int = 3,
    temperature: float = 1.0
) -> dict:
    """
    Generate RNA sequences from 3D structure using minimal implementation (fast operation).

    Fast operation suitable for single structures (~30 seconds to 2 minutes).
    Uses simplified algorithms without heavy dependencies.
    For full diffusion-based inverse folding, use submit_rna_inverse_folding.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        output_file: Optional path to save results
        n_samples: Number of sequence samples to generate
        temperature: Sampling temperature for sequence diversity

    Returns:
        Dictionary with generated sequences, recovery metrics, and metadata

    Example:
        inverse_fold_rna_minimal("examples/data/rna_structure.pdb", n_samples=5)
    """
    try:
        # Import the script's main function
        from rna_inverse_folding_minimal import run_rna_inverse_folding, get_default_config

        # Create config with user parameters
        config = get_default_config()
        config['eval']['n_samples'] = n_samples
        config['seed'] = 42  # For reproducibility
        config['sampling'] = {**config.get('sampling', {}), 'temperature': temperature}

        result = run_rna_inverse_folding(
            pdb_file=pdb_file,
            config=config,
            output_dir=output_file,
            temperature=temperature,
        )
        return result
    except FileNotFoundError as e:
        return {"status": "error", "error": f"PDB file not found: {e}"}
    except Exception as e:
        logger.error(f"Minimal inverse folding failed: {e}")
        return {"status": "error", "error": str(e)}

# ==============================================================================
# Submit Tools (for long-running operations > 10 min)
# ==============================================================================

@mcp.tool()
def submit_rna_inverse_folding(
    pdb_file: str,
    output_dir: Optional[str] = None,
    n_samples: int = 1,
    sampling_steps: int = 50,
    device: str = "auto",
    job_name: Optional[str] = None
) -> dict:
    """
    Submit RNA inverse folding using full diffusion model for background processing.

    This operation uses the full RiboDiffusion model and may take more than 10 minutes.
    Use get_job_status() to monitor progress and get_job_result() to retrieve results.

    Args:
        pdb_file: Path to PDB file containing 3D RNA structure
        output_dir: Directory to save outputs
        n_samples: Number of sequence samples to generate
        sampling_steps: Number of diffusion sampling steps
        device: Computing device ("auto", "cuda", "cpu")
        job_name: Optional name for the job (for easier tracking)

    Returns:
        Dictionary with job_id for tracking. Use:
        - get_job_status(job_id) to check progress
        - get_job_result(job_id) to get results when completed
        - get_job_log(job_id) to see execution logs

    Example:
        submit_rna_inverse_folding("examples/data/complex_rna.pdb", n_samples=10)
    """
    script_path = str(SCRIPTS_DIR / "rna_inverse_folding.py")
    cli_args = [
        pdb_file,
        "--n-samples", str(n_samples),
        "--sampling-steps", str(sampling_steps),
        "--device", device,
    ]
    return job_manager.submit_job(
        script_path=script_path,
        args={
            "pdb_file": pdb_file,
            "output_dir": output_dir,
            "n_samples": n_samples,
            "sampling_steps": sampling_steps,
            "device": device
        },
        job_name=job_name or f"inverse_fold_{Path(pdb_file).stem}",
        cli_args=cli_args,
        output_dir=output_dir,
    )

@mcp.tool()
def submit_sequence_generation(
    num_sequences: int = 100,
    sequence_length: int = 100,
    output_dir: Optional[str] = None,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit large-scale RNA sequence generation for background processing.

    This operation generates many sequences with comprehensive analysis.
    Use this for generating >50 sequences or when detailed analysis is needed.

    Args:
        num_sequences: Number of sequences to generate
        sequence_length: Length of each sequence
        output_dir: Directory to save outputs
        job_name: Optional name for the job

    Returns:
        Dictionary with job_id for tracking the generation job

    Example:
        submit_sequence_generation(num_sequences=1000, sequence_length=200)
    """
    script_path = str(SCRIPTS_DIR / "rna_sequence_generation.py")

    return job_manager.submit_job(
        script_path=script_path,
        args={
            "num_sequences": num_sequences,
            "sequence_length": sequence_length,
            "output_dir": output_dir
        },
        job_name=job_name or f"seq_gen_{num_sequences}_seqs",
        output_dir=output_dir,
    )

@mcp.tool()
def submit_batch_structure_analysis(
    input_files: List[str],
    output_dir: Optional[str] = None,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit batch RNA structure analysis for multiple PDB files.

    Processes multiple PDB files in a single job. Suitable for:
    - Processing many RNA structures at once
    - Large-scale structural analysis
    - Parallel processing of independent structures

    Args:
        input_files: List of PDB file paths to analyze
        output_dir: Directory to save all outputs
        job_name: Optional name for the batch job

    Returns:
        Dictionary with job_id for tracking the batch job

    Example:
        submit_batch_structure_analysis(["struct1.pdb", "struct2.pdb", "struct3.pdb"])
    """
    script_path = str(SCRIPTS_DIR / "batch_structure_analysis.py")
    cli_args = []
    for input_file in input_files:
        cli_args.extend(["--input-file", input_file])
    return job_manager.submit_job(
        script_path=script_path,
        args={
            "output_dir": output_dir
        },
        job_name=job_name or f"batch_analysis_{len(input_files)}_files",
        cli_args=cli_args,
        output_dir=output_dir,
    )

@mcp.tool()
def submit_batch_inverse_folding(
    input_files: List[str],
    output_dir: Optional[str] = None,
    n_samples: int = 1,
    job_name: Optional[str] = None
) -> dict:
    """
    Submit batch RNA inverse folding for multiple structures.

    Processes multiple PDB files with the full diffusion model. Suitable for:
    - Processing many RNA structures at once
    - Large-scale inverse folding
    - Parallel processing of independent structures

    Args:
        input_files: List of PDB file paths to process
        output_dir: Directory to save all outputs
        n_samples: Number of samples per structure
        job_name: Optional name for the batch job

    Returns:
        Dictionary with job_id for tracking the batch job

    Example:
        submit_batch_inverse_folding(["rna1.pdb", "rna2.pdb"], n_samples=5)
    """
    script_path = str(SCRIPTS_DIR / "batch_inverse_folding.py")
    cli_args = []
    for input_file in input_files:
        cli_args.extend(["--input-file", input_file])
    cli_args.extend(["--n-samples", str(n_samples)])
    return job_manager.submit_job(
        script_path=script_path,
        args={
            "output_dir": output_dir,
            "n_samples": n_samples
        },
        job_name=job_name or f"batch_inverse_fold_{len(input_files)}_files",
        cli_args=cli_args,
        output_dir=output_dir,
    )

# ==============================================================================
# Utility Tools
# ==============================================================================

@mcp.tool()
def validate_pdb_file(pdb_file: str) -> dict:
    """
    Validate a PDB file for RNA structure analysis compatibility.

    Args:
        pdb_file: Path to PDB file to validate

    Returns:
        Dictionary with validation results and RNA structure information
    """
    try:
        # Basic PDB validation using our own implementation
        import os
        from pathlib import Path

        if not os.path.exists(pdb_file):
            return {"status": "error", "error": f"PDB file not found: {pdb_file}"}

        # Check file extension
        if not pdb_file.lower().endswith('.pdb'):
            return {"status": "warning", "message": "File doesn't have .pdb extension"}

        # Basic content validation. Count each residue once and use the first
        # model, matching the structure-analysis entrypoint.
        rna_residues = {}
        total_atoms = 0
        valid_rna_residues = {'A', 'G', 'C', 'U', 'DA', 'DG', 'DC', 'DT'}
        model_seen = False

        with open(pdb_file, 'r') as f:
            for line_num, line in enumerate(f, 1):
                if line.startswith('MODEL'):
                    if model_seen:
                        break
                    model_seen = True
                    continue
                if line.startswith('ENDMDL') and model_seen:
                    break
                if line.startswith('ATOM') or line.startswith('HETATM'):
                    total_atoms += 1
                    if len(line) >= 26:
                        res_name = line[17:20].strip()
                        if res_name in valid_rna_residues:
                            residue_key = (
                                line[21:22].strip(),
                                line[22:26].strip(),
                                line[26:27].strip(),
                            )
                            rna_residues.setdefault(residue_key, res_name)

        # Convert DNA to RNA for counting
        rna_count = {}
        for res in rna_residues.values():
            if res.startswith('D'):
                res = res[1:]
                if res == 'T':
                    res = 'U'
            rna_count[res] = rna_count.get(res, 0) + 1

        result = {
            "valid": len(rna_residues) > 0,
            "total_atoms": total_atoms,
            "rna_residues": len(rna_residues),
            "rna_composition": rna_count,
            "file_size": Path(pdb_file).stat().st_size,
            "message": f"Found {len(rna_residues)} RNA residues in {total_atoms} total atoms"
        }

        return {"status": "success", **result}
    except FileNotFoundError:
        return {"status": "error", "error": f"PDB file not found: {pdb_file}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@mcp.tool()
def get_example_data() -> dict:
    """
    Get information about available example datasets for testing.

    Returns:
        Dictionary with example files and their descriptions
    """
    examples_dir = MCP_ROOT / "examples"
    if not examples_dir.exists():
        return {"status": "error", "error": "Examples directory not found"}

    examples = []
    for file_path in examples_dir.rglob("*"):
        if file_path.is_file():
            examples.append({
                "file": str(file_path.relative_to(examples_dir)),
                "full_path": str(file_path),
                "size": file_path.stat().st_size,
                "type": file_path.suffix
            })

    return {
        "status": "success",
        "examples_dir": str(examples_dir),
        "files": examples,
        "usage": "Use these files with the RNA analysis tools for testing"
    }

# ==============================================================================
# Entry Point
# ==============================================================================

if __name__ == "__main__":
    mcp.run()
