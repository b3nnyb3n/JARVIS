# JARVIS: Windows Heart rebuild — 25 December 2026

This checkpoint supersedes the 15 December project overview for the new Windows development direction, not for historical releases. JARVIS is moving from accumulated assistant prototypes toward a smaller, coherent software foundation with broader capabilities. The new implementation is C#/.NET, separate from the earlier Python core and spine. Development is ongoing; this document is not a release or a claim that all capabilities are implemented.

## Architecture

The locked 24 December software design divides the system into a persistent Windows core, a separate WebView2 screen, and add-ons started as needed. The core owns the job loop, numbered control index, permission gate, records, schedules, stop mechanism, heartbeat and self-test. Closing the screen is not intended to stop jobs. Direct numbered commands need no model inference; natural language can be resolved into numbered actions. The design aims to make capabilities reusable without duplicating orchestration or permission logic.

The master-loop design receives a request with caller identity, resolves numbered actions, checks permissions and limits, queues work, starts the responsible add-on, records intent for changing actions, executes, confirms independently where possible, records the result and replies. Stop bypasses ordinary queueing. Read-only work and authorised streaming have separate handling. Unknown outcomes must not be automatically retried. This describes the design; full end-to-end implementation coverage has not been established.

## Source structure observed locally

| Project | Responsibility indicated by source layout |
| --- | --- |
| Jarvis.Contracts | Action, device, screen and worker contracts |
| Jarvis.Core | Gate, index, jobs, permissions, ledger, stop, devices, backups and screen coordination |
| Jarvis.Records | SQLite records, action log, schema, recovery, replay and backup files |
| Jarvis.Host | Host entry point |
| Jarvis.Screen | Separate interface and pages |
| Jarvis.Starter | Startup entry point |
| Jarvis.FakeWorker | Synthetic worker |
| Jarvis.Tests | Core, screen, tray and Stage 3 test harnesses |

## Recorded engineering progress

Stage 2 is reported complete and rechecked. Stage 3 is reported built on 25 December with synthetic jobs, money and test items. The last full test command reportedly returned **60 PASS, 0 FAIL in 35 seconds including build**. This is an attributed local engineering result, not an independent rerun.

Reported Stage 3 coverage includes tray-launched screen, jobs surviving screen closure, screen authentication and replay rejection, approval and unknown-outcome handling, encrypted backups, corrupted backup rejection, restore preserving withdrawals, stop state, used approvals and deletion, and reporting unavailable backup destinations. A forced Resume/Stop race was exercised 300 times. The normal interactive desktop walkthrough, real secondary drive, actual second PC, power loss, full disk and sign-out remain unverified. A test accidentally targeted live application records; the result documents the incident, retained pre-test backup and tested argument validation fix. No live records are included here.

Stage 4 was not started in the retrieved checkpoint. Path traversal handling is a prerequisite; account-bound permissions, worker containment timing and device request limiting are later open obligations. Windows programs already running under the same trusted user are not fully isolated by application-level checks.

## Capability direction

The wider design includes modular AI workers, local and optional cloud model routing, voice and typed input, device links, controlled terminal execution, recovery, scheduling, search and memory, and numbered controls. Earlier research inventories include 93 capability entries and a separate historical prototype register of 202 items; neither count represents implemented or accepted Heart features. Android and older prototypes must be distinguished from the new Windows build.

## Evidence and publication boundaries

Sources reviewed: Heart PROGRESS.md and RESULT.md (25 December); Heart DESIGN.md (locked design revision 2, opening sections); Study-Run DESIGN-LOCK-001.md and MASTER-LOOP-DRAFT-001.md (24 December); development handover 002 (23 December); Heart source directory listing. Source code contents and raw test logs have not yet been independently audited for publication. This checkpoint contains no private records, credentials, live databases, device bindings or raw operational logs. The public repository remains a selected source archive until a reviewed source release is prepared. Open-source licensing terms should be confirmed separately; public visibility alone does not grant a reuse licence.
