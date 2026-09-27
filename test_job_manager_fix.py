#!/usr/bin/env python3
"""Test to reproduce and fix job manager status tracking issue."""

import sys
sys.path.insert(0, '.')
import json
import time
import threading
from pathlib import Path

def test_manual_fix():
    """Manually fix the stuck jobs to test the fix."""
    print("Manually fixing stuck job statuses...")

    jobs_dir = Path("jobs")

    for job_dir in jobs_dir.iterdir():
        if job_dir.is_dir():
            job_id = job_dir.name
            metadata_file = job_dir / "metadata.json"
            log_file = job_dir / "job.log"

            if not metadata_file.exists():
                continue

            with open(metadata_file) as f:
                metadata = json.load(f)

            # Only fix jobs stuck in "running" status
            if metadata["status"] != "running":
                continue

            print(f"\nFixing job {job_id}...")

            # Check log to determine actual status
            if log_file.exists():
                with open(log_file) as f:
                    log_content = f.read()

                if "completed successfully" in log_content:
                    metadata["status"] = "completed"
                    print(f"  → Set status to 'completed'")
                elif any(error_indicator in log_content for error_indicator in
                        ["Traceback", "ModuleNotFoundError", "Error", "Exception"]):
                    metadata["status"] = "failed"
                    # Extract error message from log
                    lines = log_content.strip().split('\n')
                    error_line = next((line for line in lines if any(err in line for err in
                                     ["Error", "Exception", "ModuleNotFoundError"])), lines[-1])
                    metadata["error"] = error_line
                    print(f"  → Set status to 'failed' with error: {error_line}")

                # Set completion time
                from datetime import datetime
                metadata["completed_at"] = datetime.now().isoformat()

                # Save fixed metadata
                with open(metadata_file, 'w') as f:
                    json.dump(metadata, f, indent=2)

                print(f"  ✓ Fixed metadata for job {job_id}")

def test_job_manager_with_debugging():
    """Test job manager with enhanced debugging."""
    print("\nTesting job manager with debugging...")

    # Import job manager
    from src.jobs.manager import job_manager

    # Submit a simple test job that should complete quickly
    print("Submitting test job...")
    result = job_manager.submit_job(
        script_path="scripts/rna_sequence_generation.py",
        args={"num_sequences": 2, "sequence_length": 10},
        job_name="debug_test"
    )

    if result.get("status") != "submitted":
        print(f"✗ Job submission failed: {result}")
        return

    job_id = result["job_id"]
    print(f"✓ Job submitted with ID: {job_id}")

    # Monitor job with shorter intervals
    print("Monitoring job status...")
    for i in range(10):  # 10 seconds max
        status_result = job_manager.get_job_status(job_id)
        print(f"  Check {i+1}: {status_result.get('status')}")

        if status_result.get("status") in ["completed", "failed"]:
            print(f"✓ Job finished: {status_result}")
            break

        time.sleep(1)
    else:
        print("⚠️ Job didn't finish in time, checking final state...")
        final_status = job_manager.get_job_status(job_id)
        print(f"Final status: {final_status}")

        # Check log manually
        job_dir = Path("jobs") / job_id
        log_file = job_dir / "job.log"
        if log_file.exists():
            with open(log_file) as f:
                log_content = f.read()
            print(f"Log content: {log_content[-200:]}")  # Last 200 chars

if __name__ == "__main__":
    print("Job Manager Status Tracking Fix Test")
    print("=" * 50)

    # First, fix the existing stuck jobs
    test_manual_fix()

    # Then test with a new job to see if the issue persists
    test_job_manager_with_debugging()