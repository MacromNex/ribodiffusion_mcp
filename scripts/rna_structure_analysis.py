#!/usr/bin/env python3
"""
RNA Structure Analysis - Analyze RNA structures from PDB files

This script analyzes RNA structures from PDB files, extracting geometric features,
computing structural properties, and generating detailed reports about the RNA structure.

Dependencies (minimized):
- numpy
- biopython
- torch (optional, for geometric computations)
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Core imports
import numpy as np
from Bio.PDB.PDBParser import PDBParser

# Optional torch import for enhanced geometric computations
try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logging.warning("PyTorch not available - using NumPy-only implementations")

# =============================================================================
# CONFIGURATION
# =============================================================================

def get_default_config():
    """Get default configuration for RNA structure analysis"""
    config = {
        "analysis": {
            "compute_distances": True,
            "compute_angles": True,
            "compute_torsions": False,
            "compute_secondary_structure": False,
            "compute_contacts": True
        },
        "structure": {
            "max_distance": 20.0,
            "contact_threshold": 4.5,
            "backbone_atoms": ["C4'", "C1'", "P"],
            "base_atoms": {
                "A": "N9", "G": "N9",
                "C": "N1", "U": "N1"
            }
        },
        "output": {
            "save_coordinates": True,
            "save_distances": True,
            "save_statistics": True,
            "save_plots": False  # Requires matplotlib
        },
        "processing": {
            "remove_water": True,
            "remove_hetero": False,
            "chain_selection": None  # None for all chains
        }
    }
    return config

# =============================================================================
# RNA SEQUENCE AND STRUCTURE UTILITIES
# =============================================================================

# RNA nucleotide mapping
STANDARD_NUCLEOTIDES = ['A', 'G', 'C', 'U', 'T']  # Include T for DNA-like entries
PURINE_BASES = ['A', 'G']
PYRIMIDINE_BASES = ['C', 'U', 'T']

def normalize_vector(vec):
    """Normalize a vector, handling zero vectors"""
    norm = np.linalg.norm(vec)
    if norm < 1e-10:
        return vec
    return vec / norm

def calculate_distance(p1, p2):
    """Calculate Euclidean distance between two points"""
    return np.linalg.norm(p1 - p2)

def calculate_angle(p1, p2, p3):
    """Calculate angle at p2 formed by p1-p2-p3"""
    v1 = p1 - p2
    v2 = p3 - p2

    cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
    cos_angle = np.clip(cos_angle, -1.0, 1.0)

    return np.arccos(cos_angle) * 180.0 / np.pi

def calculate_torsion(p1, p2, p3, p4):
    """Calculate torsion angle p1-p2-p3-p4"""
    # Vectors
    v1 = p2 - p1
    v2 = p3 - p2
    v3 = p4 - p3

    # Normal vectors
    n1 = np.cross(v1, v2)
    n2 = np.cross(v2, v3)

    # Handle zero cross products
    if np.linalg.norm(n1) < 1e-10 or np.linalg.norm(n2) < 1e-10:
        return 0.0

    n1 = normalize_vector(n1)
    n2 = normalize_vector(n2)

    # Calculate torsion
    cos_torsion = np.dot(n1, n2)
    sin_torsion = np.dot(np.cross(n1, n2), normalize_vector(v2))

    torsion = np.arctan2(sin_torsion, cos_torsion) * 180.0 / np.pi
    return torsion

# =============================================================================
# PDB PARSING AND STRUCTURE EXTRACTION
# =============================================================================

def extract_rna_structure(pdb_path, chain_id=None):
    """Extract RNA structure information from PDB file"""
    parser = PDBParser(QUIET=True)

    try:
        structure = parser.get_structure("RNA", pdb_path)
    except Exception as e:
        raise ValueError(f"Error parsing PDB file: {e}")

    rna_data = {
        "residues": [],
        "coordinates": {},
        "sequence": "",
        "chains": {}
    }

    # One model only: concatenating alternate models mixes unrelated conformers.
    model = next(iter(structure))
    for chain in model:
        if chain_id is not None and chain.id != chain_id:
            continue

        chain_data = {
            "residues": [],
            "sequence": "",
            "coordinates": {}
        }

        for residue in chain:
            # Skip water and other hetero atoms
            if residue.id[0] != ' ':
                continue

            resname = residue.resname.strip()

            # Check if it's an RNA nucleotide
            if resname not in STANDARD_NUCLEOTIDES:
                continue

            resnum = residue.id[1]
            insertion = residue.id[2]

            res_info = {
                "chain": chain.id,
                "resnum": resnum,
                "insertion": insertion,
                "resname": resname,
                "atoms": {}
            }

            # Extract atom coordinates
            for atom in residue:
                atom_name = atom.name
                coord = atom.coord
                res_info["atoms"][atom_name] = coord.copy()

            chain_data["residues"].append(res_info)
            chain_data["sequence"] += resname

            # Store in main data structure
            rna_data["residues"].append(res_info)

        if len(chain_data["residues"]) > 0:
            rna_data["chains"][chain.id] = chain_data
            rna_data["sequence"] += chain_data["sequence"]

    return rna_data

def extract_backbone_coordinates(rna_data, atom_names=["C4'", "C1'", "P"]):
    """Extract backbone atom coordinates"""
    backbone_coords = {}

    for atom_name in atom_names:
        coords = []
        for residue in rna_data["residues"]:
            if atom_name in residue["atoms"]:
                coords.append(residue["atoms"][atom_name])
            else:
                coords.append(None)  # Missing atom
        backbone_coords[atom_name] = coords

    return backbone_coords

def extract_base_coordinates(rna_data):
    """Extract base-specific atom coordinates (N9 for purines, N1 for pyrimidines)"""
    base_coords = []
    base_atoms = {"A": "N9", "G": "N9", "C": "N1", "U": "N1", "T": "N1"}

    for residue in rna_data["residues"]:
        resname = residue["resname"]
        if resname in base_atoms:
            atom_name = base_atoms[resname]
            if atom_name in residue["atoms"]:
                base_coords.append(residue["atoms"][atom_name])
            else:
                base_coords.append(None)
        else:
            base_coords.append(None)

    return base_coords

# =============================================================================
# STRUCTURAL ANALYSIS FUNCTIONS
# =============================================================================

def analyze_distances(rna_data, config):
    """Analyze inter-residue distances"""
    base_coords = extract_base_coordinates(rna_data)
    valid_coords = [(i, coord) for i, coord in enumerate(base_coords) if coord is not None]

    distance_matrix = np.full((len(rna_data["residues"]), len(rna_data["residues"])), np.inf)

    for i, (idx1, coord1) in enumerate(valid_coords):
        for j, (idx2, coord2) in enumerate(valid_coords):
            if i <= j:
                continue
            dist = calculate_distance(coord1, coord2)
            distance_matrix[idx1, idx2] = dist
            distance_matrix[idx2, idx1] = dist

    return {
        "distance_matrix": distance_matrix,
        "mean_distance": np.mean(distance_matrix[distance_matrix != np.inf]),
        "min_distance": np.min(distance_matrix[distance_matrix != np.inf]),
        "max_distance": np.max(distance_matrix[distance_matrix != np.inf])
    }

def analyze_backbone_geometry(rna_data, config):
    """Analyze backbone geometry (angles and torsions)"""
    backbone = extract_backbone_coordinates(rna_data, ["C4'", "C1'", "P"])
    c4_coords = [c for c in backbone["C4'"] if c is not None]

    if len(c4_coords) < 3:
        return {"angles": [], "torsions": [], "error": "Insufficient backbone atoms"}

    # Calculate bond angles
    angles = []
    for i in range(len(c4_coords) - 2):
        angle = calculate_angle(c4_coords[i], c4_coords[i+1], c4_coords[i+2])
        angles.append(angle)

    # Calculate torsion angles
    torsions = []
    for i in range(len(c4_coords) - 3):
        torsion = calculate_torsion(c4_coords[i], c4_coords[i+1], c4_coords[i+2], c4_coords[i+3])
        torsions.append(torsion)

    return {
        "angles": angles,
        "torsions": torsions,
        "mean_angle": np.mean(angles) if angles else 0,
        "std_angle": np.std(angles) if angles else 0,
        "mean_torsion": np.mean(torsions) if torsions else 0,
        "std_torsion": np.std(torsions) if torsions else 0
    }

def analyze_contacts(rna_data, config):
    """Analyze inter-residue contacts"""
    threshold = config["structure"]["contact_threshold"]
    base_coords = extract_base_coordinates(rna_data)
    valid_coords = [(i, coord) for i, coord in enumerate(base_coords) if coord is not None]

    contacts = []
    contact_matrix = np.zeros((len(rna_data["residues"]), len(rna_data["residues"])))

    for i, (idx1, coord1) in enumerate(valid_coords):
        for idx2, coord2 in valid_coords[i + 1:]:
            if abs(idx1 - idx2) <= 2:  # Skip adjacent residues
                continue

            dist = calculate_distance(coord1, coord2)
            if dist <= threshold:
                contacts.append((idx1, idx2, float(dist)))
                contact_matrix[idx1, idx2] = 1
                contact_matrix[idx2, idx1] = 1

    return {
        "contacts": contacts,
        "contact_matrix": contact_matrix,
        "num_contacts": len(contacts),
        "contact_density": (
            len(contacts) / (len(valid_coords) * (len(valid_coords) - 1) / 2)
            if len(valid_coords) > 1 else 0.0
        )
    }

def compute_structure_statistics(rna_data, config):
    """Compute overall structure statistics"""
    sequence = rna_data["sequence"]

    stats = {
        "total_residues": len(rna_data["residues"]),
        "sequence_length": len(sequence),
        "composition": {
            "A": sequence.count("A"),
            "G": sequence.count("G"),
            "C": sequence.count("C"),
            "U": sequence.count("U"),
            "T": sequence.count("T")
        },
        "gc_content": (sequence.count("G") + sequence.count("C")) / len(sequence) if sequence else 0,
        "purine_content": (sequence.count("A") + sequence.count("G")) / len(sequence) if sequence else 0,
        "chains": list(rna_data["chains"].keys()),
        "num_chains": len(rna_data["chains"])
    }

    # Add chain-specific statistics
    stats["chain_details"] = {}
    for chain_id, chain_data in rna_data["chains"].items():
        chain_seq = chain_data["sequence"]
        stats["chain_details"][chain_id] = {
            "length": len(chain_seq),
            "sequence": chain_seq,
            "composition": {
                "A": chain_seq.count("A"),
                "G": chain_seq.count("G"),
                "C": chain_seq.count("C"),
                "U": chain_seq.count("U"),
                "T": chain_seq.count("T")
            }
        }

    return stats

# =============================================================================
# MAIN ANALYSIS FUNCTION
# =============================================================================

def analyze_rna_structure(
    pdb_file,
    output_dir=None,
    config=None,
    chain_id=None,
    compute_contacts=None,
    compute_secondary_structure=None,
):
    """
    Main RNA structure analysis function

    Args:
        pdb_file (str): Path to input PDB file
        output_dir (str): Output directory for results
        config (dict): Configuration parameters
        chain_id (str): Specific chain to analyze (None for all)

    Returns:
        dict: Analysis results
    """
    # Setup configuration
    if config is None:
        config = get_default_config()
    if not os.path.isfile(pdb_file):
        raise FileNotFoundError(f"PDB file not found: {pdb_file}")
    if compute_contacts is not None:
        config["analysis"]["compute_contacts"] = bool(compute_contacts)
    if compute_secondary_structure:
        raise ValueError(
            "secondary structure prediction is not implemented; "
            "set compute_secondary_structure=False."
        )

    # Setup output directory
    if output_dir is None:
        output_dir = f"output_rna_structure_analysis"

    os.makedirs(output_dir, exist_ok=True)

    # Extract PDB ID from filename
    pdb_id = Path(pdb_file).stem

    logging.info(f"Analyzing PDB file: {pdb_file}")
    logging.info(f"PDB ID: {pdb_id}")

    # Extract RNA structure data
    try:
        rna_data = extract_rna_structure(pdb_file, chain_id)
        logging.info(f"Successfully extracted RNA structure data")
        logging.info(f"Found {len(rna_data['residues'])} residues")
        logging.info(f"Sequence: {rna_data['sequence']}")

    except Exception as e:
        logging.error(f"Error extracting RNA structure: {e}")
        return {"error": str(e), "status": "failed"}

    if len(rna_data["residues"]) == 0:
        logging.error("No RNA residues found in PDB file")
        return {"error": "No RNA residues found", "status": "failed"}

    # Initialize results
    results = {
        "status": "success",
        "pdb_id": pdb_id,
        "pdb_file": pdb_file,
        "chain_id": chain_id,
        "output_dir": output_dir
    }

    # Compute basic statistics
    try:
        stats = compute_structure_statistics(rna_data, config)
        results["statistics"] = stats
        logging.info(f"Computed structure statistics")

    except Exception as e:
        logging.error(f"Error computing statistics: {e}")
        results["statistics_error"] = str(e)

    # Analyze distances
    if config["analysis"]["compute_distances"]:
        try:
            distance_analysis = analyze_distances(rna_data, config)
            results["distances"] = distance_analysis
            logging.info(f"Computed distance analysis")

        except Exception as e:
            logging.error(f"Error computing distances: {e}")
            results["distances_error"] = str(e)

    # Analyze backbone geometry
    if config["analysis"]["compute_angles"]:
        try:
            geometry_analysis = analyze_backbone_geometry(rna_data, config)
            results["geometry"] = geometry_analysis
            logging.info(f"Computed backbone geometry")

        except Exception as e:
            logging.error(f"Error computing geometry: {e}")
            results["geometry_error"] = str(e)

    # Analyze contacts
    if config["analysis"]["compute_contacts"]:
        try:
            contact_analysis = analyze_contacts(rna_data, config)
            results["contacts"] = contact_analysis
            logging.info(f"Computed contact analysis")

        except Exception as e:
            logging.error(f"Error computing contacts: {e}")
            results["contacts_error"] = str(e)

    # Save coordinates if requested
    if config["output"]["save_coordinates"]:
        try:
            coords_file = os.path.join(output_dir, f"{pdb_id}_coordinates.json")

            # Prepare coordinate data for serialization
            coord_data = {
                "sequence": rna_data["sequence"],
                "residues": []
            }

            for res in rna_data["residues"]:
                res_data = {
                    "chain": res["chain"],
                    "resnum": res["resnum"],
                    "resname": res["resname"],
                    "atoms": {}
                }
                for atom_name, coord in res["atoms"].items():
                    res_data["atoms"][atom_name] = coord.tolist()
                coord_data["residues"].append(res_data)

            with open(coords_file, 'w') as f:
                json.dump(coord_data, f, indent=2)

            results["coordinates_file"] = coords_file

        except Exception as e:
            logging.error(f"Error saving coordinates: {e}")

    # Save main results to JSON
    results_file = os.path.join(output_dir, f"{pdb_id}_analysis.json")

    # Convert numpy arrays to lists for JSON serialization
    def convert_for_json(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.generic):
            return obj.item()
        elif isinstance(obj, dict):
            return {k: convert_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_for_json(v) for v in obj]
        else:
            return obj

    results_json = convert_for_json(results)

    with open(results_file, 'w') as f:
        json.dump(results_json, f, indent=2)

    results["results_file"] = results_file

    logging.info(f"Analysis completed successfully")
    logging.info(f"Results saved to: {output_dir}")

    return results

# =============================================================================
# COMMAND LINE INTERFACE
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="RNA Structure Analysis - Analyze RNA structures from PDB files"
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
        "--chain",
        default=None,
        help="Specific chain to analyze (default: all chains)"
    )
    parser.add_argument(
        "--config",
        default=None,
        help="JSON configuration file (optional)"
    )
    parser.add_argument(
        "--contact-threshold",
        type=float,
        default=4.5,
        help="Distance threshold for contacts in Angstroms (default: 4.5)"
    )
    parser.add_argument(
        "--compute-contacts",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Compute inter-residue contacts"
    )
    parser.add_argument(
        "--compute-secondary-structure",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Request secondary-structure prediction (currently unsupported)"
    )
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
            config = json.load(f)
    else:
        config = get_default_config()

    # Update contact threshold if provided
    if args.contact_threshold:
        config["structure"]["contact_threshold"] = args.contact_threshold

    # Run RNA structure analysis
    try:
        results = analyze_rna_structure(
            pdb_file=args.pdb_file,
            output_dir=args.output_dir,
            config=config,
            chain_id=args.chain,
            compute_contacts=args.compute_contacts,
            compute_secondary_structure=args.compute_secondary_structure,
        )

        if results.get("status") == "success":
            print(f"✓ RNA structure analysis completed successfully")
            print(f"✓ Analyzed {results['statistics']['total_residues']} residues")
            print(f"✓ Sequence length: {results['statistics']['sequence_length']}")
            print(f"✓ GC content: {results['statistics']['gc_content']:.2%}")
            if "contacts" in results:
                print(f"✓ Found {results['contacts']['num_contacts']} contacts")
            print(f"✓ Results saved to: {results['output_dir']}")
        else:
            print(f"✗ RNA structure analysis failed: {results.get('error')}")
            sys.exit(1)

    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        print(f"✗ RNA structure analysis failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
