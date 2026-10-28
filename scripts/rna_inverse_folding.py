#!/usr/bin/env python3
"""
RNA Inverse Folding - Generate RNA sequences that fold into given 3D structures

This script implements the core RNA inverse folding functionality extracted from RiboDiffusion.
It takes a PDB file containing 3D RNA structure and generates RNA sequences that fold into
that structure using generative diffusion models.

Dependencies (minimized):
- torch
- numpy
- biopython
- torch_geometric
- torch_cluster
- scipy
- ml_collections
"""

import os
import sys
import json
import argparse
import logging
import os
import subprocess
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Core imports
import torch
import numpy as np
from Bio.PDB.PDBParser import PDBParser
import torch_geometric
import torch_cluster
from scipy.spatial.transform import Rotation
import ml_collections

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_default_config():
    """Get default configuration for RNA inverse folding"""
    config = ml_collections.ConfigDict()

    # Device configuration
    config.device = torch.device('cuda:0') if torch.cuda.is_available() else torch.device('cpu')
    config.seed = 42

    # Data processing parameters
    config.data = ml_collections.ConfigDict()
    config.data.seq_centered = True
    config.data.radius = 4.5
    config.data.top_k = 10
    config.data.num_rbf = 16
    config.data.num_posenc = 16
    config.data.knn_num = 10

    # SDE (Stochastic Differential Equation) parameters
    config.sde = ml_collections.ConfigDict()
    config.sde.schedule = 'cosine'
    config.sde.continuous_beta_0 = 0.1
    config.sde.continuous_beta_1 = 20.0

    # Sampling parameters
    config.sampling = ml_collections.ConfigDict()
    config.sampling.method = 'ancestral'
    config.sampling.steps = 200

    # Model parameters
    config.model = ml_collections.ConfigDict()
    config.model.ema_decay = 0.999
    config.model.pred_data = True
    config.model.self_cond = True
    config.model.name = 'GVPTransCond'

    # Evaluation parameters
    config.eval = ml_collections.ConfigDict()
    config.eval.n_samples = 1
    config.eval.sampling_steps = 50
    config.eval.cond_scale = -1.0
    config.eval.dynamic_threshold = False
    config.eval.dynamic_thresholding_percentile = 0.95

    return config

# =============================================================================
# RNA SEQUENCE AND STRUCTURE UTILITIES
# =============================================================================

# RNA nucleotide mapping
NUM_TO_LETTER = np.array(['A', 'G', 'C', 'U'])
LETTER_TO_NUM = {'A': 0, 'G': 1, 'C': 2, 'U': 3}

def normalize(tensor, dim=-1):
    """Normalizes a torch.Tensor along dimension dim without nans"""
    return torch.nan_to_num(
        torch.div(tensor, torch.linalg.norm(tensor, dim=dim, keepdim=True)))

def rbf(D, D_min=0., D_max=20., D_count=16):
    """Radial Basis Function embedding for distance features"""
    D_mu = torch.linspace(D_min, D_max, D_count, device=D.device)
    D_mu = D_mu.view([1, -1])
    D_sigma = (D_max - D_min) / D_count
    D_expand = torch.unsqueeze(D, -1)
    RBF = torch.exp(-((D_expand - D_mu) / D_sigma) ** 2)
    return RBF

def get_posenc(edge_index, num_posenc=16):
    """Get positional encoding for edges"""
    d = edge_index[0] - edge_index[1]
    frequency = torch.exp(
        torch.arange(0, num_posenc, 2, dtype=torch.float32, device=d.device)
        * -(np.log(10000.0) / num_posenc)
    )
    angles = d.unsqueeze(-1) * frequency
    E = torch.cat((torch.cos(angles), torch.sin(angles)), -1)
    return E

def get_orientations_single(X):
    """Get orientation vectors for RNA backbone"""
    forward = normalize(X[1:] - X[:-1])
    backward = normalize(X[:-1] - X[1:])
    forward = torch.nn.functional.pad(forward, [0, 0, 0, 1])
    backward = torch.nn.functional.pad(backward, [0, 0, 1, 0])
    return torch.cat([forward.unsqueeze(-2), backward.unsqueeze(-2)], -2)

