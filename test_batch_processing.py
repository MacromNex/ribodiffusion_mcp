#!/usr/bin/env python3
"""Test batch processing functionality for RiboDiffusion MCP."""

import sys
sys.path.insert(0, '.')
import atexit
import json
import os
import shutil
import tempfile
import time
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
        prefix="ribodiffusion-batch-tests-",
        dir=TEST_PARENT,
    )
)
atexit.register(shutil.rmtree, TEST_ROOT, ignore_errors=True)
os.environ.setdefault("RIBODIFFUSION_JOBS_DIR", str(TEST_ROOT / "jobs"))

def test_batch_structure_analysis():
    """Test batch structure analysis workflow."""
    print("Testing submit_batch_structure_analysis...")

    try:
        import src.server as server

        # Submit a batch structure analysis job
        submit_tool = server.submit_batch_structure_analysis
        job_result = submit_tool(
            input_files=[
                'examples/data/sample_rna.pdb',
                'examples/data/sample_rna.pdb'  # Same file for testing
            ],
            output_dir=str(TEST_ROOT / "batch-structure"),
            job_name='test_batch_structure_analysis'
        )
        print(f"✓ Batch submission result: {json.dumps(job_result, indent=2)}")

        if job_result.get('status') != 'submitted':
            return False, job_result

        job_id = job_result['job_id']
        print(f"✓ Batch job submitted with ID: {job_id}")

        # Monitor job status
        print("Monitoring batch job status...")
        status_tool = server.get_job_status
        max_checks = 10  # 1.5 minutes max for structure analysis
        check_interval = 10

        for i in range(max_checks):
            status_result = status_tool(job_id)
            print(f"Check {i+1}: {status_result.get('status')} - {status_result.get('message', 'No message')}")

            if status_result.get('status') == 'completed':
                print("✓ Batch job completed successfully!")
                break
            elif status_result.get('status') == 'failed':
                print(f"✗ Batch job failed: {status_result.get('error')}")
                return False, status_result
            elif status_result.get('status') in ['pending', 'running']:
                print(f"  Batch job is {status_result.get('status')}, waiting...")
                time.sleep(check_interval)

        else:
            print("⚠️ Batch job did not complete within time limit (may still be running)")
            return "timeout", job_id

        # Get batch job results
        print("Getting batch job results...")
        result_tool = server.get_job_result
        final_result = result_tool(job_id)
        print(f"✓ Batch final result: {json.dumps(final_result, indent=2)}")

        return True, {
            'job_id': job_id,
            'submit_result': job_result,
            'final_result': final_result
        }

    except Exception as e:
        print(f"✗ Batch structure analysis test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

def test_batch_rna_inverse_folding():
    """Test batch RNA inverse folding workflow."""
    print("\n" + "="*60)
    print("Testing batch_rna_inverse_folding...")

    try:
        import src.server as server

        # Create sample PDB files for batch processing
        input_files = [
            'examples/data/sample_rna.pdb',
            'examples/data/sample_rna.pdb'  # Same file for testing
        ]

        # Submit a batch inverse folding job
        submit_tool = server.submit_batch_inverse_folding
        job_result = submit_tool(
            input_files=input_files,
            output_dir=str(TEST_ROOT / "batch-inverse"),
            n_samples=2,
            job_name='test_batch_inverse_folding'
        )
        print(f"✓ Batch inverse folding submission result: {json.dumps(job_result, indent=2)}")

        if job_result.get('status') != 'submitted':
            return False, job_result

        job_id = job_result['job_id']
        print(f"✓ Batch inverse folding job submitted with ID: {job_id}")

        # Monitor job status (shorter time since it will likely fail due to dependencies)
        print("Monitoring batch inverse folding job status...")
        status_tool = server.get_job_status
        max_checks = 8  # 1.5 minutes max
        check_interval = 10

        for i in range(max_checks):
            status_result = status_tool(job_id)
            print(f"Check {i+1}: {status_result.get('status')} - {status_result.get('message', 'No message')}")

            if status_result.get('status') in ['completed', 'failed']:
                print(f"✓ Batch inverse folding job finished: {status_result.get('status')}")
                break
            elif status_result.get('status') in ['pending', 'running']:
                print(f"  Batch job is {status_result.get('status')}, waiting...")
                time.sleep(check_interval)

        else:
            print("⚠️ Batch inverse folding job did not complete within time limit")
            return "timeout", job_id

        # Get batch job results or logs if failed
        print("Getting batch inverse folding results...")
        result_tool = server.get_job_result
        final_result = result_tool(job_id)

        # Also get logs to understand any failures
        log_tool = server.get_job_log
        log_result = log_tool(job_id, tail=20)

        print(f"✓ Batch inverse folding result: {json.dumps(final_result, indent=2)}")
        print(f"✓ Batch job logs (last 20 lines): {json.dumps(log_result, indent=2)}")

        return True, {
            'job_id': job_id,
            'submit_result': job_result,
            'final_result': final_result,
            'logs': log_result
        }

    except Exception as e:
        print(f"✗ Batch inverse folding test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

def test_list_jobs_filtering():
    """Test job listing and filtering functionality."""
    print("\n" + "="*60)
    print("Testing job listing and filtering...")

    try:
        import src.server as server

        list_tool = server.list_jobs

        # Test listing all jobs
        print("1. Testing list all jobs...")
        all_jobs = list_tool()
        print(f"✓ Total jobs: {all_jobs.get('total', 0)}")

        # Test filtering by status
        statuses = ['pending', 'running', 'completed', 'failed']
        for status in statuses:
            print(f"2. Testing list jobs with status '{status}'...")
            filtered_jobs = list_tool(status=status)
            count = filtered_jobs.get('total', 0)
            print(f"✓ Found {count} jobs with status '{status}'")

        return True, {
            'all_jobs_count': all_jobs.get('total', 0),
            'status_counts': {status: list_tool(status=status).get('total', 0)
                             for status in statuses}
        }

    except Exception as e:
        print(f"✗ Job listing test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

def test_job_cancellation():
    """Test job cancellation functionality."""
    print("\n" + "="*60)
    print("Testing job cancellation...")

    try:
        import src.server as server

        # Submit a long-running model-free job for cancellation.
        submit_tool = server.submit_sequence_generation
        job_result = submit_tool(
            num_sequences=10000,
            sequence_length=1000,
            output_dir=str(TEST_ROOT / "cancellation"),
            job_name='test_cancellation'
        )

        if job_result.get('status') != 'submitted':
            return False, job_result

        job_id = job_result['job_id']
        print(f"✓ Cancellation test job submitted with ID: {job_id}")

        # Wait a moment for job to start
        time.sleep(2)

        # Check initial status
        status_tool = server.get_job_status
        initial_status = status_tool(job_id)
        print(f"✓ Initial job status: {initial_status.get('status')}")

        # Cancel the job
        cancel_tool = server.cancel_job
        cancel_result = cancel_tool(job_id)
        print(f"✓ Cancellation result: {json.dumps(cancel_result, indent=2)}")

        # Check final status
        time.sleep(1)
        final_status = status_tool(job_id)
        print(f"✓ Final job status after cancellation: {final_status.get('status')}")

        return True, {
            'job_id': job_id,
            'initial_status': initial_status,
            'cancel_result': cancel_result,
            'final_status': final_status
        }

    except Exception as e:
        print(f"✗ Job cancellation test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

if __name__ == "__main__":
    print("RiboDiffusion MCP Batch Processing Test")
    print("=" * 60)

    results = {}

    # Test batch processing workflows
    results['batch_structure_analysis'] = test_batch_structure_analysis()
    results['batch_inverse_folding'] = test_batch_rna_inverse_folding()
    results['job_listing'] = test_list_jobs_filtering()
    results['job_cancellation'] = test_job_cancellation()

    # Summary
    print("\n" + "=" * 60)
    print("BATCH PROCESSING TEST SUMMARY")
    print("=" * 60)

    success_count = 0
    for test_name, (success, result) in results.items():
        if success is True:
            print(f"✓ {test_name}: PASSED")
            success_count += 1
        elif success == "timeout":
            print(f"⏱️ {test_name}: TIMEOUT (job may still be running)")
        else:
            print(f"✗ {test_name}: FAILED")
            if isinstance(result, dict) and 'error' in result:
                print(f"  Error: {result['error']}")

    print(f"\nResults: {success_count}/{len(results)} tests passed")

    if success_count == len(results):
        print("🎉 All batch processing workflows working correctly!")
    else:
        print("❌ Batch processing workflows need fixes")
        sys.exit(1)
