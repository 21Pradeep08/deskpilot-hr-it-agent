# DeskPilot engineering review

**Verdict** — Suitable for a supervised, single-user assessment demo. Container startup passed on a [clean Ubuntu runner](https://github.com/21Pradeep08/deskpilot-hr-it-agent/actions/runs/50818406785). Keep this instance private and use fictional data.

## Changes and evidence

| Priority | Finding | Resolution and verification |
|---|---|---|
| High | The client was trusted by network location alone. | Require a bearer token for every MCP request. A direct unauthenticated check returned 401. The authenticated combined workflow succeeded. |
| High | Shared SQL passwords and unrestricted service rows could expose other employees. | Generate random credentials. The desk role sees only E102 and ticket writes require that same identity. A live role check returned one row from 20. The reader has no employee SELECT grant. |
| High | The portable Windows database accepted local logins without a password. | Initialize using SCRAM and migrate the prior project-local configuration. Verified passwordless login rejection on both fresh and upgraded databases. Keep .local private, including admin.key. |
| Medium | A delayed ticket failure could restore an invalidated confirmation. | Check the request revision before restoring a retry. Require a JSON boolean and suppress negated creation requests. The database retains UUID deduplication. |
| Medium | Upload parsing preceded the byte limit. | Bound incoming POST bodies before parsing, reject foreign origins and untrusted hosts, and restrict media demuxing. Malformed and oversized inputs have regression coverage. |
| Medium | Output checks were vulnerable to unsupported approval language. | Reject common false approval statements and extend secret redaction. Rule checks remain incomplete. |
| Medium | Build context could copy unrelated local files into the image. | Use explicit application directories, ignore environment files and run without capabilities as a non-root user. |

## Reproduction

The official standalone Compose CLI v2.39.4 validated the generated configuration for db, seed, tools and web. The isolated up command stopped while checking the pgvector image because the Windows Docker named pipe did not exist. No image build or container execution was verified. WSL was absent and the CPU status reported firmware virtualization disabled.

The [manual CI workflow](../.github/workflows/compose.yml) uses a separate Linux runner, no API key, a clean build, a new database volume, health checks, pytest, the 40-case evaluation and a role/MCP smoke check. The first run detected a startup race when the port opened before FastAPI was ready. The web service now has a health check and Compose waits for readiness. The next run passed 38 tests, 40 scenarios, 20 retrieval checks, the isolation smoke test and cleanup. CI uses local policy answers and does not test live Gemini or physical voice playback. The Windows tests exercise the application independently of Docker.

## Remaining client risks

1. This demo has no end-user login. Every browser represents E102. A production deployment needs identity-derived database policies, explicit tool grants and audit trails. A shared service token alone cannot identify a person.
2. The demo sends redacted questions and fictional policy excerpts to Gemini when enabled. Pattern matching can miss sensitive information. Keep actual employee data out. Disable remote generation for offline review.
3. A cache hit never replaces a balance lookup. Provider outages still affect latency. Add shared request budgets, concurrency limits and provider monitoring before public exposure.
4. The benchmark uses known synthetic prompts. Evaluate unseen multi-turn requests, real device speech and ambiguous requests before making reliability claims. Quote matching and embedding similarity cannot guarantee entailment.
5. Dependency versions are pinned at the direct level. Add a transitive lockfile and automated dependency/image scanning to release CI before deployment.
