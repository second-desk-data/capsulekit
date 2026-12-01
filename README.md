# CapsuleKit

Inspect and verify sealed software capsules before you trust what they claim.

A capsule is a package that states, in structured terms, what a piece of software is, what it does, what it refuses to do, and what it needs. The statements are bound to the exact bytes by content hashes, and the headline claims are carried by executable proof checks that a verifier runs again before believing a word. This repo is the open core of CapsuleKit: 2 MCP tools, 54 tests, Python standard library only, nothing to install. The format is defined in SPEC.md (capsule format 1.0).

## Tools

| Tool | What it returns |
|---|---|
| `capsule_inspect` | A capsule's self description in one read: identity, purpose, capabilities with typed inputs and outputs, interfaces, requirements, and provenance. Nothing in the capsule executes. |
| `capsule_verify` | One verdict object, VERIFIED, FAILED, or INVALID, after recomputing the manifest digest and every file hash and running the capsule's bundled proof checks again in separate processes. |

## Setup

1. Clone this repo. There is nothing to install; the kit runs on the Python 3 standard library alone.
2. Start the MCP server: `PYTHONPATH=src python3 -m capsulekit serve`

The same work is on the command line:

```bash
PYTHONPATH=src python3 -m capsulekit inspect examples/tiny-capsule
PYTHONPATH=src python3 -m capsulekit verify examples/tiny-capsule
```

Run the tests with `PYTHONPATH=src python3 -m unittest discover -s tests -t .`

## Example

`examples/tiny-capsule` is a complete, sealed, working capsule of a two function calculator. Verify it and the verdict is VERIFIED. Change one byte in any file inside it and verify again: the verdict flips to FAILED, and the verdict names the file that changed.

## Limits

- A capsule proves that its statements match its bytes and that its proof checks pass. It cannot prove a claim nobody wrote a check for.
- Verification runs the capsule's own proof checks in separate python3 processes. Treat an unknown capsule's checks as code you are choosing to run, because that is what they are.
- This kit claims exact understanding with proof. It claims no token savings and no new agent language, and its own demo above is the evidence it offers.
- No key is needed. The server runs locally and reads capsules by path.
- This repo is the free tool layer. The packer that drafts a capsule from an existing codebase, the worked capsules of two real products, and the integration guides are in the full package, sold under its own license terms.

## License

MIT for this open core repository. See LICENSE.
