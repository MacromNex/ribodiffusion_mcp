#!/usr/bin/env python3
"""Test the synchronous MCP tool functions directly."""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

temp_parent = Path(
    os.environ.get(
        "RIBODIFFUSION_TMP_ROOT",
        "/data1024/macromnex/tmp/ribodiffusion_mcp",
    )
)
temp_parent.mkdir(parents=True, exist_ok=True)
temporary_root = Path(
    tempfile.mkdtemp(
        prefix="ribodiffusion-tools-",
        dir=temp_parent,
    )
)
atexit.register(shutil.rmtree, temporary_root, ignore_errors=True)
os.environ.setdefault(
    "RIBODIFFUSION_JOBS_DIR", str(temporary_root / "jobs")
)


def test_validate_pdb_tool() -> bool:
    from server import validate_pdb_file

    result = validate_pdb_file(str(temporary_root / "missing.pdb"))
    passed = result.get("status") == "error"
    print(f"{'PASS' if passed else 'FAIL'} validate_pdb_file: {result.get('status')}")
    return passed


def test_get_example_data_tool() -> bool:
    from server import get_example_data

    result = get_example_data()
    passed = result.get("status") == "success" and bool(result.get("files"))
    print(f"{'PASS' if passed else 'FAIL'} get_example_data")
    return passed


def test_generate_rna_sequences_tool() -> bool:
    from server import generate_rna_sequences

    result = generate_rna_sequences(
        num_sequences=2,
        sequence_length=10,
        output_file=str(temporary_root / "generated"),
    )
    passed = (
        result.get("status") == "success"
        and len(result.get("sequences", [])) == 2
    )
    print(f"{'PASS' if passed else 'FAIL'} generate_rna_sequences")
    return passed


def test_inverse_fold_minimal_tool() -> bool:
    from server import inverse_fold_rna_minimal

    result = inverse_fold_rna_minimal(
        str(ROOT / "examples" / "data" / "sample_rna.pdb"),
        n_samples=1,
        output_file=str(temporary_root / "inverse"),
    )
    passed = (
        len(result.get("generated_sequences", [])) == 1
        and result.get("generation_mode") == "heuristic_mock"
    )
    print(f"{'PASS' if passed else 'FAIL'} inverse_fold_rna_minimal")
    return passed


def test_job_management_tools() -> bool:
    from server import list_jobs

    result = list_jobs()
    passed = result.get("status") == "success" and "total" in result
    print(f"{'PASS' if passed else 'FAIL'} list_jobs")
    return passed


def main() -> int:
    tests = [
        test_validate_pdb_tool,
        test_get_example_data_tool,
        test_generate_rna_sequences_tool,
        test_inverse_fold_minimal_tool,
        test_job_management_tools,
    ]
    passed = sum(1 for test in tests if test())
    print(f"\nResults: {passed}/{len(tests)} tool tests passed")
    return 0 if passed == len(tests) else 1


if __name__ == "__main__":
    raise SystemExit(main())
