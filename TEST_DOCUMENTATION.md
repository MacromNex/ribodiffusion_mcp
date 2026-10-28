# RiboDiffusion MCP - Test Documentation

## Scope

Regression coverage lives in `tests/test_regressions.py`. It exercises the
MCP server, job manager, structure and sequence tools, batch entrypoints, and
the strict full-model boundary.

## Test Categories

| Category | Status | Notes |
|---|---|---|
| MCP stdio discovery | verified | 14 tools are listed by a real client |
| Structure analysis | verified on fixtures | no secondary-structure predictor |
| Sequence generation | verified on fixtures | rejects non-positive counts |
| Minimal inverse folding | heuristic only | not a trained-model result |
| Full diffusion inference | blocked | official checkpoint unavailable |
| Batch processing | verified on fixtures | invalid files fail closed |
| Job lifecycle | verified | interpreter, cancellation, traversal covered |
| Host CLI integration | not tested | Claude/Gemini CLIs absent |

## Running Tests

```bash
./env/bin/python -m pytest -q tests/test_regressions.py
```

A full model run additionally requires an official RiboDiffusion checkout with
`main.py` and `ckpts/exp_inf.pth`, exposed through `RIBODIFFUSION_HOME` and
`RIBODIFFUSION_PYTHON`.

## Known Limitations

- No checkpoint is bundled; the full model fails closed when it is absent.
- The minimal inverse-folding tool is a heuristic mock and is labelled as such.
- Secondary-structure prediction is not implemented.
- Real-model CPU/GPU parity and scientific completeness remain unverified until
  the official checkpoint is supplied.

**Status: NOT FULLY VALIDATED**
