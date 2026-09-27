#!/usr/bin/env python3
"""Analyze and fix the job manager status tracking issue."""

import sys
sys.path.insert(0, '.')
import json
import subprocess
import threading
from pathlib import Path
from datetime import datetime

def analyze_job_manager_issue():
    """Analyze the root cause of the job manager issue."""
    print("Analyzing job manager issue...")

    # The issue is likely:
    # 1. Exception in the background thread that prevents finally block
    # 2. Race condition with metadata saving
    # 3. Thread termination before finally block completes
    # 4. Issue with daemon threads not completing properly

    print("Potential causes:")
    print("1. Daemon thread terminates before finally block completes")
    print("2. Exception in finally block itself")
    print("3. Race condition with metadata file access")
    print("4. Thread does not wait for subprocess completion properly")

def create_fixed_job_manager():
    """Create a fixed version of the job manager."""

    fixed_code = '''#!/usr/bin/env python3
"""Job management for long-running tasks - FIXED VERSION."""

import uuid
import json
import subprocess
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import logging
import time

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobManager:
    """Manages asynchronous job execution - FIXED VERSION."""

    def __init__(self, jobs_dir: Path = None):
        self.jobs_dir = jobs_dir or Path(__file__).parent.parent.parent / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._running_jobs: Dict[str, subprocess.Popen] = {}
        self._job_threads: Dict[str, threading.Thread] = {}

    def submit_job(
        self,
        script_path: str,
        args: Dict[str, Any],
        job_name: str = None
    ) -> Dict[str, Any]:
        """Submit a new job for background execution."""
        job_id = str(uuid.uuid4())[:8]
        job_dir = self.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)

        # Save job metadata
        metadata = {
            "job_id": job_id,
            "job_name": job_name or f"job_{job_id}",
            "script": script_path,
            "args": args,
            "status": JobStatus.PENDING.value,
            "submitted_at": datetime.now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "error": None
        }

        self._save_metadata_safe(job_id, metadata)

        # Start job in background
        self._start_job(job_id, script_path, args, job_dir)

        return {
            "status": "submitted",
            "job_id": job_id,
            "message": f"Job submitted. Use get_job_status('{job_id}') to check progress."
        }

    def _start_job(self, job_id: str, script_path: str, args: Dict, job_dir: Path):
        """Start job execution in background thread."""
        def run_job():
            process = None
            try:
                logger.info(f"Starting job {job_id}")

                # Update to running status
                metadata = self._load_metadata_safe(job_id)
                if metadata:
                    metadata["status"] = JobStatus.RUNNING.value
                    metadata["started_at"] = datetime.now().isoformat()
                    self._save_metadata_safe(job_id, metadata)

                # Build command
                cmd = ["python", script_path]
                for key, value in args.items():
                    if value is not None:
                        cmd.extend([f"--{key.replace('_', '-')}", str(value)])

                # Set output paths
                cmd.extend(["--output-dir", str(job_dir)])

                logger.info(f"Job {job_id} command: {' '.join(cmd)}")

                # Run script with proper error handling
                log_file = job_dir / "job.log"
                with open(log_file, 'w') as log:
                    process = subprocess.Popen(
                        cmd,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        cwd=str(Path(script_path).parent.parent)
                    )
                    self._running_jobs[job_id] = process

                    # Wait for completion
                    return_code = process.wait()
                    logger.info(f"Job {job_id} finished with return code {return_code}")

                # Update metadata based on return code
                metadata = self._load_metadata_safe(job_id)
                if metadata:
                    if return_code == 0:
                        metadata["status"] = JobStatus.COMPLETED.value
                        logger.info(f"Job {job_id} completed successfully")
                    else:
                        metadata["status"] = JobStatus.FAILED.value
                        metadata["error"] = f"Process exited with code {return_code}"
                        logger.error(f"Job {job_id} failed with code {return_code}")

                    metadata["completed_at"] = datetime.now().isoformat()
                    self._save_metadata_safe(job_id, metadata)

            except Exception as e:
                logger.error(f"Job {job_id} failed with exception: {e}")

                # Update metadata with error
                metadata = self._load_metadata_safe(job_id) or {}
                metadata["status"] = JobStatus.FAILED.value
                metadata["error"] = str(e)
                metadata["completed_at"] = datetime.now().isoformat()
                self._save_metadata_safe(job_id, metadata)

            finally:
                # Cleanup
                self._running_jobs.pop(job_id, None)
                self._job_threads.pop(job_id, None)
                logger.info(f"Job {job_id} cleanup completed")

        # Use non-daemon thread to ensure completion
        thread = threading.Thread(target=run_job, daemon=False)
        thread.start()
        self._job_threads[job_id] = thread

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a submitted job."""
        metadata = self._load_metadata_safe(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        result = {
            "job_id": job_id,
            "job_name": metadata.get("job_name"),
            "status": metadata["status"],
            "submitted_at": metadata.get("submitted_at"),
            "started_at": metadata.get("started_at"),
            "completed_at": metadata.get("completed_at")
        }

        if metadata["status"] == JobStatus.FAILED.value:
            result["error"] = metadata.get("error")

        return result

    def get_job_result(self, job_id: str) -> Dict[str, Any]:
        """Get results of a completed job."""
        metadata = self._load_metadata_safe(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        if metadata["status"] != JobStatus.COMPLETED.value:
            return {
                "status": "error",
                "error": f"Job not completed. Current status: {metadata['status']}"
            }

        # Load output
        job_dir = self.jobs_dir / job_id
        output_files = list(job_dir.glob("*.json"))

        results = {}
        if output_files:
            for output_file in output_files:
                try:
                    with open(output_file) as f:
                        file_results = json.load(f)
                        results[output_file.stem] = file_results
                except Exception as e:
                    logger.warning(f"Could not load {output_file}: {e}")

        # Include any output files created
        output_dir_files = [str(f.relative_to(job_dir)) for f in job_dir.iterdir()
                           if f.is_file() and f.name != "metadata.json"]

        return {
            "status": "success",
            "result": results,
            "output_files": output_dir_files,
            "job_dir": str(job_dir)
        }

    def get_job_log(self, job_id: str, tail: int = 50) -> Dict[str, Any]:
        """Get log output from a job."""
        job_dir = self.jobs_dir / job_id
        log_file = job_dir / "job.log"

        if not log_file.exists():
            return {"status": "error", "error": f"Log not found for job {job_id}"}

        with open(log_file) as f:
            lines = f.readlines()

        return {
            "status": "success",
            "job_id": job_id,
            "log_lines": lines[-tail:] if tail else lines,
            "total_lines": len(lines)
        }

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a running job."""
        if job_id in self._running_jobs:
            self._running_jobs[job_id].terminate()
            metadata = self._load_metadata_safe(job_id)
            if metadata:
                metadata["status"] = JobStatus.CANCELLED.value
                metadata["completed_at"] = datetime.now().isoformat()
                self._save_metadata_safe(job_id, metadata)
            return {"status": "success", "message": f"Job {job_id} cancelled"}

        return {"status": "error", "error": f"Job {job_id} not running"}

    def list_jobs(self, status: Optional[str] = None) -> Dict[str, Any]:
        """List all jobs, optionally filtered by status."""
        jobs = []
        for job_dir in self.jobs_dir.iterdir():
            if job_dir.is_dir():
                metadata = self._load_metadata_safe(job_dir.name)
                if metadata:
                    if status is None or metadata["status"] == status:
                        jobs.append({
                            "job_id": metadata["job_id"],
                            "job_name": metadata.get("job_name"),
                            "status": metadata["status"],
                            "submitted_at": metadata.get("submitted_at")
                        })

        return {"status": "success", "jobs": jobs, "total": len(jobs)}

    def _save_metadata_safe(self, job_id: str, metadata: Dict):
        """Save job metadata to disk with error handling."""
        try:
            meta_file = self.jobs_dir / job_id / "metadata.json"
            meta_file.parent.mkdir(parents=True, exist_ok=True)

            # Write to temp file first, then rename for atomic update
            temp_file = meta_file.with_suffix('.tmp')
            with open(temp_file, 'w') as f:
                json.dump(metadata, f, indent=2)
            temp_file.rename(meta_file)

            logger.debug(f"Saved metadata for job {job_id}")
        except Exception as e:
            logger.error(f"Failed to save metadata for job {job_id}: {e}")

    def _load_metadata_safe(self, job_id: str) -> Optional[Dict]:
        """Load job metadata from disk with error handling."""
        try:
            meta_file = self.jobs_dir / job_id / "metadata.json"
            if meta_file.exists():
                with open(meta_file) as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load metadata for job {job_id}: {e}")
        return None

# Global job manager instance
job_manager = JobManager()
'''

    # Save the fixed job manager
    output_file = Path("src/jobs/manager_fixed.py")
    with open(output_file, 'w') as f:
        f.write(fixed_code)

    print(f"✓ Created fixed job manager: {output_file}")

    # Create a backup of original
    import shutil
    backup_file = Path("src/jobs/manager_backup.py")
    shutil.copy("src/jobs/manager.py", backup_file)
    print(f"✓ Backed up original to: {backup_file}")

if __name__ == "__main__":
    print("Job Manager Fix")
    print("=" * 40)

    analyze_job_manager_issue()
    create_fixed_job_manager()

    print("\nTo apply the fix:")
    print("1. Replace src/jobs/manager.py with manager_fixed.py")
    print("2. Test the fixed job manager")
    print("3. Manually fix any stuck jobs")