# RiboDiffusion MCP - Test Status

## Current Status

This document was previously presented as a completed production validation.
That claim was not supported: audit cycle 1 found synthesized batch results,
a mock path labelled as full diffusion, broken async job execution, unsafe job
id handling, and invalid installation instructions.

## Verified by audit cycle 1

- The FastMCP stdio server starts and exposes 14 tools.
- Structure analysis and sequence generation work on small fixtures.
- Concurrent CPU sequence-generation jobs can complete when the interpreter is
  available.
- The official reference environment can construct the RiboDiffusion model and
  execute a CUDA tensor on the available Tesla T4.

## Not verified or unavailable

- Real RiboDiffusion L3 inference: the official checkpoint was not available.
- Claude Code and Gemini CLI registration: vendor CLIs are not installed.
- Production readiness: not established.

## Evidence

See `/data1024/macromnex/evidence/ribodiffusion_mcp/` and the review report
`/root/workspace/review report/ribodiffusion_mcp/`.

**Status: NOT PRODUCTION-READY - L3 BLOCKED BY MISSING CHECKPOINT**
