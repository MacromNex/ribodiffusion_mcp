#!/usr/bin/env python3
"""
Test sync tools directly by calling their functions
"""
import sys
sys.path.insert(0, '.')
import json

def test_validate_pdb():
    """Test PDB validation"""
    print("Testing validate_pdb_file...")

    try:
        # Import the module and call the wrapped function
        import src.server as server

        # Get the tool and call its function
        tool = server.validate_pdb_file
        result = tool.fn('examples/data/sample_rna.pdb')
        print("✓ validate_pdb_file result:")
        print(json.dumps(result, indent=2))
        return result

    except Exception as e:
        print(f"✗ validate_pdb_file failed: {e}")
        return None

def test_get_example_data():
    """Test get example data"""
    print("\nTesting get_example_data...")

    try:
        import src.server as server

        # Get the tool and call its function
        tool = server.get_example_data
        result = tool.fn()
        print("✓ get_example_data result:")
        print(json.dumps(result, indent=2))
        return result

    except Exception as e:
        print(f"✗ get_example_data failed: {e}")
        return None

def test_analyze_rna_structure():
    """Test RNA structure analysis"""
    print("\nTesting analyze_rna_structure...")

    try:
        import src.server as server

        # Get the tool and call its function
        tool = server.analyze_rna_structure
        result = tool.fn(
            pdb_file='examples/data/sample_rna.pdb',
            chain=None,
            output_file=None,
            compute_contacts=True,
            compute_secondary_structure=True
        )
        print("✓ analyze_rna_structure result:")
        print(json.dumps(result, indent=2))
        return result

    except Exception as e:
        print(f"✗ analyze_rna_structure failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_generate_rna_sequences():
    """Test RNA sequence generation"""
    print("\nTesting generate_rna_sequences...")

    try:
        import src.server as server

        # Get the tool and call its function
        tool = server.generate_rna_sequences
        result = tool.fn(
            num_sequences=3,
            sequence_length=20,
            nucleotide_frequencies=None,
            output_file=None
        )
        print("✓ generate_rna_sequences result:")
        print(json.dumps(result, indent=2))
        return result

    except Exception as e:
        print(f"✗ generate_rna_sequences failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_inverse_fold_rna_minimal():
    """Test minimal inverse folding"""
    print("\nTesting inverse_fold_rna_minimal...")

    try:
        import src.server as server

        # Get the tool and call its function
        tool = server.inverse_fold_rna_minimal
        result = tool.fn(
            pdb_file='examples/data/sample_rna.pdb',
            output_file=None,
            n_samples=2,
            temperature=1.0
        )
        print("✓ inverse_fold_rna_minimal result:")
        print(json.dumps(result, indent=2))
        return result

    except Exception as e:
        print(f"✗ inverse_fold_rna_minimal failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    print("RiboDiffusion MCP Sync Tools Test")
    print("=" * 50)

    results = {}

    # Test all sync tools
    results['validate_pdb'] = test_validate_pdb()
    results['get_example_data'] = test_get_example_data()
    results['analyze_structure'] = test_analyze_rna_structure()
    results['generate_sequences'] = test_generate_rna_sequences()
    results['inverse_folding'] = test_inverse_fold_rna_minimal()

    # Summary
    print("\n" + "=" * 50)
    print("SYNC TOOLS TEST SUMMARY")
    print("=" * 50)

    success_count = 0
    for test_name, result in results.items():
        if result and result.get('status') == 'success':
            print(f"✓ {test_name}: PASSED")
            success_count += 1
        else:
            print(f"✗ {test_name}: FAILED")

    print(f"\nResults: {success_count}/{len(results)} tests passed")

    if success_count == len(results):
        print("🎉 All sync tools working correctly!")
    else:
        print("⚠️ Some sync tools need fixes")