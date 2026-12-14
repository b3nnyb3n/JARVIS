# Android NPU qualification — build007

**Milestone:** one bounded physical normal-path pilot, accepted and closed by the Windows implementation owner and independent Architecture review.

**Harness:** `0.2.3-harness / build007`, Android package `local.jarvis.npuharness`, version code 4, with Windows receiver006.

**Publication date:** 15 December 2026.

This work established that a fixed Android workload could produce a CPU reference and two successful NPU outputs through one retained NPU instance, while preserving command admission, output checks and an automatically collected evidence chain. It was performed in a standalone qualification harness. The daily JARVIS tablet client remains a separate integration workstream.

[Published source](../../local-tools/candidates/android-npu-harness-build007/) · [Aggregate measurements](build007-measurements.json) · [Wider project status](../PROJECT_STATUS.md)

## Why this work exists

JARVIS is being developed across a Windows host and an Android tablet. Tablet-side acceleration could eventually move suitable work closer to the device, but a useful integration needs more than an inference call that returns quickly.

The engineering questions were concrete:

- Can the chosen runtime establish the intended accelerator path and reject an unproven or partial path?
- Can a compiled instance and its buffers be retained for a second serial job?
- Can the result be read, checked against a CPU reference and attributed to the exact admitted job?
- Can Windows receive the evidence automatically without asking the operator to copy identifiers or repeatedly export files?
- Can missing, conflicting or uncertain observations remain explicit instead of being promoted to success?

Build007 answered those questions for the recorded normal path. It did not qualify arbitrary models, continuous use, a general task scheduler or production Android NPU integration.

## Fixed workload and native boundary

The harness used the fixed `selfie_multiclass.tflite` workload with a synthetic input tensor. The native bridge requires one model signature, one float32 input of shape **1 × 256 × 256 × 3**, and one float32 output of shape **1 × 256 × 256 × 6**. The model, fixture and native libraries were bound by hashes in local generated configuration before execution.

The native implementation uses LiteRT 2.4.1 through JNI. Its selected NPU route uses the MediaTek dispatch library and the platform firmware adapter. The firmware adapter is not redistributed in this source snapshot.

The [native bridge](../../local-tools/candidates/android-npu-harness-build007/project/probe.cpp) checks requested and effective accelerator flags, tensor shapes, output layout, packed buffer sizes, delegation metrics, dispatch identity and loaded adapter path. It requires the reported NPU delegation to cover the reported runtime graph with no reported other-accelerator nodes.

In the accepted run, the runtime reported **one graph node, one NPU node, zero other nodes and one partition**. This describes the runtime's compiled graph. It does not establish the number of original model operators, hardware-counter activity or independent physical-silicon attestation.

## Retained generation and evidence ownership

All native calls belong to one worker. A generation number, thread ownership and job sequence prevent a stale caller from using another instance.

| Generation | Backend | Jobs | Lifetime |
| --- | --- | --- | --- |
| g1 | CPU | One reference job | Initialize, invoke, read, record and release. |
| g2 | NPU | First job, then retained job | Initialize once; reuse the same compiled model and buffers for the second serial job; release after both. |

The second NPU result is therefore a retained-instance observation. It is not a second independent cold initialization.

The [Pilot state machine](../../local-tools/candidates/android-npu-harness-build007/project/Pilot.java) and [sample scope](../../local-tools/candidates/android-npu-harness-build007/project/SampleScope.java) keep admission, lifecycle, timing and generation checks explicit. The native observation structure records whether an invocation was called, whether it returned, the returned status, output-read completion, lock/unlock results and quarantine state.

If synchronous completion or resource ownership becomes uncertain, the bridge can quarantine the instance rather than treating it as reusable. The successful physical pilot did not exercise that uncertain-completion branch.

Both native release calls returned in the accepted run. That is an observed API boundary. Physical memory deallocation and process exit remained unknown.

## From manual handling to automatic readback

Earlier operator interaction required too much manual handling of identifiers and evidence. The later harness presents a small foreground flow: prepare and export preflight, wait for PC approval, accept one explicit Start, then publish evidence automatically.

Build006 stopped before admission because the private challenge path was classified as an indirect input. That failure did not run the model. Build007 corrected the treatment of the Android-supplied private root without relaxing checks on its children.