def get_sidechains_single(X):
    """Get sidechain vectors for RNA bases"""
    p, origin, n = X[:, 0], X[:, 1], X[:, 2]
    n, p = normalize(n - origin), normalize(p - origin)
    return torch.cat([n.unsqueeze_(-2), p.unsqueeze_(-2)], -2)

# =============================================================================
# PDB PARSING AND DATA PROCESSING
# =============================================================================

def parse_pdb_direct(pdb_path, chain=None):
    """Parse PDB file directly to extract RNA coordinates and sequence"""
    xyz, seq, doubles, min_resn, max_resn = {}, {}, {}, np.inf, -np.inf

    with open(pdb_path, "rb") as f:
        for line in f:
            line = line.decode("utf-8", "ignore").rstrip()

            # Handle HETATM records for MSE
            if line[:6] == "HETATM" and line[17:17 + 3] == "MSE":
                line = line.replace("HETATM", "ATOM  ")
                line = line.replace("MSE", "MET")

            if line[:4] == "ATOM":
                ch = line[21:22]
                if ch == chain or chain is None:
                    atom = line[12:12 + 4].strip()
                    resi = line[17:17 + 3]
                    resi_extended = line[16:17 + 3].strip()
                    resn = line[22:22 + 5].strip()
                    x, y, z = [float(line[i:(i + 8)]) for i in [30, 38, 46]]

                    if resn[-1].isalpha():
                        resa, resn = resn[-1], int(resn[:-1]) - 1
                    else:
                        resa, resn = "", int(resn) - 1

                    if resn < min_resn: min_resn = resn
                    if resn > max_resn: max_resn = resn
                    if resn not in xyz: xyz[resn] = {}
                    if resa not in xyz[resn]: xyz[resn][resa] = {}
                    if resn not in seq: seq[resn] = {}
                    if resa not in seq[resn]:
                        seq[resn][resa] = resi
                    elif seq[resn][resa] != resi_extended:
                        doubles[resn] = True

                    if atom not in xyz[resn][resa]:
                        xyz[resn][resa][atom] = np.array([x, y, z])

    # Convert to numpy arrays, fill in missing values
    seq_, xyz_, mask = [], [], []
    for resn in range(min_resn, max_resn + 1):
        if resn in seq:
            for k in sorted(seq[resn]):
                seq_.append(seq[resn][k].strip())
        else:
            continue

        # Extract RNA backbone atoms [C4', C1', N9/N1]
        coords_tmp = np.zeros((3, 3))
        if resn in xyz:
            for k in sorted(xyz[resn]):
                res_name = seq[resn][k].strip()
                if "C4'" in xyz[resn][k]: coords_tmp[0] = xyz[resn][k]["C4'"]
                if "C1'" in xyz[resn][k]: coords_tmp[1] = xyz[resn][k]["C1'"]
                if res_name in ['A', 'G'] and "N9" in xyz[resn][k]: coords_tmp[2] = xyz[resn][k]["N9"]
                if res_name in ['C', 'U'] and "N1" in xyz[resn][k]: coords_tmp[2] = xyz[resn][k]["N1"]

        xyz_.append(coords_tmp)
        mask.append(np.all(coords_tmp != 0.))

    seq_ = ''.join(seq_)
    assert len(seq_) == len(xyz_)
    xyz_ = np.array(xyz_, dtype=np.float32)
    mask = np.array(mask)

    return seq_, xyz_, mask

