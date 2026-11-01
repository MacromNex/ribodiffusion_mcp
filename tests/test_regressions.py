"""Regression tests for the audit findings in BUG-RIBODIFFUSION-001..015."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
PYTHON = Path(sys.executable)

sys.path.insert(0, str(SRC))
sys.path.insert(0, str(SCRIPTS))


def _wait_for_terminal(manager, job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = manager.get_job_status(job_id)
        if status.get("status") in {"completed", "failed", "cancelled"}:
            return status
        time.sleep(0.05)
    raise AssertionError(f"job did not finish: {manager.get_job_status(job_id)}")


def _write_test_pdb(path: Path, residues: list[tuple[str, tuple[float, float, float]]]) -> Path:
    lines = ["HEADER    RNA REGRESSION TEST"]
    for residue_index, (residue_name, (x, y, z)) in enumerate(residues, start=1):
        atom_name = "N9" if residue_name in {"A", "G"} else "N1"
        lines.append(
            f"ATOM  {residue_index:5d} {atom_name:>4s} {residue_name:>3s} B{residue_index:4d}    "
            f"{x:8.3f}{y:8.3f}{z:8.3f}  1.00 20.00           N"
        )
    lines.append("END")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")
    return path


def test_job_manager_uses_current_interpreter_and_blocks_path_traversal(tmp_path: Path) -> None:
    from jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    script = tmp_path / "interpreter_job.py"
    script.write_text(
        "import json, pathlib, sys\n"
        "out = pathlib.Path(sys.argv[sys.argv.index('--output-dir') + 1])\n"
        "out.mkdir(parents=True, exist_ok=True)\n"
        "(out / 'result.json').write_text(json.dumps({'executable': sys.executable}))\n",
        encoding="ascii",
    )

    submitted = manager.submit_job(str(script), job_name="interpreter")
    assert submitted["status"] == "submitted"
    assert _wait_for_terminal(manager, submitted["job_id"])["status"] == "completed"

    result = manager.get_job_result(submitted["job_id"])
    assert result["status"] == "success"
    assert Path(result["result"]["result"]["executable"]).resolve() == PYTHON.resolve()

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "job.log").write_text("outside\n", encoding="ascii")
    traversal = manager.get_job_log(str(outside))
    assert traversal["status"] == "error"


def test_cancel_job_has_cancelled_terminal_state(tmp_path: Path) -> None:
    from jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    script = tmp_path / "sleep_job.py"
    script.write_text("import time\ntime.sleep(30)\n", encoding="ascii")

    submitted = manager.submit_job(str(script), job_name="cancel")
    deadline = time.monotonic() + 5
    while submitted["job_id"] not in manager._running_jobs and time.monotonic() < deadline:
        time.sleep(0.02)

    cancelled = manager.cancel_job(submitted["job_id"])
    assert cancelled["status"] == "success"
    assert _wait_for_terminal(manager, submitted["job_id"])["status"] == "cancelled"


def test_structure_analysis_honors_flags_model_selection_and_unique_contacts(
    tmp_path: Path,
) -> None:
    from rna_structure_analysis import analyze_rna_structure

    sample = ROOT / "examples" / "data" / "sample_rna.pdb"
    output = tmp_path / "analysis"
    result = analyze_rna_structure(
        str(sample),
        output_dir=str(output),
        compute_contacts=False,
        compute_secondary_structure=False,
    )
    assert result["status"] == "success"
    assert "contacts" not in result

    with pytest.raises(ValueError, match="secondary structure"):
        analyze_rna_structure(
            str(sample),
            output_dir=str(tmp_path / "unsupported"),
            compute_contacts=False,
            compute_secondary_structure=True,
        )

    two_models = tmp_path / "two_models.pdb"
    source_atoms = [
        line
        for line in sample.read_text(encoding="ascii").splitlines()
        if line.startswith(("ATOM", "HETATM"))
    ]
    two_models.write_text(
        "\n".join(
            [
                "MODEL        1",
                *source_atoms,
                "ENDMDL",
                "MODEL        2",
                *source_atoms,
                "ENDMDL",
                "END",
            ]
        )
        + "\n",
        encoding="ascii",
    )
    model_result = analyze_rna_structure(
        str(two_models),
        output_dir=str(tmp_path / "models"),
        compute_contacts=False,
        compute_secondary_structure=False,
    )
    assert model_result["statistics"]["total_residues"] == 2

    synthetic = _write_test_pdb(
        tmp_path / "synthetic_contact.pdb",
        [("A", (0, 0, 0)), ("A", (30, 0, 0)), ("A", (60, 0, 0)),
         ("A", (90, 0, 0)), ("A", (120, 0, 0)), ("A", (3, 0, 0))],
    )
    contact_result = analyze_rna_structure(
        str(synthetic),
        output_dir=str(tmp_path / "contacts"),
        compute_contacts=True,
        compute_secondary_structure=False,
    )
    contacts = contact_result["contacts"]
    assert contacts["num_contacts"] == 1
    assert contacts["contacts"][0][:2] == (0, 5)
    assert contacts["contact_density"] == pytest.approx(1 / 15)


def test_sequence_generation_rejects_non_positive_counts() -> None:
    from rna_sequence_generation import generate_rna_sequences

    config = {
        "generation": {"num_sequences": 0, "sequence_length": 10, "seed": 42},
        "composition": {
            "nucleotide_frequencies": {"A": 0.25, "G": 0.25, "C": 0.25, "U": 0.25},
            "gc_content_target": 0.5,
            "gc_tolerance": 1.0,
            "avoid_homopolymers": False,
            "max_homopolymer_length": 4,
        },
        "diversity": {"ensure_uniqueness": False, "compute_diversity": False},
        "analysis": {"compute_properties": False},
        "output": {"save_fasta": False, "save_json": False, "save_analysis": False},
    }
    result = generate_rna_sequences(config=config)
    assert result["status"] == "failed"
    assert "num_sequences" in result["error"]


def test_minimal_inverse_folding_temperature_changes_sampling(tmp_path: Path) -> None:
    from rna_inverse_folding_minimal import get_default_config, run_rna_inverse_folding

    sample = ROOT / "examples" / "data" / "R1107.pdb"
    cold_config = get_default_config()
    cold_config["eval"]["n_samples"] = 3
    cold = run_rna_inverse_folding(
        str(sample),
        cold_config,
        output_dir=str(tmp_path / "cold"),
        temperature=0.2,
    )
    hot_config = get_default_config()
    hot_config["eval"]["n_samples"] = 3
    hot = run_rna_inverse_folding(
        str(sample),
        hot_config,
        output_dir=str(tmp_path / "hot"),
        temperature=2.0,
    )
    assert cold["generated_sequences"] != hot["generated_sequences"]
    assert cold["generation_mode"] == "heuristic_mock"
    assert hot["generation_mode"] == "heuristic_mock"


def test_full_model_fails_closed_without_checkpoint(tmp_path: Path, monkeypatch) -> None:
    import rna_inverse_folding

    monkeypatch.setattr(
        rna_inverse_folding,
        "_resolve_official_home",
        lambda: (None, None),
    )
    result = rna_inverse_folding.rna_inverse_folding(
        str(ROOT / "examples" / "data" / "R1107.pdb"),
        output_dir=str(tmp_path / "full"),
        n_samples=1,
        sampling_steps=1,
        device="cpu",
    )
    assert result["status"] == "unavailable"
    assert "checkpoint" in result["error"].lower()
    assert "generated_sequences" not in result


def test_full_model_adapter_uses_official_entrypoint(tmp_path: Path, monkeypatch) -> None:
    import rna_inverse_folding

    official = tmp_path / "official"
    (official / "ckpts").mkdir(parents=True)
    (official / "ckpts" / "exp_inf.pth").write_bytes(b"checkpoint")
    (official / "main.py").write_text(
        "import json, pathlib, sys\n"
        "args = sys.argv\n"
        "if '--config.device' in args:\n"
        "    raise SystemExit('config.device must not be overridden')\n"
        "pdb = args[args.index('--PDB_file') + 1]\n"
        "folder = args[args.index('--save_folder') + 1]\n"
        "fasta = pathlib.Path(folder) / 'fasta'\n"
        "fasta.mkdir(parents=True, exist_ok=True)\n"
        "(fasta / (pathlib.Path(pdb).stem + '_0.fasta')).write_text('>sample\\nACGU\\n')\n"
        "(pathlib.Path(folder) / 'official_result.json').write_text(json.dumps({'loaded': 'exp_inf.pth'}))\n",
        encoding="ascii",
    )
    monkeypatch.setenv("RIBODIFFUSION_HOME", str(official))
    monkeypatch.setenv("RIBODIFFUSION_PYTHON", str(PYTHON))

    result = rna_inverse_folding.rna_inverse_folding(
        str(ROOT / "examples" / "data" / "sample_rna.pdb"),
        output_dir=str(tmp_path / "full-output"),
        n_samples=1,
        sampling_steps=2,
        device="cpu",
    )
    assert result["status"] == "success"
    assert result["generation_mode"] == "official_diffusion"
    assert result["generated_sequences"] == ["ACGU"]


def test_batch_scripts_fail_for_missing_inputs(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing.pdb")
    broken_input = tmp_path / "malformed.pdb"
    broken_input.write_text("HEADER NOT A PDB\nEND\n", encoding="ascii")
    structure = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_structure_analysis.py"),
            "--input-file",
            missing,
            "--output-dir",
            str(tmp_path / "batch-structure"),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert structure.returncode != 0
    assert not (tmp_path / "batch-structure" / "batch_results.json").exists()

    malformed = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_structure_analysis.py"),
            "--input-file",
            str(broken_input),
            "--output-dir",
            str(tmp_path / "batch-malformed"),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert malformed.returncode != 0
    assert not (tmp_path / "batch-malformed" / "batch_results.json").exists()

    folding = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_inverse_folding.py"),
            "--input-file",
            missing,
            "--output-dir",
            str(tmp_path / "batch-folding"),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert folding.returncode != 0


def test_batch_structure_cli_writes_parseable_json(tmp_path: Path) -> None:
    output = tmp_path / "batch"
    result = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_structure_analysis.py"),
            "--input-file",
            str(ROOT / "examples" / "data" / "sample_rna.pdb"),
            "--input-file",
            str(ROOT / "examples" / "data" / "R1107.pdb"),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads((output / "batch_results.json").read_text())
    assert payload["status"] == "completed"
    assert payload["num_files"] == 2
    assert len(payload["results"]) == 2
    assert payload["results"][1]["statistics"]["total_residues"] == 69


def test_batch_structure_preserves_existing_json_when_write_fails(
    tmp_path: Path, monkeypatch
) -> None:
    import batch_structure_analysis

    output = tmp_path / "batch-atomic"
    output.mkdir()
    final = output / "batch_results.json"
    final.write_text('{"old": true}\n')

    def fail_write(*args, **kwargs):
        raise RuntimeError("intentional serialization failure")

    monkeypatch.setattr(batch_structure_analysis, "save_json_results", fail_write)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "batch_structure_analysis.py",
            "--input-file",
            str(ROOT / "examples" / "data" / "sample_rna.pdb"),
            "--output-dir",
            str(output),
        ],
    )
    with pytest.raises(RuntimeError, match="intentional"):
        batch_structure_analysis.main()
    assert final.read_text() == '{"old": true}\n'
    assert not list(output.glob(".*.tmp"))


def test_batch_inverse_cli_writes_fasta_for_string_sequences(tmp_path: Path) -> None:
    output = tmp_path / "batch-fold"
    result = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_inverse_folding.py"),
            "--input-file",
            str(ROOT / "examples" / "data" / "sample_rna.pdb"),
            "--input-file",
            str(ROOT / "examples" / "data" / "R1107.pdb"),
            "--n-samples",
            "1",
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads((output / "batch_inverse_folding_results.json").read_text())
    assert payload["num_files"] == 2
    assert len(payload["results"]) == 2
    fasta = (output / "batch_sequences.fasta").read_text()
    assert fasta.count(">") == 2
    assert "sample_rna" in fasta
    assert "R1107" in fasta


def test_batch_inverse_preserves_existing_outputs_when_json_fails(
    tmp_path: Path, monkeypatch
) -> None:
    import batch_inverse_folding

    output = tmp_path / "batch-fold-atomic"
    output.mkdir()
    final_json = output / "batch_inverse_folding_results.json"
    final_fasta = output / "batch_sequences.fasta"
    final_json.write_text('{"old": true}\n')
    final_fasta.write_text(">old\nACGU\n")

    def fail_write(*args, **kwargs):
        raise RuntimeError("intentional serialization failure")

    monkeypatch.setattr(batch_inverse_folding, "save_json_results", fail_write)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "batch_inverse_folding.py",
            "--input-file",
            str(ROOT / "examples" / "data" / "sample_rna.pdb"),
            "--n-samples",
            "1",
            "--output-dir",
            str(output),
        ],
    )
    with pytest.raises(RuntimeError, match="intentional"):
        batch_inverse_folding.main()
    assert final_json.read_text() == '{"old": true}\n'
    assert final_fasta.read_text() == ">old\nACGU\n"
    assert not list(output.glob(".*.tmp"))


@pytest.mark.parametrize("n_samples", [0, -1])
def test_batch_inverse_rejects_non_positive_samples(
    tmp_path: Path, n_samples: int
) -> None:
    output = tmp_path / f"batch-fold-{n_samples}"
    result = subprocess.run(
        [
            str(PYTHON),
            str(SCRIPTS / "batch_inverse_folding.py"),
            "--input-file",
            str(ROOT / "examples" / "data" / "sample_rna.pdb"),
            "--n-samples",
            str(n_samples),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert not (output / "batch_inverse_folding_results.json").exists()
    assert not (output / "batch_sequences.fasta").exists()


def test_validate_pdb_file_counts_unique_residues() -> None:
    import server

    result = server.validate_pdb_file(str(ROOT / "examples" / "data" / "R1107.pdb"))
    assert result["status"] == "success"
    assert result["total_atoms"] == 1461
    assert result["rna_residues"] == 69
    assert sum(result["rna_composition"].values()) == 69


def test_validate_pdb_file_uses_first_model(tmp_path: Path) -> None:
    import server

    sample = ROOT / "examples" / "data" / "sample_rna.pdb"
    atoms = [
        line
        for line in sample.read_text().splitlines()
        if line.startswith(("ATOM", "HETATM"))
    ]
    multiline = tmp_path / "multi_model.pdb"
    multiline.write_text(
        "\n".join(
            [
                "MODEL        1",
                *atoms,
                "ENDMDL",
                "MODEL        2",
                *atoms,
                "ENDMDL",
                "END",
            ]
        )
        + "\n"
    )
    result = server.validate_pdb_file(str(multiline))
    assert result["total_atoms"] == len(atoms)
    assert result["rna_residues"] == 2
    assert result["rna_composition"] == {"A": 1, "U": 1}


def test_readme_tool_listing_command_uses_fastmcp_client() -> None:
    readme = (ROOT / "README.md").read_text()
    match = re.search(r"```bash\n(# Test server directly\n.*?)```", readme, re.DOTALL)
    assert match is not None
    command = match.group(1)
    env = os.environ.copy()
    env["PATH"] = f"{PYTHON.parent}:{env.get('PATH', '')}"
    result = subprocess.run(
        ["bash", "-lc", command],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    tools = set(ast.literal_eval(result.stdout.strip()))
    assert len(tools) == 14
    assert "validate_pdb_file" in tools


def test_readme_job_directory_command_uses_configured_storage(
    tmp_path: Path,
) -> None:
    readme = (ROOT / "README.md").read_text()
    match = re.search(
        r"```bash\n(# Check the configured job directory\n.*?)```",
        readme,
        re.DOTALL,
    )
    assert match is not None
    jobs_dir = tmp_path / "configured-jobs"
    env = os.environ.copy()
    env["RIBODIFFUSION_JOBS_DIR"] = str(jobs_dir)
    result = subprocess.run(
        ["bash", "-lc", match.group(1)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert jobs_dir.is_dir()


def test_sync_tools_self_test_exits_success() -> None:
    result = subprocess.run(
        [str(PYTHON), str(ROOT / "test_sync_tools.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "Results: 5/5 tests passed" in result.stdout


def test_sync_tools_self_test_exits_nonzero_on_failure(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["RIBODIFFUSION_TEST_PDB"] = str(tmp_path / "missing.pdb")
    result = subprocess.run(
        [str(PYTHON), str(ROOT / "test_sync_tools.py")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode != 0
    assert "Results: 5/5 tests passed" not in result.stdout
    assert "tests passed" in result.stdout


def test_self_test_runners_reject_temp_root_outside_data() -> None:
    env = os.environ.copy()
    env["RIBODIFFUSION_TMP_ROOT"] = "/tmp/ribodiffusion-forbidden"
    for command in (
        [str(PYTHON), str(ROOT / "test_sync_tools.py")],
        [
            str(PYTHON),
            str(ROOT / "tests" / "run_integration_tests.py"),
            str(ROOT / "src" / "server.py"),
        ],
    ):
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode != 0
        assert "must be under /data1024" in result.stderr


def test_integration_runner_uses_supported_fastmcp_api(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            str(PYTHON),
            str(ROOT / "tests" / "run_integration_tests.py"),
            str(ROOT / "src" / "server.py"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
    assert "Test Summary: 5/5 passed" in result.stdout


def test_integration_runner_exits_nonzero_on_failure(tmp_path: Path) -> None:
    project = tmp_path / "broken-project"
    server = project / "src" / "server.py"
    server.parent.mkdir(parents=True)
    server.write_text("raise SystemExit('intentional startup failure')\n")
    result = subprocess.run(
        [
            str(PYTHON),
            str(ROOT / "tests" / "run_integration_tests.py"),
            str(server),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode != 0
    assert "Test Summary: 0/5 passed" in result.stdout


def test_no_removed_fastmcp_tool_api_patterns() -> None:
    offenders = []
    current_test = Path(__file__).resolve()
    for path in sorted(ROOT.glob("test_*.py")) + sorted((ROOT / "tests").glob("*.py")):
        if path.resolve() == current_test:
            continue
        text = path.read_text()
        for pattern in (".fn(", ".func(", "mcp.tools", "get_tools(", "get_tool("):
            if pattern in text:
                offenders.append(f"{path.relative_to(ROOT)}: {pattern}")
    assert not offenders, offenders


def test_server_translates_full_model_arguments_without_duplicate_output(tmp_path: Path) -> None:
    import server
    from unittest.mock import patch

    captured = {}

    def fake_submit(**kwargs):
        captured.update(kwargs)
        return {"status": "submitted", "job_id": "deadbeef"}

    with patch.object(server.job_manager, "submit_job", side_effect=fake_submit):
        result = server.submit_rna_inverse_folding(
            pdb_file=str(ROOT / "examples" / "data" / "R1107.pdb"),
            output_dir=str(tmp_path / "out"),
            n_samples=2,
            sampling_steps=3,
            device="cpu",
        )

    assert result["status"] == "submitted"
    assert captured["cli_args"][0].endswith("R1107.pdb")
    assert "--output-dir" not in captured["cli_args"]
    assert captured["output_dir"] == str(tmp_path / "out")
    assert "--sampling-steps" in captured["cli_args"]
    assert "--device" in captured["cli_args"]


def test_installation_and_docs_match_supported_commands() -> None:
    setup = (ROOT / "quick_setup.sh").read_text(encoding="utf-8")
    assert "torch-cluster" in setup
    assert "torch-scatter" in setup

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for broken in (
        "scripts/analyze_rna_structure_simple.py",
        "scripts/generate_rna_sequences.py",
        "scripts/inverse_fold_rna_simple.py",
        "productions-ready",
        "production-ready",
    ):
        assert broken not in readme
    assert readme.count("--compute-contacts") >= 1
    assert "--pattern" not in readme
    assert "temperature" not in readme or "heuristic" in readme.lower()
    assert "fastmcp install src/server.py" not in readme
    assert "fastmcp dev src/server.py" not in readme
    assert "fastmcp install mcp-json" in readme


def test_documentation_no_longer_claims_unverified_production_approval() -> None:
    checked = [
        ROOT / "FINAL_TEST_REPORT.md",
        ROOT / "TEST_DOCUMENTATION.md",
        ROOT / "VALIDATION_CHECKLIST.md",
        ROOT / "readme_info.json",
    ]
    for path in checked:
        text = path.read_text(encoding="utf-8").lower()
        assert "approved for production deployment" not in text
        assert "is **production-ready**" not in text
        assert "production-ready** for" not in text
        assert "100% success" not in text or "not verified" in text

