#!/usr/bin/env python3
"""Job management for long-running tasks - FIXED VERSION."""

import uuid
import json
import os
import subprocess
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import logging
import sys
import re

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
        configured_root = (
            os.environ.get("RIBODIFFUSION_JOBS_DIR")
            or "/data1024/macromnex/runtime/ribodiffusion_mcp/jobs"
        )
        self.jobs_dir = jobs_dir or Path(configured_root)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._running_jobs: Dict[str, subprocess.Popen] = {}
        self._job_threads: Dict[str, threading.Thread] = {}

    def submit_job(
        self,
        script_path: str,
        args: Dict[str, Any] = None,
        job_name: str = None,
        cli_args: Optional[List[str]] = None,
        output_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Submit a new job for background execution."""
        args = args or {}
        job_id = str(uuid.uuid4())[:8]
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}
        job_dir.mkdir(parents=True, exist_ok=True)

        # Save job metadata
        metadata = {
            "job_id": job_id,
            "job_name": job_name or f"job_{job_id}",
            "script": script_path,
            "args": args,
            "output_dir": str(Path(output_dir).expanduser().resolve()) if output_dir else str(job_dir),
            "status": JobStatus.PENDING.value,
            "submitted_at": datetime.now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "error": None
        }

        self._save_metadata_safe(job_id, metadata)

        # Start job in background
        self._start_job(job_id, script_path, args, job_dir, cli_args, output_dir)

        return {
            "status": "submitted",
            "job_id": job_id,
            "message": f"Job submitted. Use get_job_status('{job_id}') to check progress."
        }

    def _start_job(
        self,
        job_id: str,
        script_path: str,
        args: Dict,
        job_dir: Path,
        cli_args: Optional[List[str]] = None,
        output_dir: Optional[str] = None,
    ):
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

                output_path = (
                    Path(output_dir).expanduser().resolve()
                    if output_dir else job_dir.resolve()
                )
                output_path.mkdir(parents=True, exist_ok=True)
                resolved_cli_args = cli_args
                if resolved_cli_args is None:
                    resolved_cli_args = []
                    for key, value in args.items():
                        if value is not None and key != "output_dir":
                            resolved_cli_args.extend(
                                [f"--{key.replace('_', '-')}", str(value)]
                            )
                else:
                    resolved_cli_args = [str(value) for value in resolved_cli_args]

                if "--output-dir" in resolved_cli_args:
                    index = resolved_cli_args.index("--output-dir")
                    del resolved_cli_args[index:index + 2]
                cmd = [sys.executable, script_path, *resolved_cli_args]
                cmd.extend(["--output-dir", str(output_path)])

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
                    if metadata["status"] != JobStatus.CANCELLED.value:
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
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}
        output_dir_path = Path(metadata.get("output_dir", job_dir)).resolve()
        output_files = list(job_dir.glob("*.json"))
        if output_dir_path != job_dir and output_dir_path.is_dir():
            output_files.extend(output_dir_path.glob("*.json"))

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
        if output_dir_path != job_dir and output_dir_path.is_dir():
            output_dir_files.extend(str(f) for f in output_dir_path.iterdir() if f.is_file())

        return {
            "status": "success",
            "result": results,
            "output_files": output_dir_files,
            "job_dir": str(job_dir)
        }

    def get_job_log(self, job_id: str, tail: int = 50) -> Dict[str, Any]:
        """Get log output from a job."""
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}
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
        if self._job_dir(job_id) is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}
        process = self._running_jobs.get(job_id)
        if process is not None:
            metadata = self._load_metadata_safe(job_id)
            if metadata:
                metadata["status"] = JobStatus.CANCELLED.value
                metadata["completed_at"] = datetime.now().isoformat()
                self._save_metadata_safe(job_id, metadata)
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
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
            job_dir = self._job_dir(job_id)
            if job_dir is None:
                raise ValueError(f"Invalid job id: {job_id}")
            meta_file = job_dir / "metadata.json"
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
            job_dir = self._job_dir(job_id)
            if job_dir is None:
                return None
            meta_file = job_dir / "metadata.json"
            if meta_file.exists():
                with open(meta_file) as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load metadata for job {job_id}: {e}")
        return None

    def _job_dir(self, job_id: str) -> Optional[Path]:
        """Resolve an existing job id strictly under jobs_dir."""
        if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{8}", job_id):
            return None
        candidate = (self.jobs_dir / job_id).resolve()
        jobs_root = self.jobs_dir.resolve()
        try:
            candidate.relative_to(jobs_root)
        except ValueError:
            return None
        return candidate

# Global job manager instance
job_manager = JobManager()