@torch.no_grad()
def construct_data_single(coords, seq=None, mask=None, num_posenc=16, num_rbf=16, knn_num=10):
    """Construct geometric graph data from RNA coordinates"""
    coords = torch.as_tensor(coords, dtype=torch.float32)  # num_res x 3 x 3

    # Convert sequence to tensor
    if isinstance(seq, np.ndarray):
        seq = torch.as_tensor(seq, dtype=torch.long)
    else:
        seq = torch.as_tensor(
            [LETTER_TO_NUM[residue] for residue in seq],
            dtype=torch.long
        )

    # Get C1' coordinates for graph construction
    coord_C = coords[:, 1].clone()

    # Construct k-nearest neighbor graph
    edge_index = torch_cluster.knn_graph(coord_C, k=knn_num)
    edge_index = torch_geometric.utils.coalesce(edge_index)

    # Node attributes: orientations and sidechains
    orientations = get_orientations_single(coord_C)
    sidechains = get_sidechains_single(coords)

    # Edge displacement vectors
    edge_vectors = coord_C[edge_index[0]] - coord_C[edge_index[1]]

    # Edge features: RBF and positional encodings
    edge_rbf = rbf(edge_vectors.norm(dim=-1), D_count=num_rbf)
    edge_posenc = get_posenc(edge_index, num_posenc)

    # Construct node and edge features
    node_s = (seq.unsqueeze(-1) == torch.arange(4).unsqueeze(0)).float()
    node_v = torch.cat([orientations, sidechains], dim=-2)
    edge_s = torch.cat([edge_rbf, edge_posenc], dim=-1)
    edge_v = normalize(edge_vectors).unsqueeze(-2)

    # Handle NaN values
    node_s, node_v, edge_s, edge_v = map(
        torch.nan_to_num,
        (node_s, node_v, edge_s, edge_v)
    )

    # Add mask for invalid residues
    if mask is None:
        mask = coords.sum(dim=(1, 2)) == 0.
    mask = torch.tensor(mask)

    return {
        'seq': seq,
        'coords': coords,
        'node_s': node_s,
        'node_v': node_v,
        'edge_s': edge_s,
        'edge_v': edge_v,
        'edge_index': edge_index,
        'mask': mask
    }

def pdb_to_data(pdb_path, num_posenc, num_rbf, knn_num):
    """Convert PDB file to graph data structure"""
    seq, coords, mask = parse_pdb_direct(pdb_path)
    return construct_data_single(
        coords,
        seq,
        mask,
        num_posenc=num_posenc,
        num_rbf=num_rbf,
        knn_num=knn_num,
    )

# =============================================================================
# SIMPLIFIED DIFFUSION SAMPLING (Mock Implementation)
# =============================================================================

def get_data_scaler(config):
    """Data normalizer"""
    centered = config.data.seq_centered

    def scale_fn(seq):
        if centered:
            seq = seq * 2. - 1.
        return seq

    return scale_fn

def get_data_inverse_scaler(config):
    """Inverse data normalizer"""
    centered = config.data.seq_centered

    def inverse_scale_fn(seq):
        if centered:
            seq = (seq + 1.) / 2.
        return seq

    return inverse_scale_fn

def post_process(gen_seq, inverse_scaler):
    """Post process generated sequences"""
    gen_seq = inverse_scaler(gen_seq)
    gen_seq = torch.argmax(gen_seq, dim=-1)
    return gen_seq

# =============================================================================
# FASTA OUTPUT
# =============================================================================

def sample_to_fasta(sample, pdb_name, fasta_path):
    """Convert sequence sample to FASTA format"""
    if isinstance(sample, torch.Tensor):
        sample = sample.cpu().numpy()

    seq = ''.join(list(NUM_TO_LETTER[sample]))

    with open(fasta_path, 'w') as f:
        f.write(f'>{pdb_name}\n')
        f.write(f'{seq}\n')

def save_results_json(results, output_path):
    """Save results to JSON file"""
    # Convert tensors to lists for JSON serialization
    serializable_results = {}
    for key, value in results.items():
        if isinstance(value, torch.Tensor):
            serializable_results[key] = value.tolist()
        elif isinstance(value, np.ndarray):
            serializable_results[key] = value.tolist()
        else:
            serializable_results[key] = value

    with open(output_path, 'w') as f:
        json.dump(serializable_results, f, indent=2)

# =============================================================================
# MAIN INFERENCE FUNCTION
# =============================================================================

