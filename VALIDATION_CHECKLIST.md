# RiboDiffusion MCP - Validation Checklist

## Verified locally

- [x] MCP server imports and initializes over stdio
- [x] 14 tools are discoverable with input schemas
- [x] Structure analysis on the bundled PDB fixtures
- [x] Sequence generation validates positive bounded counts
- [x] Job manager uses the active interpreter and validates job ids
- [x] Cancellation preserves a `cancelled` terminal state
- [x] Batch tools reject missing or malformed inputs
- [x] Regression tests cover the audited P0/P1 paths

## Not verified

- [ ] Real RiboDiffusion L3 inference (checkpoint unavailable)
- [ ] CPU/GPU parity for the official model
- [ ] Claude Code registration and real invocation
- [ ] Gemini CLI registration and real invocation
- [ ] Production security review for multi-tenant deployment
- [ ] Secondary-structure prediction (not implemented)

## Sign-Off

**Status: NOT APPROVED FOR PRODUCTION**

Production approval requires a real L3 run, host-client verification, and
security review. The absence of those checks is not treated as success.
