# Capsule Format — Specification, Version 1.0

A **capsule** is a self describing artifact package. Any codebase,
tool, dataset, or plugin can ship as a capsule. An agent that finds a
capsule can know, in one read, exactly what the artifact is, what it
claims to do, and what it refuses to do — and can then *prove* those
claims by re running the capsule's bundled checks and recomputing its
content hashes, without trusting the author's word.

The format is machine first: every statement in a capsule is
structured data with an exact type, not prose. It is also human
auditable, deliberately. A capsule a machine can verify and a human
can audit is worth more than one locked to either reader. Nothing in
this format is designed to be unreadable by people, and no claim is
made that the format saves tokens or replaces any language. The claim
is narrower and testable: **instant, exact understanding, with proof.**

## 1. Layout

A capsule is a directory (distributed as the directory itself or as a
single `.zip` of it) containing:

```
capsule.json          the manifest (required, exactly this name)
checks/               executable proof checks referenced by the manifest
<payload files>       the artifact's own files, at their original
                      relative paths (src/…, tests/…, data/…, …)
```

Rules:

- Every file in the capsule except `capsule.json` itself is payload,
  and every payload file must be listed in the manifest's `files`
  array with its SHA-256 hash and byte size. An unlisted payload
  file, a missing listed file, or a hash mismatch is a verification
  failure.
- Check files live under `checks/` and are payload like everything
  else: they are hashed and bound by the manifest they serve.
- Paths are relative, POSIX style (`/` separators), never absolute,
  never containing `..`.

## 2. The manifest

`capsule.json` is a single JSON object. Field order is not
significant. Unknown fields are permitted at any level (forward
compatibility) and are covered by the digest, so they cannot be
smuggled in after sealing.

### 2.1 Required top level fields

| Field | Type | Meaning |
|---|---|---|
| `capsule_format` | string | Exactly `"1.0"` for this version of the format. |
| `identity` | object | Who and what this artifact is (§2.2). |
| `purpose` | object | Exact statements of what it does and does not do (§2.3). |
| `capabilities` | array | What it can do, with typed inputs and outputs (§2.4). |
| `interfaces` | array | How to invoke it (§2.5). |
| `data_schemas` | array | Schemas of data it consumes or produces (§2.6). May be empty. |
| `requirements` | object | What it needs to run (§2.7). |
| `provenance` | object | Who made the capsule, when, and whether a human confirmed it (§2.8). |
| `files` | array | The content binding: every payload file, hashed (§2.9). |
| `proof` | object | The bundled checks that demonstrate the claims (§2.10). |
| `digest` | object | The manifest digest (§3). Absent means unsealed, which is structurally invalid for verification. |

### 2.2 `identity`

| Field | Type | Rules |
|---|---|---|
| `id` | string | Unique, lowercase, `[a-z0-9._/-]`, e.g. `seconddesk/sealpath`. |
| `name` | string | Human and machine readable display name. |
| `version` | string | Semantic version `MAJOR.MINOR.PATCH`. |
| `kind` | string | One of `library`, `tool`, `dataset`, `plugin`, `service`, `mcp-server`, `bundle`. |
| `summary` | string | One exact sentence stating what the artifact is. |
| `publisher` | object | `{name}` required; `contact`, `url` optional. |
| `license` | string | The license or terms identifier, exact. |
| `homepage` | string or null | Optional. |

### 2.3 `purpose`