def _resolve_official_home():
    """Find a local official checkout without downloading model weights."""
    configured = os.environ.get("RIBODIFFUSION_HOME")
    if configured:
        home = Path(configured).expanduser().resolve()
        if (home / "main.py").is_file() and (home / "ckpts" / "exp_inf.pth").is_file():
            return home, home / "ckpts" / "exp_inf.pth"
        return None, None

    checkpoint_override = os.environ.get("RIBODIFFUSION_CHECKPOINT")
    candidates = [
        Path(__file__).resolve().parents[1] / "repo" / "RiboDiffusion",
        Path("/data1024/macromnex/runtime/ribodiffusion_mcp/reference/RiboDiffusion"),
    ]
    for candidate in candidates:
        checkpoint = (
            Path(checkpoint_override).expanduser().resolve()
            if checkpoint_override else candidate / "ckpts" / "exp_inf.pth"
        )
        if (candidate / "main.py").is_file() and checkpoint.is_file():
            return candidate, checkpoint
    return None, None


def _read_fasta_sequences(fasta_dir):
    sequences = []
    for path in sorted(Path(fasta_dir).glob("*.fasta")):
        lines = [line.strip() for line in path.read_text().splitlines()]
        sequence = "".join(line for line in lines if line and not line.startswith(">"))
        if sequence:
            sequences.append(sequence)
    return sequences


def run_official_inference(
    pdb_file,
    output_dir,
    device="cpu",
    n_samples=1,
    sampling_steps=50,
):
    """Run the official RiboDiffusion entrypoint; never fall back to random data."""
    official_home, checkpoint = _resolve_official_home()
    if official_home is None or checkpoint is None:
        return {
            "error": (
                "Official RiboDiffusion checkpoint not available. Set "
                "RIBODIFFUSION_HOME to a checkout containing main.py and "
                "ckpts/exp_inf.pth."
            ),
            "status": "unavailable",
        }
    python = os.environ.get("RIBODIFFUSION_PYTHON") or sys.executable
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        python,
        "main.py",
        "--PDB_file", str(Path(pdb_file).resolve()),
        "--save_folder", str(output_dir.resolve()),
        "--config.eval.n_samples", str(n_samples),
        "--config.eval.sampling_steps", str(sampling_steps),
    ]
    if device == "cpu":
        cmd.extend(["--config.device", "cpu"])
    env = os.environ.copy()
    if device == "cpu":
        env["CUDA_VISIBLE_DEVICES"] = ""
    completed = subprocess.run(
        cmd,
        cwd=official_home,
        env=env,
        capture_output=True,
        text=True,
        timeout=3600,
    )
    log_path = output_dir / "official-inference.log"
    log_path.write_text(completed.stdout + completed.stderr)
    if completed.returncode != 0:
        return {
            "error": f"Official inference failed with exit code {completed.returncode}",
            "status": "failed",
            "log_file": str(log_path),
        }
    sequences = _read_fasta_sequences(output_dir / "fasta")
    if not sequences:
        return {
            "error": "Official inference exited 0 but produced no FASTA sequences",
            "status": "failed",
            "log_file": str(log_path),
        }
    return {
        "status": "success",
        "generation_mode": "official_diffusion",
        "checkpoint": str(checkpoint),
        "generated_sequences": sequences,
        "n_samples": len(sequences),
        "output_dir": str(output_dir),
        "log_file": str(log_path),
    }


