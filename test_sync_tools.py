#!/usr/bin/env python3
"""Exercise the synchronous MCP tools through the FastMCP 4 client."""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "src" / "server.py"
DEFAULT_TEMP_ROOT = Path("/data1024/macromnex/tmp/ribodiffusion_mcp")
ALLOWED_STORAGE_ROOT = Path("/data1024").resolve()
EXPECTED_TOOLS = {
    "analyze_rna_structure",
    "cancel_job",
    "generate_rna_sequences",
    "get_example_data",
    "get_job_log",
    "get_job_result",
    "get_job_status",
    "inverse_fold_rna_minimal",
    "list_jobs",
    "submit_batch_inverse_folding",
    "submit_batch_structure_analysis",
    "submit_rna_inverse_folding",
    "submit_sequence_generation",
    "validate_pdb_file",
}


def normalize_result(result):
    if getattr(result, "structured_content", None) is not None:
        return result.structured_content
    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")
    return result


def resolve_temp_root() -> Path:
    root = Path(
        os.environ.get("RIBODIFFUSION_TMP_ROOT", str(DEFAULT_TEMP_ROOT))
    ).expanduser().resolve()
    if not root.is_relative_to(ALLOWED_STORAGE_ROOT):
        raise ValueError(f"temporary root must be under /data1024: {root}")
    root.mkdir(parents=True, exist_ok=True)
    return root


async def main() -> int:
    temp_root = resolve_temp_root()
    temporary_root = Path(
        tempfile.mkdtemp(prefix="ribodiffusion-sync-", dir=temp_root)
    )
    atexit.register(shutil.rmtree, temporary_root, ignore_errors=True)
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "RIBODIFFUSION_JOBS_DIR": str(temporary_root / "jobs"),
            "TMPDIR": str(temporary_root),
        }
    )
    transport = StdioTransport(
        command=sys.executable,
        args=[str(SERVER)],
        cwd=str(ROOT),
        env=env,
    )
    checks = []
    sample = os.environ.get(
        "RIBODIFFUSION_TEST_PDB",
        str(ROOT / "examples" / "data" / "sample_rna.pdb"),
    )

    async with Client(transport, timeout=120) as client:
        tools = await client.list_tools()
        tool_names = {tool.name for tool in tools}
        if tool_names != EXPECTED_TOOLS:
            print(f"Tool discovery mismatch: {sorted(tool_names)}", file=sys.stderr)
            return 1

        async def run_check(name: str, tool: str, arguments: dict, validate) -> None:
            print(f"Testing {name}...")
            try:
                result = normalize_result(
                    await client.call_tool(
                        tool, arguments, raise_on_error=False
                    )
                )
                if validate(result):
                    checks.append(True)
                    print(f"PASS {name}")
                    print(json.dumps(result, indent=2, default=str))
                else:
                    checks.append(False)
                    print(f"FAIL {name}: unexpected payload {result}", file=sys.stderr)
            except Exception as exc:
                checks.append(False)
                print(f"FAIL {name}: {type(exc).__name__}: {exc}", file=sys.stderr)

        await run_check(
            "validate_pdb_file",
            "validate_pdb_file",
            {"pdb_file": sample},
            lambda result: result.get("status") == "success"
            and result.get("rna_residues") == 2,
        )
        await run_check(
            "get_example_data",
            "get_example_data",
            {},
            lambda result: result.get("status") == "success"
            and bool(result.get("files")),
        )
        await run_check(
            "analyze_rna_structure",
            "analyze_rna_structure",
            {
                "pdb_file": sample,
                "output_file": str(temporary_root / "analysis"),
                "compute_contacts": True,
                "compute_secondary_structure": False,
            },
            lambda result: result.get("status") == "success",
        )
        await run_check(
            "generate_rna_sequences",
            "generate_rna_sequences",
            {
                "num_sequences": 3,
                "sequence_length": 20,
                "output_file": str(temporary_root / "sequences"),
            },
            lambda result: result.get("status") == "success"
            and len(result.get("sequences", [])) == 3,
        )
        await run_check(
            "inverse_fold_rna_minimal",
            "inverse_fold_rna_minimal",
            {
                "pdb_file": sample,
                "n_samples": 2,
                "temperature": 1.0,
                "output_file": str(temporary_root / "inverse"),
            },
            lambda result: len(result.get("generated_sequences", [])) == 2
            and result.get("generation_mode") == "heuristic_mock",
        )

    passed = sum(checks)
    print(f"\nResults: {passed}/{len(checks)} tests passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
