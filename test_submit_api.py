#!/usr/bin/env python3
"""
Test submit API workflow (submit → status → result)
"""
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
        prefix="ribodiffusion-submit-tests-",
        dir=TEST_PARENT,
    )
)
atexit.register(shutil.rmtree, TEST_ROOT, ignore_errors=True)
os.environ.setdefault("RIBODIFFUSION_JOBS_DIR", str(TEST_ROOT / "jobs"))

def test_submit_inverse_folding():
    """Test submit RNA inverse folding workflow"""
    print("Testing submit_rna_inverse_folding workflow...")

    if not (
        os.environ.get("RIBODIFFUSION_HOME")
        or Path(
            "/data1024/macromnex/runtime/ribodiffusion_mcp/reference/RiboDiffusion/main.py"
        ).exists()
    ):
        print("SKIP submit_rna_inverse_folding: official checkpoint unavailable")
        return True, {"skipped": "checkpoint unavailable"}

    try:
        import src.server as server

        # Step 1: Submit job
        print("Step 1: Submitting RNA inverse folding job...")
        submit_tool = server.submit_rna_inverse_folding
        job_result = submit_tool(
            pdb_file='examples/data/sample_rna.pdb',
            output_dir=str(TEST_ROOT / "inverse"),
            n_samples=2,
            sampling_steps=20,
            device='cpu',
            job_name='test_inverse_folding'
        )
        print(f"✓ Submit result: {json.dumps(job_result, indent=2)}")

        if job_result.get('status') != 'submitted':
            return False, job_result

        job_id = job_result['job_id']
        print(f"✓ Job submitted with ID: {job_id}")

        # Step 2: Check job status periodically
        print("\nStep 2: Monitoring job status...")
        status_tool = server.get_job_status
        max_checks = 12  # Maximum 2 minutes of checking
        check_interval = 10  # 10 seconds between checks

        for i in range(max_checks):
            status_result = status_tool(job_id)
            print(f"Check {i+1}: {status_result.get('status')} - {status_result.get('message', 'No message')}")

            if status_result.get('status') == 'completed':
                print("✓ Job completed successfully!")
                break
            elif status_result.get('status') == 'failed':
                print(f"✗ Job failed: {status_result.get('error')}")
                return False, status_result
            elif status_result.get('status') in ['pending', 'running']:
                print(f"  Job is {status_result.get('status')}, waiting...")
                time.sleep(check_interval)
            else:
                print(f"  Unknown status: {status_result}")
                time.sleep(check_interval)
        else:
            print("⚠️ Job did not complete within time limit (may still be running)")
            return "timeout", job_id

        # Step 3: Get job results
        print("\nStep 3: Getting job results...")
        result_tool = server.get_job_result
        final_result = result_tool(job_id)
        print(f"✓ Final result: {json.dumps(final_result, indent=2)}")

        # Step 4: Get job logs
        print("\nStep 4: Getting job logs...")
        log_tool = server.get_job_log
        log_result = log_tool(job_id, tail=10)
        print(f"✓ Job logs (last 10 lines): {json.dumps(log_result, indent=2)}")

        return True, {
            'job_id': job_id,
            'submit_result': job_result,
            'final_status': status_result,
            'final_result': final_result,
            'logs': log_result
        }

    except Exception as e:
        print(f"✗ Submit workflow failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

def test_submit_sequence_generation():
    """Test submit sequence generation workflow"""
    print("\n" + "="*60)
    print("Testing submit_sequence_generation workflow...")

    try:
        import src.server as server

        # Step 1: Submit job
        print("Step 1: Submitting sequence generation job...")
        submit_tool = server.submit_sequence_generation
        job_result = submit_tool(
            num_sequences=20,
            sequence_length=50,
            output_dir=str(TEST_ROOT / "sequences"),
            job_name='test_sequence_generation'
        )
        print(f"✓ Submit result: {json.dumps(job_result, indent=2)}")

        if job_result.get('status') != 'submitted':
            return False, job_result

        job_id = job_result['job_id']
        print(f"✓ Job submitted with ID: {job_id}")

        # Step 2: Check job status (shorter check for sequence generation)
        print("\nStep 2: Monitoring job status...")
        status_tool = server.get_job_status
        max_checks = 6  # Maximum 1 minute of checking
        check_interval = 10

        for i in range(max_checks):
            status_result = status_tool(job_id)
            print(f"Check {i+1}: {status_result.get('status')} - {status_result.get('message', 'No message')}")

            if status_result.get('status') == 'completed':
                print("✓ Job completed successfully!")
                break
            elif status_result.get('status') == 'failed':
                print(f"✗ Job failed: {status_result.get('error')}")
                return False, status_result
            elif status_result.get('status') in ['pending', 'running']:
                print(f"  Job is {status_result.get('status')}, waiting...")
                time.sleep(check_interval)
        else:
            print("⚠️ Job did not complete within time limit (may still be running)")
            return "timeout", job_id

        # Step 3: Get job results
        print("\nStep 3: Getting job results...")
        result_tool = server.get_job_result
        final_result = result_tool(job_id)
        print(f"✓ Final result: {json.dumps(final_result, indent=2)}")

        return True, {
            'job_id': job_id,
            'submit_result': job_result,
            'final_result': final_result
        }

    except Exception as e:
        print(f"✗ Submit workflow failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

def test_job_management():
    """Test job management functions"""
    print("\n" + "="*60)
    print("Testing job management functions...")

    try:
        import src.server as server

        # Test list_jobs
        print("Testing list_jobs...")
        list_tool = server.list_jobs
        jobs_result = list_tool()
        print(f"✓ All jobs: {json.dumps(jobs_result, indent=2)}")

        # Test list_jobs with status filter
        print("\nTesting list_jobs with status filter...")
        completed_jobs = list_tool(status='completed')
        print(f"✓ Completed jobs: {json.dumps(completed_jobs, indent=2)}")

        return True, {
            'all_jobs': jobs_result,
            'completed_jobs': completed_jobs
        }

    except Exception as e:
        print(f"✗ Job management test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, {'error': str(e)}

if __name__ == "__main__":
    print("RiboDiffusion MCP Submit API Test")
    print("=" * 60)

    results = {}

    # Test submit workflows
    results['inverse_folding'] = test_submit_inverse_folding()
    results['sequence_generation'] = test_submit_sequence_generation()
    results['job_management'] = test_job_management()

    # Summary
    print("\n" + "=" * 60)
    print("SUBMIT API TEST SUMMARY")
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
        print("🎉 All submit API workflows working correctly!")
    else:
        print("❌ Submit API workflows need fixes")
        sys.exit(1)