def rna_inverse_folding(
    pdb_file,
    output_dir=None,
    config=None,
    n_samples=1,
    sampling_steps=None,
    device="auto",
):
    """
    Main RNA inverse folding function

    Args:
        pdb_file (str): Path to input PDB file
        output_dir (str): Output directory for results
        config (dict): Configuration parameters
        n_samples (int): Number of sequences to generate

    Returns:
        dict: Results containing generated sequences and metadata
    """
    # Setup configuration
    if config is None:
        config = get_default_config()

    # Update config with parameters
    if n_samples < 1:
        return {"error": "n_samples must be at least 1", "status": "failed"}
    config.eval.n_samples = n_samples
    if sampling_steps is not None:
        if sampling_steps < 1:
            return {"error": "sampling_steps must be at least 1", "status": "failed"}
        config.eval.sampling_steps = sampling_steps

    # Setup output directory
    if output_dir is None:
        output_dir = f"output_rna_inverse_folding"

    os.makedirs(output_dir, exist_ok=True)

    # Extract PDB ID from filename
    pdb_id = Path(pdb_file).stem

    logging.info(f"Processing PDB file: {pdb_file}")
    logging.info(f"PDB ID: {pdb_id}")

    # Process PDB to data structure
    try:
        struct_data = pdb_to_data(
            pdb_file,
            num_posenc=config.data.num_posenc,
            num_rbf=config.data.num_rbf,
            knn_num=config.data.knn_num
        )
        logging.info(f"Successfully processed PDB structure")
        logging.info(f"Sequence length: {len(struct_data['seq'])}")
        logging.info(f"Original sequence: {''.join(NUM_TO_LETTER[struct_data['seq'].numpy()])}")

    except Exception as e:
        logging.error(f"Error processing PDB file: {e}")
        return {"error": str(e), "status": "failed"}

    official_device = "cpu" if device == "cpu" else "cuda"
    result = run_official_inference(
        pdb_file,
        output_dir,
        device=official_device,
        n_samples=n_samples,
        sampling_steps=config.eval.sampling_steps,
    )
    if result["status"] != "success":
        return result

    # Save a normalized summary after successful official inference.
    results = {
        "status": "success",
        "generation_mode": result["generation_mode"],
        "checkpoint": result["checkpoint"],
        "pdb_id": pdb_id,
        "pdb_file": pdb_file,
        "sequence_length": len(struct_data['seq']),
        "original_sequence": ''.join(NUM_TO_LETTER[struct_data['seq'].numpy()]),
        "n_samples": result["n_samples"],
        "generated_sequences": result["generated_sequences"],
        "fasta_files": sorted(str(path) for path in (Path(output_dir) / "fasta").glob("*.fasta")),
        "output_dir": output_dir
    }

    original_sequence = results["original_sequence"]
    recovery_rates = [
        sum(a == b for a, b in zip(sequence, original_sequence)) / len(original_sequence)
        for sequence in results["generated_sequences"]
    ]

    results["recovery_rates"] = recovery_rates
    results["mean_recovery_rate"] = np.mean(recovery_rates)

    # Save results to JSON
    results_json_path = os.path.join(output_dir, f"{pdb_id}_results.json")
    save_results_json(results, results_json_path)
    results["results_json"] = results_json_path

    logging.info(f"Mean recovery rate: {results['mean_recovery_rate']:.4f}")
    logging.info(f"Results saved to: {output_dir}")

    return results

# =============================================================================
# COMMAND LINE INTERFACE
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="RNA Inverse Folding - Generate RNA sequences from 3D structures"
    )
    parser.add_argument(
        "pdb_file",
        help="Input PDB file containing RNA structure"
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for results (default: auto-generated)"
    )
    parser.add_argument(
        "--n-samples",
        type=int,
        default=1,
        help="Number of RNA sequences to generate (default: 1)"
    )
    parser.add_argument(
        "--config",
        default=None,
        help="JSON configuration file (optional)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument("--sampling-steps", type=int, default=None)
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Setup logging
    log_level = logging.INFO if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )

    # Validate input file
    if not os.path.exists(args.pdb_file):
        logging.error(f"PDB file not found: {args.pdb_file}")
        sys.exit(1)

    # Load configuration
    if args.config:
        with open(args.config, 'r') as f:
            config_dict = json.load(f)
        # Convert to ml_collections.ConfigDict (simplified)
        config = get_default_config()
        # Update config with loaded values (basic implementation)
        for key, value in config_dict.items():
            if hasattr(config, key):
                setattr(config, key, value)
    else:
        config = get_default_config()

    # Set random seed
    config.seed = args.seed
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    # Run RNA inverse folding
    try:
        results = rna_inverse_folding(
            pdb_file=args.pdb_file,
            output_dir=args.output_dir,
            config=config,
            n_samples=args.n_samples,
            sampling_steps=args.sampling_steps,
            device=args.device,
        )

        if results.get("status") == "success":
            print(f"✓ RNA inverse folding completed successfully")
            print(f"✓ Generated {results['n_samples']} sequences")
            print(f"✓ Mean recovery rate: {results['mean_recovery_rate']:.4f}")
            print(f"✓ Results saved to: {results['output_dir']}")
        else:
            print(f"✗ RNA inverse folding failed: {results.get('error')}")
            sys.exit(1)

    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        print(f"✗ RNA inverse folding failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
