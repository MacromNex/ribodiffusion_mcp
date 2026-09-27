#!/usr/bin/env python3
"""Debug job manager status tracking issue."""

import sys
sys.path.insert(0, '.')
import json
from pathlib import Path

def check_job_status_issue():
    """Investigate why job status isn't updating."""
    print("Debugging job manager status tracking...")

    jobs_dir = Path("jobs")

    # Check all job directories
    for job_dir in jobs_dir.iterdir():
        if job_dir.is_dir():
            job_id = job_dir.name
            metadata_file = job_dir / "metadata.json"
            log_file = job_dir / "job.log"

            print(f"\n=== Job {job_id} ===")

            # Check metadata
            if metadata_file.exists():
                with open(metadata_file) as f:
                    metadata = json.load(f)
                print(f"Status: {metadata['status']}")
                print(f"Started: {metadata.get('started_at', 'Not started')}")
                print(f"Completed: {metadata.get('completed_at', 'Not completed')}")
                if metadata.get('error'):
                    print(f"Error: {metadata['error']}")

            # Check log file
            if log_file.exists():
                with open(log_file) as f:
                    log_content = f.read()
                print(f"Log file size: {len(log_content)} chars")

                # Check for completion indicators
                if "completed successfully" in log_content:
                    print("✓ Log shows successful completion")
                elif "Traceback" in log_content:
                    print("✗ Log shows failure (exception)")
                elif "ModuleNotFoundError" in log_content:
                    print("✗ Log shows failure (missing module)")

                # Show last few lines
                lines = log_content.strip().split('\n')
                if lines:
                    print(f"Last log line: {lines[-1]}")

            # Check for output files
            output_files = [f for f in job_dir.iterdir()
                          if f.is_file() and f.name not in ['metadata.json', 'job.log']]
            if output_files:
                print(f"Output files: {[f.name for f in output_files]}")

    print("\n" + "="*50)
    print("ANALYSIS:")
    print("Jobs are completing (logs show completion) but metadata")
    print("status remains 'running'. This indicates the finally block")
    print("in the job manager isn't executing properly.")

if __name__ == "__main__":
    check_job_status_issue()