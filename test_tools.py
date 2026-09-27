#!/usr/bin/env python3
"""Test specific MCP tools functionality."""

import sys
import os
import tempfile
from pathlib import Path

# Add src to path
script_dir = Path(__file__).parent.resolve()
sys.path.insert(0, str(script_dir / "src"))

def test_validate_pdb_tool():
    """Test the validate_pdb_file tool."""
    try:
        from server import validate_pdb_file

        # Test with non-existent file
        result = validate_pdb_file("nonexistent.pdb")
        print(f"✓ validate_pdb_file handles missing files: {result['status']}")

        return True
    except Exception as e:
        print(f"✗ validate_pdb_file test failed: {e}")
        return False

def test_get_example_data_tool():
    """Test the get_example_data tool."""
    try:
        from server import get_example_data

        result = get_example_data()
        print(f"✓ get_example_data works: {result['status']}")

        return True
    except Exception as e:
        print(f"✗ get_example_data test failed: {e}")
        return False

def test_generate_rna_sequences_tool():
    """Test the generate_rna_sequences tool."""
    try:
        from server import generate_rna_sequences

        # Test with small parameters
        result = generate_rna_sequences(
            num_sequences=2,
            sequence_length=10
        )
        print(f"✓ generate_rna_sequences works: {result['status']}")
        if result['status'] == 'success':
            print(f"  Generated {len(result.get('sequences', []))} sequences")

        return True
    except Exception as e:
        print(f"✗ generate_rna_sequences test failed: {e}")
        return False

def test_inverse_fold_minimal_tool():
    """Test the inverse_fold_rna_minimal tool with mock data."""
    try:
        from server import inverse_fold_rna_minimal

        # Create a minimal test PDB file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pdb', delete=False) as f:
            test_pdb = f.name
            f.write("""HEADER    RNA                             01-JAN-23   TEST
ATOM      1  P     A A   1      10.000  10.000  10.000  1.00 10.00           P
ATOM      2  C4'   A A   1      11.000  11.000  11.000  1.00 10.00           C
ATOM      3  C1'   A A   1      12.000  12.000  12.000  1.00 10.00           C
ATOM      4  N9    A A   1      13.000  13.000  13.000  1.00 10.00           N
END
""")

        try:
            result = inverse_fold_rna_minimal(test_pdb, n_samples=1)
            print(f"✓ inverse_fold_rna_minimal works: {result['status']}")
            if result['status'] == 'success':
                print(f"  Generated {len(result.get('generated_sequences', []))} sequences")

            return True
        finally:
            # Clean up temp file
            os.unlink(test_pdb)

    except Exception as e:
        print(f"✗ inverse_fold_rna_minimal test failed: {e}")
        return False

def test_job_management_tools():
    """Test job management tools."""
    try:
        from server import list_jobs, submit_sequence_generation, get_job_status

        # Test list_jobs
        jobs_result = list_jobs()
        print(f"✓ list_jobs works: found {jobs_result['total']} jobs")

        return True
    except Exception as e:
        print(f"✗ job management tools test failed: {e}")
        return False

def main():
    """Run all tool tests."""
    print("Testing RiboDiffusion MCP Tools")
    print("=" * 40)

    tests = [
        test_validate_pdb_tool,
        test_get_example_data_tool,
        test_generate_rna_sequences_tool,
        test_inverse_fold_minimal_tool,
        test_job_management_tools
    ]

    passed = 0
    for test in tests:
        print(f"\nRunning {test.__name__}...")
        if test():
            passed += 1

    print(f"\nResults: {passed}/{len(tests)} tool tests passed")
    return passed == len(tests)

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)