[PrivateChallenge.java](../../local-tools/candidates/android-npu-harness-build007/project/PrivateChallenge.java) resolves the trusted platform root, then requires the existing `operator-v3` child and challenge file to be direct, non-redirected entries. The challenge must already exist, be a regular file and contain exactly one canonical version-4 UUID. Missing, redirected or malformed state is held; it is not silently recreated. The existing installation evidence key is also reused.

This preflight correction is separate from the unresolved foreground-response loss in daily Android conversation. The NPU result supplies no diagnosis for that earlier transport event.

### The normal-path sequence

| Boundary | Implementation behavior | Evidence meaning |
| --- | --- | --- |
| Preflight | Check package, selected profile, private challenge and unused ledger; export a signed snapshot. | No model invocation is admitted by preflight. |
| PC approval | Bind the grant to the exact candidate, scope, preflight, installation evidence key and reviewed authority. | A narrowly scoped, time-bounded authorization exists for one pilot. |
| Grant transfer | Windows copies the grant, reads it back and supplies a signed readback witness. | Android can verify that the PC confirmed the transferred grant bytes. |
| Start | The foreground app checks the grant again and commits a one-use session admission before loading the model. | A lost response or partial record does not create permission to repeat. |
| CPU and NPU jobs | Commit each job identity and pre-effect marker; observe synchronous return and output; seal accepted results. | Each output is attributable to its admitted generation and job. |
| Automatic export | Preserve partial snapshots and publish a final signed snapshot. | Intermediate progress is distinguishable from a completed terminal result. |
| Windows reconciliation | Verify frame bounds, signatures, digests, bindings, record links and normal-path semantics. | Only the complete matching terminal can produce the verified normal-pilot classification. |

The Android manifest requests no permissions and declares no service, receiver or provider. The harness uses app-owned publication and the Windows USB/MTP receiver; it does not add a network listener to the tablet.

The source references local authorization and binding components that are omitted from this public selection. Publication is not a runnable approval or deployment package.

## Durable observations and partial results

The [journal](../../local-tools/candidates/android-npu-harness-build007/project/Journal.java) writes a unique data record and its commit record, reads the bytes back and syncs the directory. A partially created record consumes its identity.

The evidence vocabulary deliberately separates records confirmed by the active writer from recovered matching bytes whose original live publication cannot be established. Recovered bytes are preserved without silently upgrading their status.

[EvidencePack.java](../../local-tools/candidates/android-npu-harness-build007/project/EvidencePack.java) signs a bounded index of record identities, publication states, lengths and hashes. [Exchange.java](../../local-tools/candidates/android-npu-harness-build007/project/Exchange.java) handles private snapshots and app-owned publication.

On Windows, [collect.cjs](../../local-tools/candidates/android-npu-harness-build007/receiver-006/pc/collect.cjs) distinguishes bound preflight, historical pre-admission failure, partial evidence, recovered/unconfirmed state, admitted failure, conflict and verified terminal output. [normal-evidence.cjs](../../local-tools/candidates/android-npu-harness-build007/receiver-006/pc/normal-evidence.cjs) checks the normal-path record semantics and resource observations.

The accepted collection contained **seven snapshots**: a preserved historical pre-admission failure, the bound preflight, four intermediate partial stages and one verified terminal. The four partial stages were progress snapshots, not four failed inference attempts.

All **26 required ledger records** were confirmed in the live writer. The receiver verified automatic readback and the signed terminal for one session. The terminal reported three committed jobs and no automatic retry.

### USB size handling

Some MTP entries can report a zero or unavailable size. The [readback helper](../../local-tools/candidates/android-npu-harness-build007/receiver-006/pc/mtp-read.ps1) treats that as an unknown hint. It still bounds the copied bytes, waits for a stable local copy and verifies the applicable frame or exact original hash.

Contradictory positive size hints, oversize data, changed bytes, incomplete copies and expired windows remain unconfirmed. Reading or classifying a partial snapshot does not repeat the inference.

## Measurements

These are the recorded observations from **one fixed-input pilot**, not averages over independent trials. The data are also available in [build007-measurements.json](build007-measurements.json).

| Phase | CPU reference, g1 | NPU first job, g2 | NPU retained job, same g2 |
| --- | ---: | ---: | ---: |
| Backend initialization | 36.449000 ms | 1620.068692 ms | No second initialization |
| Synchronous invocation | 119.783077 ms | 11.081231 ms | 8.511077 ms |
| Output read | 0.393923 ms | 8.201154 ms | 11.329615 ms |