- `does`: array of strings, at least one. Each string is a single,
  exact, falsifiable statement of behaviour ("Verifies ES256
  signatures on SD-JWT mandates"), never marketing language.
- `does_not`: array of strings. Explicit non goals and refusals
  ("Does not submit disputes to any processor"). May be empty, but a
  capsule whose human confirmer has thought about scope will rarely
  leave it empty.

### 2.4 `capabilities`

Each entry:

| Field | Type | Rules |
|---|---|---|
| `id` | string | Slug, unique within the capsule. |
| `description` | string | One exact sentence. |
| `inputs` | object | Map of parameter name to type spec. May be empty. |
| `outputs` | object | Map of result name to type spec. May be empty. |

A **type spec** is either a string naming a primitive type —
`string`, `integer`, `number`, `boolean`, `object`, `array`,
`bytes`, `any` — or an object `{"type": <primitive>, ...}` that may
add `items` (a type spec, for arrays), `fields` (a name to type spec
map, for objects), `format` (a string, e.g. `date-time`, `sha256`),
and `description`.

### 2.5 `interfaces`

Each entry: `type` (one of `python-api`, `cli`, `mcp`, `http`,
`file`), `name`, and `entry` (the exact entry point: a module path,
a command line, a URL template, or a file name). `inputs` and
`outputs` may be included with the same typing rules as §2.4.

### 2.6 `data_schemas`

Each entry: `name`, `format` (e.g. `json`, `csv`, `pdf`), and
`fields`: an array of `{name, type}` where `type` is a type spec.

### 2.7 `requirements`

- `runtime`: string, required (e.g. `"python>=3.10"`).
- `dependencies`: array of strings (exact package names or
  requirement specifiers). An empty array is a claim: no third party
  dependencies. That claim is checkable by import scanning, and the
  pack tool checks it while drafting.
- `network`: one of `none`, `optional`, `required`.
- `os`: optional array of strings.

### 2.8 `provenance`

- `created_by`: string, required (tool and version, or a person's
  name).
- `created_at`: ISO 8601 string, optional.
- `source`: string, optional (where the payload came from).
- `confirmation`: required, one of `draft` or `confirmed`. `draft`
  means a tool generated the manifest and no human has confirmed its
  claims yet. Verifiers report this field verbatim in the verdict;
  agents are expected to weigh it. Sealing (§3) binds content; it
  does not upgrade confirmation. Only a human edits `draft` to
  `confirmed`, after reading the claims.
- `sealed_at`: ISO 8601 string, written by the seal step.

### 2.9 `files`

Each entry: `path` (per §1 rules), `sha256` (64 lowercase hex),
`bytes` (integer, exact size), `role` (one of `code`, `test`, `doc`,
`data`, `check`, `config`, `other`).

### 2.10 `proof`

- `checks`: array, at least one entry. Each entry: `id` (slug),
  `file` (path under `checks/`, listed in `files` with role
  `check`), `proves` (the exact claim the check demonstrates),
  `timeout_seconds` (integer 1–3600, default 60).

**Check contract.** A check is a Python file run as
`python -I <file>` in a separate process with a scrubbed environment
and a temporary working directory. The environment contains
`CAPSULE_ROOT`, the absolute path of the capsule directory, so a
check can locate its payload. A check signals its result two ways,
which must agree: exit code 0 for pass, non zero for fail; and a
final stdout line containing a JSON object
`{"result": "pass"|"fail", "detail": "<one line>"}`. A check that
exceeds its timeout is an `error` result.

Process isolation is not a security sandbox. Verifying a capsule
from an untrusted source should use static mode (§4) or run full
verification inside a real sandbox. The format states this plainly
because a proof mechanism that oversells its isolation would fail
its own standard.

## 3. The digest and sealing

The manifest digest binds every claim in the manifest:

```
digest.value = SHA-256( canonical(manifest without the "digest" field) )
canonical(x) = UTF-8 bytes of JSON serialized with sorted keys,
               separators (",", ":"), and no ASCII escaping
               beyond what JSON requires
```

**Sealing** a capsule means: recompute the `files` array from the
bytes on disk, recompute the digest, and write both into
`capsule.json` with `provenance.sealed_at` set. Any later edit to
any claim, any payload byte, or any check changes a hash or the
digest, and verification fails. Sealing is a tool operation
(`capsulekit seal`); it asserts content integrity, not truth.
Truth of the claims is what the proof checks are for, and
confirmation (§2.8) records whether a human has vouched for them.

## 4. Verification and the verdict

Verification has two modes:

- **static**: parse the manifest, validate its structure against
  this specification, recompute the digest, and recompute every
  file hash. No code is executed.
- **full**: static verification, then run every bundled check per
  the contract in §2.10.

The verdict is a single JSON object, designed to be consumed by an
agent in one read:

```json
{
  "capsulekit": "0.1.0",
  "format": "1.0",
  "id": "seconddesk/sealpath",
  "name": "SealPath",
  "version": "1.0.0",
  "verdict": "VERIFIED",
  "mode": "full",
  "confirmation": "confirmed",
  "structure": {"ok": true, "errors": []},
  "digest_ok": true,
  "hashes": {"files": 41, "ok": 41, "mismatches": [], "missing": [], "unlisted": []},
  "checks": [{"id": "imports", "result": "pass", "seconds": 0.42, "detail": "imported 13 modules"}],
  "errors": []
}
```

Verdict values:

- `VERIFIED` — structure valid, digest matches, every hash matches,
  and (in full mode) every check passed.
- `FAILED` — the capsule parsed and is structurally valid, but a
  hash, the digest, or a check failed. The artifact is not what its
  manifest says it is, or its proof does not hold.
- `INVALID` — the capsule cannot be parsed or violates the format's
  structure. There is nothing trustworthy to verify against.

## 5. Inspection

Inspection is the read only half of the design: parse the manifest
and return its claims distilled (identity, purpose, capabilities,
interfaces, requirements, proof inventory, file inventory, digest,
confirmation) in one JSON object, executing nothing and hashing
nothing. An agent inspects first to decide whether an artifact is
relevant, then verifies to decide whether it is trustworthy.

## 6. Versioning

`capsule_format` versions the format, independently of any
artifact's own `version`. Format 1.0 readers must reject a manifest
whose `capsule_format` they do not understand rather than guessing.
Within 1.x, new optional fields may appear; required fields and
their meanings do not change.
