#!/usr/bin/env python3
"""Verify job status tracking through the configured job directory."""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

temp_parent = Path(
    os.environ.get(
        "RIBODIFFUSION_TMP_ROOT",
        "/data1024/macromnex/tmp/ribodiffusion_mcp",
    )
)
temp_parent.mkdir(parents=True, exist_ok=True)
temporary_root = Path(
    tempfile.mkdtemp(
        prefix="ribodiffusion-job-manager-",
        dir=temp_parent,
    )
)
atexit.register(shutil.rmtree, temporary_root, ignore_errors=True)
os.environ["RIBODIFFUSION_JOBS_DIR"] = str(temporary_root / "jobs")


def main() -> int:
    from jobs.manager import job_manager

    print(f"Configured jobs directory: {job_manager.jobs_dir}")
    if not job_manager.jobs_dir.is_dir():
        print("FAIL: jobs directory was not created", file=sys.stderr)
        return 1

    submitted = job_manager.submit_job(
        script_path=str(ROOT / "scripts" / "rna_sequence_generation.py"),
        args={
            "num_sequences": 2,
            "sequence_length": 10,
            "output_dir": str(temporary_root / "output"),
        },
        job_name="job_manager_status_test",
    )
    if submitted.get("status") != "submitted":
        print(f"FAIL: submission returned {submitted}", file=sys.stderr)
        return 1

    job_id = submitted["job_id"]
    deadline = time.monotonic() + 60
    status = {}
    while time.monotonic() < deadline:
        status = job_manager.get_job_status(job_id)
        if status.get("status") in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.2)

    print(f"Terminal status: {status}")
    if status.get("status") != "completed":
        print("FAIL: job did not complete successfully", file=sys.stderr)
        return 1

    result = job_manager.get_job_result(job_id)
    if result.get("status") != "success":
        print(f"FAIL: job result was {result}", file=sys.stderr)
        return 1

    print("PASS: job status tracking completed consistently")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
