#!/usr/bin/env python3
"""Test script for RiboDiffusion MCP server."""

import sys
import os
from pathlib import Path

# Add src to path
script_dir = Path(__file__).parent.resolve()
sys.path.insert(0, str(script_dir / "src"))

def test_server_import():
    """Test that the server can be imported."""
    try:
        from server import mcp
        print("✓ MCP server imported successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to import MCP server: {e}")
        return False

def test_job_manager():
    """Test job manager functionality."""
    try:
        from jobs.manager import job_manager
        print("✓ Job manager imported successfully")

        # Test listing jobs (should be empty)
        jobs = job_manager.list_jobs()
        print(f"✓ Job manager list_jobs works, found {jobs['total']} jobs")
        return True
    except Exception as e:
        print(f"✗ Job manager test failed: {e}")
        return False

def test_scripts_import():
    """Test that required scripts can be imported."""
    scripts_dir = script_dir / "scripts"
    sys.path.insert(0, str(scripts_dir))

    try:
        import rna_inverse_folding_minimal
        print("✓ rna_inverse_folding_minimal script imported")

        # Test basic function
        config = rna_inverse_folding_minimal.get_default_config()
        print(f"✓ Default config loaded with {len(config)} sections")

        return True
    except Exception as e:
        print(f"✗ Scripts test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("Testing RiboDiffusion MCP Server")
    print("=" * 40)

    tests = [
        test_server_import,
        test_job_manager,
        test_scripts_import
    ]

    passed = 0
    for test in tests:
        if test():
            passed += 1
        print()

    print(f"Results: {passed}/{len(tests)} tests passed")
    return passed == len(tests)

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)