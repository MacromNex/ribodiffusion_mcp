#!/usr/bin/env python3
"""
Automated integration test runner for RiboDiffusion MCP server.
"""

import asyncio
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

class MCPTestRunner:
    def __init__(self, server_path: str):
        self.server_path = Path(server_path)
        self.mcp_root = self.server_path.parent.parent
        self.results = {
            "test_date": datetime.now().isoformat(),
            "server_path": str(server_path),
            "server_name": "RiboDiffusion",
            "tests": {},
            "issues": [],
            "summary": {}
        }

    def log_result(self, test_name: str, status: str, details: Dict[str, Any]):
        """Log test result."""
        self.results["tests"][test_name] = {
            "status": status,
            "timestamp": datetime.now().isoformat(),
            **details
        }
        print(f"[{status.upper()}] {test_name}")
        if status == "failed" and "error" in details:
            print(f"  Error: {details['error']}")

    def test_server_startup(self) -> bool:
        """Test that server starts and imports without errors."""
        try:
            # Test server imports
            cmd = [
                sys.executable, "-c",
                f"import sys; sys.path.insert(0, '{self.mcp_root}'); "
                f"from src.server import mcp; print(f'Server loaded with {{len(await mcp.get_tools())}} tools')"
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=self.mcp_root)

            if result.returncode == 0:
                self.log_result("server_startup", "passed", {
                    "output": result.stdout.strip(),
                    "startup_time": "< 30s"
                })
                return True
            else:
                self.log_result("server_startup", "failed", {
                    "error": result.stderr,
                    "stdout": result.stdout,
                    "return_code": result.returncode
                })
                return False

        except subprocess.TimeoutExpired:
            self.log_result("server_startup", "failed", {"error": "Server startup timeout (> 30s)"})
            return False
        except Exception as e:
            self.log_result("server_startup", "failed", {"error": str(e)})
            return False

    def test_tool_listing(self) -> bool:
        """Test that all expected tools are available."""
        try:
            cmd = [
                sys.executable, "-c",
                f"import sys, asyncio; sys.path.insert(0, '{self.mcp_root}'); "
                f"from src.server import mcp; "
                f"async def main(): tools = await mcp.get_tools(); print(json.dumps(list(tools.keys()))); "
                f"asyncio.run(main())"
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=self.mcp_root)

            if result.returncode == 0:
                tools = json.loads(result.stdout.strip())
                expected_tools = [
                    "get_job_status", "get_job_result", "get_job_log", "cancel_job", "list_jobs",
                    "analyze_rna_structure", "generate_rna_sequences", "inverse_fold_rna_minimal",
                    "submit_rna_inverse_folding", "submit_sequence_generation",
                    "submit_batch_structure_analysis", "submit_batch_inverse_folding",
                    "validate_pdb_file", "get_example_data"
                ]

                missing = [tool for tool in expected_tools if tool not in tools]
                extra = [tool for tool in tools if tool not in expected_tools]

                if not missing:
                    self.log_result("tool_listing", "passed", {
                        "tools_found": len(tools),
                        "all_expected_present": True,
                        "extra_tools": extra
                    })
                    return True
                else:
                    self.log_result("tool_listing", "failed", {
                        "tools_found": len(tools),
                        "missing_tools": missing,
                        "extra_tools": extra
                    })
                    return False
            else:
                self.log_result("tool_listing", "failed", {
                    "error": result.stderr,
                    "return_code": result.returncode
                })
                return False

        except Exception as e:
            self.log_result("tool_listing", "failed", {"error": str(e)})
            return False

    def test_example_data(self) -> bool:
        """Test that example data is accessible."""
        try:
            examples_dir = self.mcp_root / "examples" / "data"
            if not examples_dir.exists():
                self.log_result("example_data", "failed", {"error": "Examples directory not found"})
                return False

            files = list(examples_dir.glob("*"))
            if not files:
                self.log_result("example_data", "failed", {"error": "No example files found"})
                return False

            self.log_result("example_data", "passed", {
                "examples_dir": str(examples_dir),
                "files_found": len(files),
                "file_types": list(set(f.suffix for f in files))
            })
            return True

        except Exception as e:
            self.log_result("example_data", "failed", {"error": str(e)})
            return False

    def test_sync_tool_execution(self) -> bool:
        """Test execution of synchronous tools."""
        try:
            # Create test script for tool execution
            test_script = f"""
import sys
sys.path.insert(0, '{self.mcp_root}')
from src.server import mcp
import json

# Test get_example_data tool
try:
    result = mcp.get_tool('get_example_data').func()
    print("TOOL_SUCCESS: get_example_data", json.dumps(result))
except Exception as e:
    print("TOOL_ERROR: get_example_data", str(e))

# Test validate_pdb_file with test file
try:
    pdb_file = '{self.mcp_root / "examples" / "data" / "sample_rna.pdb"}'
    result = mcp.get_tool('validate_pdb_file').func(pdb_file)
    print("TOOL_SUCCESS: validate_pdb_file", json.dumps(result))
except Exception as e:
    print("TOOL_ERROR: validate_pdb_file", str(e))
"""

            result = subprocess.run(
                [sys.executable, "-c", test_script],
                capture_output=True, text=True, timeout=60,
                cwd=self.mcp_root
            )

            if result.returncode == 0:
                successes = [line for line in result.stdout.split('\n') if line.startswith('TOOL_SUCCESS:')]
                errors = [line for line in result.stdout.split('\n') if line.startswith('TOOL_ERROR:')]

                self.log_result("sync_tool_execution", "passed" if not errors else "partial", {
                    "tools_tested": len(successes) + len(errors),
                    "successes": len(successes),
                    "errors": len(errors),
                    "error_details": errors if errors else None
                })
                return len(errors) == 0
            else:
                self.log_result("sync_tool_execution", "failed", {
                    "error": result.stderr,
                    "stdout": result.stdout
                })
                return False

        except Exception as e:
            self.log_result("sync_tool_execution", "failed", {"error": str(e)})
            return False

    def test_job_management(self) -> bool:
        """Test job management functionality."""
        try:
            # Test job listing
            cmd = [
                sys.executable, "-c",
                f"import sys; sys.path.insert(0, '{self.mcp_root}'); "
                f"from src.server import mcp; "
                f"result = mcp.get_tool('list_jobs').func(); "
                f"print('Jobs listed successfully:', result.get('status', 'unknown'))"
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=self.mcp_root)

            if result.returncode == 0 and "successfully" in result.stdout:
                self.log_result("job_management", "passed", {
                    "list_jobs_working": True,
                    "output": result.stdout.strip()
                })
                return True
            else:
                self.log_result("job_management", "failed", {
                    "error": result.stderr or "Unexpected output",
                    "stdout": result.stdout
                })
                return False

        except Exception as e:
            self.log_result("job_management", "failed", {"error": str(e)})
            return False

    def run_all_tests(self) -> Dict[str, Any]:
        """Run all integration tests."""
        print(f"Starting RiboDiffusion MCP Integration Tests...")
        print(f"Test Date: {self.results['test_date']}")
        print(f"Server: {self.results['server_path']}")
        print("-" * 60)

        # Run tests in order
        test_methods = [
            self.test_server_startup,
            self.test_tool_listing,
            self.test_example_data,
            self.test_sync_tool_execution,
            self.test_job_management
        ]

        passed = 0
        for test_method in test_methods:
            if test_method():
                passed += 1

        # Generate summary
        total = len(test_methods)
        self.results["summary"] = {
            "total_tests": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": f"{passed/total*100:.1f}%" if total > 0 else "N/A",
            "ready_for_production": passed == total
        }

        print("-" * 60)
        print(f"Test Summary: {passed}/{total} passed ({self.results['summary']['pass_rate']})")

        if passed == total:
            print("✅ All tests passed - MCP server ready for production!")
        else:
            print(f"❌ {total - passed} tests failed - please review issues above")

        return self.results

    def save_report(self, output_file: str = None):
        """Save test report to file."""
        if output_file is None:
            output_file = f"reports/step7_integration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(self.results, f, indent=2)

        print(f"\nTest report saved to: {output_path}")
        return output_path

def main():
    """Main test runner."""
    if len(sys.argv) > 1:
        server_path = sys.argv[1]
    else:
        server_path = "src/server.py"

    runner = MCPTestRunner(server_path)
    results = runner.run_all_tests()

    # Save report
    report_path = runner.save_report()

    # Exit with appropriate code
    if results["summary"]["ready_for_production"]:
        sys.exit(0)
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()