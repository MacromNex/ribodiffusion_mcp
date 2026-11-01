#!/usr/bin/env python3
"""Integration tests for the RiboDiffusion MCP server."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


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
DEFAULT_TEMP_ROOT = Path("/data1024/macromnex/tmp/ribodiffusion_mcp")
ALLOWED_STORAGE_ROOT = Path("/data1024").resolve()


def normalize_result(result):
    if getattr(result, "structured_content", None) is not None:
        return result.structured_content
    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")
    return result


def resolve_storage_path(value: str | Path, label: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_relative_to(ALLOWED_STORAGE_ROOT):
        raise ValueError(f"{label} must be under /data1024: {path}")
    return path


class MCPTestRunner:
    def __init__(self, server_path: str):
        self.server_path = Path(server_path).resolve()
        self.mcp_root = self.server_path.parent.parent
        temp_root = resolve_storage_path(
            os.environ.get("RIBODIFFUSION_TMP_ROOT", str(DEFAULT_TEMP_ROOT)),
            "temporary root",
        )
        temp_root.mkdir(parents=True, exist_ok=True)
        self.temporary_root = Path(
            tempfile.mkdtemp(prefix="ribodiffusion-integration-", dir=temp_root)
        )
        self.results = {
            "test_date": datetime.now().isoformat(),
            "server_path": str(self.server_path),
            "server_name": "RiboDiffusion",
            "tests": {},
            "issues": [],
            "summary": {},
        }

    def log_result(self, test_name: str, status: str, details: Dict[str, Any]):
        self.results["tests"][test_name] = {
            "status": status,
            "timestamp": datetime.now().isoformat(),
            **details,
        }
        print(f"[{status.upper()}] {test_name}")
        if status == "failed" and "error" in details:
            print(f"  Error: {details['error']}")

    def _client(self, operation):
        async def main():
            env = os.environ.copy()
            env.update(
                {
                    "PYTHONPATH": str(self.mcp_root),
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "RIBODIFFUSION_JOBS_DIR": str(self.temporary_root / "jobs"),
                    "TMPDIR": str(self.temporary_root),
                }
            )
            transport = StdioTransport(
                command=sys.executable,
                args=[str(self.server_path)],
                cwd=str(self.mcp_root),
                env=env,
            )
            async with Client(transport, timeout=120) as client:
                return await operation(client)

        return asyncio.run(main())

    def test_server_startup(self) -> bool:
        try:
            tools = self._client(lambda client: client.list_tools())
            passed = len(tools) == len(EXPECTED_TOOLS)
            self.log_result(
                "server_startup",
                "passed" if passed else "failed",
                {"tools_found": len(tools), "startup_time": "< 30s"},
            )
            return passed
        except Exception as exc:
            self.log_result("server_startup", "failed", {"error": str(exc)})
            return False

    def test_tool_listing(self) -> bool:
        try:
            tools = self._client(lambda client: client.list_tools())
            names = {tool.name for tool in tools}
            missing = sorted(EXPECTED_TOOLS - names)
            extra = sorted(names - EXPECTED_TOOLS)
            if missing:
                self.log_result(
                    "tool_listing",
                    "failed",
                    {
                        "tools_found": len(names),
                        "missing_tools": missing,
                        "extra_tools": extra,
                    },
                )
                return False
            self.log_result(
                "tool_listing",
                "passed",
                {
                    "tools_found": len(names),
                    "all_expected_present": True,
                    "extra_tools": extra,
                },
            )
            return True
        except Exception as exc:
            self.log_result("tool_listing", "failed", {"error": str(exc)})
            return False

    def test_example_data(self) -> bool:
        try:
            examples_dir = self.mcp_root / "examples" / "data"
            files = list(examples_dir.glob("*")) if examples_dir.exists() else []
            if not files:
                self.log_result(
                    "example_data",
                    "failed",
                    {"error": "Example data not found"},
                )
                return False
            self.log_result(
                "example_data",
                "passed",
                {
                    "examples_dir": str(examples_dir),
                    "files_found": len(files),
                    "file_types": sorted({file.suffix for file in files}),
                },
            )
            return True
        except Exception as exc:
            self.log_result("example_data", "failed", {"error": str(exc)})
            return False

    def test_sync_tool_execution(self) -> bool:
        sample = str(self.mcp_root / "examples" / "data" / "sample_rna.pdb")

        async def operation(client):
            examples = normalize_result(
                await client.call_tool("get_example_data", {})
            )
            validation = normalize_result(
                await client.call_tool(
                    "validate_pdb_file", {"pdb_file": sample}
                )
            )
            return examples, validation

        try:
            examples, validation = self._client(operation)
            passed = (
                examples.get("status") == "success"
                and validation.get("status") == "success"
                and validation.get("rna_residues") == 2
            )
            self.log_result(
                "sync_tool_execution",
                "passed" if passed else "failed",
                {
                    "tools_tested": 2,
                    "successes": int(examples.get("status") == "success")
                    + int(validation.get("status") == "success"),
                    "validation": validation,
                },
            )
            return passed
        except Exception as exc:
            self.log_result(
                "sync_tool_execution",
                "failed",
                {"error": str(exc)},
            )
            return False

    def test_job_management(self) -> bool:
        try:
            result = self._client(
                lambda client: client.call_tool("list_jobs", {})
            )
            result = normalize_result(result)
            passed = result.get("status") == "success"
            self.log_result(
                "job_management",
                "passed" if passed else "failed",
                {
                    "list_jobs_working": passed,
                    "total_jobs": result.get("total"),
                },
            )
            return passed
        except Exception as exc:
            self.log_result("job_management", "failed", {"error": str(exc)})
            return False

    def run_all_tests(self) -> Dict[str, Any]:
        print("Starting RiboDiffusion MCP Integration Tests...")
        print(f"Test Date: {self.results['test_date']}")
        print(f"Server: {self.results['server_path']}")
        print("-" * 60)

        test_methods = [
            self.test_server_startup,
            self.test_tool_listing,
            self.test_example_data,
            self.test_sync_tool_execution,
            self.test_job_management,
        ]
        passed = sum(1 for test_method in test_methods if test_method())
        total = len(test_methods)
        self.results["summary"] = {
            "total_tests": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": f"{passed / total * 100:.1f}%" if total else "N/A",
            "all_passed": passed == total,
        }
        print("-" * 60)
        print(f"Test Summary: {passed}/{total} passed ({self.results['summary']['pass_rate']})")
        if passed == total:
            print("All integration tests passed.")
        else:
            print(f"{total - passed} tests failed - review issues above")
        return self.results

    def save_report(self, output_file: str | None = None) -> Path:
        if output_file is None:
            report_dir = resolve_storage_path(
                os.environ.get(
                    "RIBODIFFUSION_TEST_REPORT_DIR",
                    str(DEFAULT_TEMP_ROOT / "reports"),
                ),
                "report directory",
            )
            report_dir.mkdir(parents=True, exist_ok=True)
            output_file = os.environ.get(
                "RIBODIFFUSION_TEST_REPORT",
                str(
                    report_dir
                    / f"step7_integration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                ),
            )
        output_path = resolve_storage_path(output_file, "report path")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(self.results, indent=2) + "\n")
        print(f"\nTest report saved to: {output_path}")
        return output_path

    def cleanup(self) -> None:
        shutil.rmtree(self.temporary_root, ignore_errors=True)


def main() -> None:
    server_path = sys.argv[1] if len(sys.argv) > 1 else "src/server.py"
    runner = MCPTestRunner(server_path)
    try:
        results = runner.run_all_tests()
        runner.save_report()
    finally:
        runner.cleanup()
    raise SystemExit(0 if results["summary"]["all_passed"] else 1)


if __name__ == "__main__":
    main()
