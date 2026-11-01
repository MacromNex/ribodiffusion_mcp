#!/usr/bin/env python3
"""
Real-world end-to-end scenarios for RiboDiffusion MCP.

This script tests realistic workflows that users would perform:
1. RNA analysis pipeline (structure -> analysis -> inverse folding)
2. Batch processing workflows
3. Job management and monitoring
4. Error handling and recovery
5. Resource management
"""

import sys
sys.path.insert(0, '.')
import atexit
import json
import os
import shutil
import time
import tempfile
from pathlib import Path


TEST_PARENT = Path(
    os.environ.get(
        "RIBODIFFUSION_TMP_ROOT",
        "/data1024/macromnex/tmp/ribodiffusion_mcp",
    )
)
TEST_PARENT.mkdir(parents=True, exist_ok=True)
TEST_ROOT = Path(
    tempfile.mkdtemp(
        prefix="ribodiffusion-real-world-",
        dir=TEST_PARENT,
    )
)
atexit.register(shutil.rmtree, TEST_ROOT, ignore_errors=True)
os.environ.setdefault("RIBODIFFUSION_JOBS_DIR", str(TEST_ROOT / "jobs"))

def test_rna_analysis_pipeline():
    """Test complete RNA analysis pipeline."""
    print("=" * 60)
    print("REAL-WORLD SCENARIO 1: Complete RNA Analysis Pipeline")
    print("=" * 60)

    try:
        import src.server as server

        # Step 1: Analyze RNA structure
        print("Step 1: Analyzing RNA structure...")
        analyze_result = server.analyze_rna_structure(
            pdb_file="examples/data/sample_rna.pdb",
            output_file=str(TEST_ROOT / "analysis"),
        )
        print(f"✓ Structure analysis completed: {analyze_result['status']}")
        print(f"  - Chain count: {analyze_result.get('chain_count', 'N/A')}")
        print(f"  - Residue count: {analyze_result.get('residue_count', 'N/A')}")

        # Step 2: Generate sequences
        print("\nStep 2: Generating RNA sequences...")
        generate_result = server.generate_rna_sequences(
            num_sequences=5,
            sequence_length=30,
            output_file=str(TEST_ROOT / "generated"),
        )
        print(f"✓ Sequence generation completed: {generate_result['status']}")
        print(f"  - Generated {generate_result.get('num_sequences', 0)} sequences")

        # Step 3: Submit inverse folding job
        print("\nStep 3: Submitting inverse folding job...")
        inverse_job = server.submit_rna_inverse_folding(
            pdb_file="examples/data/sample_rna.pdb",
            output_dir=str(TEST_ROOT / "inverse"),
            n_samples=3,
            device="cpu",
            job_name="pipeline_inverse_folding"
        )
        print(f"✓ Inverse folding job submitted: {inverse_job['job_id']}")

        # Step 4: Monitor job progress (brief check)
        print("\nStep 4: Monitoring job progress...")
        job_id = inverse_job['job_id']
        for i in range(3):
            status = server.get_job_status(job_id)
            print(f"  Check {i+1}: {status['status']}")
            if status['status'] in ['completed', 'failed']:
                break
            time.sleep(2)

        return {
            'status': 'success',
            'analyze_result': analyze_result,
            'generate_result': generate_result,
            'inverse_job_id': job_id
        }

    except Exception as e:
        print(f"✗ Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        return {'status': 'failed', 'error': str(e)}

def test_batch_processing_workflow():
    """Test realistic batch processing workflow."""
    print("\n" + "=" * 60)
    print("REAL-WORLD SCENARIO 2: Batch Processing Workflow")
    print("=" * 60)

    try:
        import src.server as server

        # Create multiple PDB files for batch processing
        input_files = [
            "examples/data/sample_rna.pdb",
            "examples/data/sample_rna.pdb",  # Simulate multiple files
            "examples/data/sample_rna.pdb"
        ]

        print(f"Processing {len(input_files)} structures in batch...")

        # Submit batch structure analysis
        print("\nStep 1: Batch structure analysis...")
        batch_analysis = server.submit_batch_structure_analysis(
            input_files=input_files,
            output_dir=str(TEST_ROOT / "batch-analysis"),
            job_name="real_world_batch_analysis"
        )
        analysis_job_id = batch_analysis['job_id']
        print(f"✓ Batch analysis submitted: {analysis_job_id}")

        # Submit batch inverse folding
        print("\nStep 2: Batch inverse folding...")
        batch_folding = server.submit_batch_inverse_folding(
            input_files=input_files,
            output_dir=str(TEST_ROOT / "batch-folding"),
            n_samples=2,
            job_name="real_world_batch_folding"
        )
        folding_job_id = batch_folding['job_id']
        print(f"✓ Batch folding submitted: {folding_job_id}")

        # Monitor both jobs
        print("\nStep 3: Monitoring batch jobs...")
        jobs = [analysis_job_id, folding_job_id]
        job_names = ["Analysis", "Folding"]

        for i in range(6):  # Monitor for 12 seconds
            all_done = True
            for job_id, name in zip(jobs, job_names):
                status = server.get_job_status(job_id)
                print(f"  {name} ({job_id}): {status['status']}")
                if status['status'] in ['pending', 'running']:
                    all_done = False

            if all_done:
                print("✓ All batch jobs completed!")
                break
            time.sleep(2)

        return {
            'status': 'success',
            'analysis_job_id': analysis_job_id,
            'folding_job_id': folding_job_id,
            'num_files': len(input_files)
        }

    except Exception as e:
        print(f"✗ Batch workflow failed: {e}")
        import traceback
        traceback.print_exc()
        return {'status': 'failed', 'error': str(e)}

def test_job_management_scenario():
    """Test comprehensive job management."""
    print("\n" + "=" * 60)
    print("REAL-WORLD SCENARIO 3: Job Management & Monitoring")
    print("=" * 60)

    try:
        import src.server as server

        # Submit multiple jobs
        print("Step 1: Submitting multiple jobs...")
        jobs = []

        # Quick job
        job1 = server.generate_rna_sequences(
            num_sequences=3,
            sequence_length=20,
            output_file=str(TEST_ROOT / "job-manager-generated"),
        )
        print(f"✓ Quick job completed immediately")

        # Background jobs
        job2 = server.submit_rna_inverse_folding(
            pdb_file="examples/data/sample_rna.pdb",
            output_dir=str(TEST_ROOT / "job-manager-inverse"),
            n_samples=2,
            device="cpu",
            job_name="mgmt_test_job_2"
        )
        jobs.append(('mgmt_test_job_2', job2['job_id']))

        job3 = server.submit_batch_structure_analysis(
            input_files=["examples/data/sample_rna.pdb"] * 2,
            output_dir=str(TEST_ROOT / "job-manager-batch"),
            job_name="mgmt_test_job_3"
        )
        jobs.append(('mgmt_test_job_3', job3['job_id']))

        print(f"✓ Submitted {len(jobs)} background jobs")

        # Test job listing and filtering
        print("\nStep 2: Testing job listing...")
        all_jobs = server.list_jobs()
        print(f"✓ Total jobs in system: {all_jobs.get('total', 0)}")

        running_jobs = server.list_jobs(status='running')
        pending_jobs = server.list_jobs(status='pending')
        completed_jobs = server.list_jobs(status='completed')

        print(f"  - Running: {running_jobs.get('total', 0)}")
        print(f"  - Pending: {pending_jobs.get('total', 0)}")
        print(f"  - Completed: {completed_jobs.get('total', 0)}")

        # Monitor specific jobs
        print("\nStep 3: Monitoring specific jobs...")
        for name, job_id in jobs:
            for i in range(3):
                status = server.get_job_status(job_id)
                print(f"  {name}: {status['status']}")
                time.sleep(1)

        # Test job logs
        print("\nStep 4: Checking job logs...")
        for name, job_id in jobs:
            try:
                logs = server.get_job_log(job_id, tail=5)
                log_count = len(logs.get('logs', []))
                print(f"  {name}: {log_count} log lines available")
            except Exception as e:
                print(f"  {name}: Log access failed ({e})")

        return {
            'status': 'success',
            'jobs_submitted': len(jobs),
            'job_ids': [job_id for _, job_id in jobs]
        }

    except Exception as e:
        print(f"✗ Job management test failed: {e}")
        import traceback
        traceback.print_exc()
        return {'status': 'failed', 'error': str(e)}

def test_error_handling_scenario():
    """Test error handling and recovery."""
    print("\n" + "=" * 60)
    print("REAL-WORLD SCENARIO 4: Error Handling & Recovery")
    print("=" * 60)

    try:
        import src.server as server

        # Test 1: Invalid file path
        print("Test 1: Invalid file handling...")
        try:
            result = server.analyze_rna_structure(pdb_file="nonexistent.pdb")
            print(f"  Result: {result['status']}")
        except Exception as e:
            print(f"  ✓ Properly caught error: {str(e)[:100]}...")

        # Test 2: Invalid parameters
        print("\nTest 2: Invalid parameter handling...")
        try:
            result = server.generate_rna_sequences(
                num_sequences=-5,  # Invalid negative value
                sequence_length=0   # Invalid zero length
            )
            print(f"  Result: {result['status']}")
        except Exception as e:
            print(f"  ✓ Properly caught error: {str(e)[:100]}...")

        # Test 3: Job status for non-existent job
        print("\nTest 3: Non-existent job handling...")
        try:
            status = server.get_job_status("nonexistent_job_id")
            print(f"  Status: {status['status']}")
        except Exception as e:
            print(f"  ✓ Properly caught error: {str(e)[:100]}...")

        # Test 4: Resource limits
        print("\nTest 4: Resource limit handling...")
        try:
            result = server.generate_rna_sequences(
                num_sequences=10001,
                sequence_length=1001,
            )
            if result.get('status') != 'error':
                return {
                    'status': 'failed',
                    'error': f'out-of-range request was accepted: {result}',
                }
            print(f"  Result: {result['status']} (rejected at validation)")
        except Exception as e:
            print(f"  ✓ Properly handled large request: {str(e)[:100]}...")

        return {
            'status': 'success',
            'error_tests_completed': 4
        }

    except Exception as e:
        print(f"✗ Error handling test failed: {e}")
        import traceback
        traceback.print_exc()
        return {'status': 'failed', 'error': str(e)}

def test_data_flow_scenario():
    """Test data flow and integration."""
    print("\n" + "=" * 60)
    print("REAL-WORLD SCENARIO 5: Data Flow & Integration")
    print("=" * 60)

    try:
        import src.server as server

        # Generate sequences and analyze them
        print("Step 1: Generate sequences...")
        sequences = server.generate_rna_sequences(
            num_sequences=3,
            sequence_length=25,
            output_file=str(TEST_ROOT / "data-flow-generated"),
        )

        if sequences['status'] == 'success':
            print(f"✓ Generated {sequences.get('num_sequences', 0)} sequences")

            # Use generated data for further analysis
            print("\nStep 2: Use generated data...")

            # Get structure analysis
            print("  - Running structure analysis...")
            structure_result = server.analyze_rna_structure(
                pdb_file="examples/data/sample_rna.pdb",
                output_file=str(TEST_ROOT / "data-flow-analysis"),
            )
            print(f"    Result: {structure_result['status']}")

            # Submit dependent jobs
            print("  - Submitting dependent jobs...")
            job = server.submit_rna_inverse_folding(
                pdb_file="examples/data/sample_rna.pdb",
                output_dir=str(TEST_ROOT / "data-flow-inverse"),
                n_samples=2,
                device="cpu",
                job_name="data_flow_test"
            )
            print(f"    Job submitted: {job['job_id']}")

            return {
                'status': 'success',
                'sequences_generated': sequences.get('num_sequences', 0),
                'structure_analyzed': structure_result['status'] == 'success',
                'dependent_job_id': job['job_id']
            }
        else:
            print("✗ Sequence generation failed")
            return {'status': 'failed', 'error': 'Sequence generation failed'}

    except Exception as e:
        print(f"✗ Data flow test failed: {e}")
        import traceback
        traceback.print_exc()
        return {'status': 'failed', 'error': str(e)}

if __name__ == "__main__":
    print("RiboDiffusion MCP - Real-World End-to-End Scenarios")
    print("=" * 60)

    # Run all real-world scenarios
    scenarios = {
        'rna_analysis_pipeline': test_rna_analysis_pipeline,
        'batch_processing_workflow': test_batch_processing_workflow,
        'job_management_scenario': test_job_management_scenario,
        'error_handling_scenario': test_error_handling_scenario,
        'data_flow_scenario': test_data_flow_scenario
    }

    results = {}
    success_count = 0

    for name, test_func in scenarios.items():
        print(f"\nRunning {name.replace('_', ' ').title()}...")
        result = test_func()
        results[name] = result

        if result['status'] == 'success':
            success_count += 1

    # Summary
    print("\n" + "=" * 60)
    print("REAL-WORLD SCENARIOS SUMMARY")
    print("=" * 60)

    for name, result in results.items():
        status_icon = "✓" if result['status'] == 'success' else "✗"
        print(f"{status_icon} {name.replace('_', ' ').title()}: {result['status'].upper()}")

        if result['status'] == 'failed':
            print(f"    Error: {result.get('error', 'Unknown error')}")

    success_rate = success_count / len(scenarios)
    print(f"\nSuccess Rate: {success_count}/{len(scenarios)} ({success_rate:.1%})")

    if success_rate >= 0.8:
        print("🎉 Real-world scenarios working excellent!")
    elif success_rate >= 0.6:
        print("⚠️ Most scenarios working, some need attention")
    else:
        print("❌ Scenarios need significant fixes")

    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)
    if success_count != len(scenarios):
        sys.exit(1)