Initialization is separate from invocation. The retained NPU job reuses the first NPU initialization. Transfer, publication and the complete user interaction are not represented by the invocation column.

As a simple arithmetic comparison, invocation plus output read was **120.177000 ms** for CPU, **19.282385 ms** for the first NPU job and **19.840692 ms** for retained NPU use. These sums exclude initialization and the rest of the pipeline. In this one observation, the retained invocation was shorter but its output read was longer. The measurements do not establish an end-to-end speedup or sustained throughput.

### Numerical comparison

| Check | Both NPU outputs compared with CPU | Recorded criterion |
| --- | ---: | --- |
| CPU output RMS | 1.5305065155555373 | Selects the ordinary relative-error comparison. |
| Relative L2 difference | 0.0041058987305061 | At most 0.01. |
| Maximum absolute difference | 0.13132327795028687 | Reported diagnostic; the near-zero-reference rule was not applicable. |
| Per-position argmax agreement | 1.0 | At least 0.99. |
| Overall comparison | Pass for both NPU jobs | Required comparison conditions met. |

Both NPU output byte digests matched each other. Their values were sufficiently close to the CPU output under the recorded criteria; the CPU and NPU outputs were not byte-identical.

Argmax agreement compares the selected output channel at each position. It is not a claim of 100% segmentation accuracy against labelled real-world images. No such accuracy study was performed here.

### Resource observations

There were **27 valid samples out of 27 recorded attempts**. Peak sampled process PSS was **225,282 KiB** (approximately **220.002 MiB**). The maximum reported Android thermal status was **0**.

These are sampled observations. Gaps between samples remain unobserved; the result does not establish continuous thermal, memory or foreground-state coverage. Power and energy were not measured.

## Acceptance, provenance and limits

Windows classified the result as **VERIFIED_APP_REPORTED_NORMAL_PILOT**. Independent Architecture review accepted and closed the bounded physical normal path, including retained g2 behavior and automatic readback. The one-use grant is permanently consumed.

The documented continuation of the existing pilot carries an attribution limitation: its wording was not independently authenticated as a fresh renewal. Acceptance closes this already completed pilot only. It creates no precedent for automatic renewal, another grant, another Start or production integration.

The public repository contains a rewritten summary and aggregate measurements. Raw signed frames, authority records, installation bindings, identities and private review records remain local. Consequently, this public subset lets a reader inspect the selected implementation and reported aggregate findings, but it is not a self-contained independent revalidation package for the original signatures.

### Evidence stops here

- One fixed model/input pair and one CPU1/NPU2 normal-path sequence.
- Strict accelerator coverage as reported by the selected runtime, without independent silicon attestation.
- Successful synchronous returns and completed output reads for the observed jobs.
- Retained NPU generation and buffers for the second serial job.
- Returned native release calls, with physical deallocation and process exit unknown.
- Sampled resource and lifecycle observations, with no power measurement.
- Cache state unobserved; no cache-cold benchmark claim.
- No physical qualification of deliberate Stop, interruption, crash durability, uncertain completion or the event-clear failure branch.
- No sustained reliability, general model compatibility, LLM offload, scheduler integration or daily Android conversation claim.

## What the repository now contains

The [source selection](../../local-tools/candidates/android-npu-harness-build007/) has **18 unchanged first-party files**, with byte lengths and SHA-256 hashes in its public source manifest. It includes the native bridge, Android orchestration, journal and evidence publication, Windows collection/readback logic, and selected test source.

The operational issuer, enrollment/signing helper, device profile, deployment-bound verifier configuration, APK, generated configuration, binaries, model weights and raw evidence are absent. Several published files reference those omitted dependencies. The selection is explicitly a non-deployable reference snapshot, not a standalone build or runnable test suite.

No tests, device actions or model invocations were performed to publish this update. Existing qualification results were reused; the publication checks cover source selection, byte integrity, private-data exclusions and repository links.

## Next engineering work

The immediate Android goal remains the daily cross-device conversation: one genuine eligible PC-model reply on the tablet, a contextual follow-up and both exact exchanges reopened on PC and tablet. Windows owns the daily Store, dispatcher, provider route and release coordination; Android owns the client and its profile/lifecycle behavior.

Later NPU integration requires selecting a useful workload, qualifying its model/runtime combination, defining dispatch and cancellation ownership, extending failure and lifecycle evidence and reviewing the production integration. The accepted fixed pilot is a foundation for those decisions. It does not complete them.
