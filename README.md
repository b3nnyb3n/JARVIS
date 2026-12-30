# Axiom (JARVIS)

Axiom is a Windows assistant with an Android tablet companion in development. This repository keeps the JARVIS name and contains selected source snapshots, research and engineering reports. The latest public Heart source is [Stage 3](heart/stage-3/). The archive does not contain a complete installer.

## Windows development · 31 December 2026

The Windows page now brings together **150 commands** that can run without a language model. The wider **0.8.1** Atlas lists **258 commands** across 17 add-ons, with 143 commands linked to tests.

A follow-up review found issues in 0.8.1. Corrections and integration work are underway for **0.9.0**. Codex also delivered 17 packages with 125 commands for integration. They are excluded from the 0.8.1 totals.

[Read the Axiom engineering report](docs/rebuild/2026-12-31-AXIOM.md) for the Atlas breakdown, test results and open checks.

## Stage 6A · 25 December 2026

The Stage 6A report recorded **127 passing tests, zero failures**, with diagnostics, permission-controlled file operations, provenance-aware memory and browser workbenches. Stage 5 introduced model gateway work. See the [Stage 5 and 6A engineering report](docs/rebuild/2026-12-25-STAGE-6A.md). Independent review and physical acceptance were outstanding at that checkpoint.

## Earlier development — 25 December 2026

**JARVIS Heart: a foundational Windows rebuild.** The active C#/.NET development direction replaces accumulated prototype complexity with a persistent core, unified numbered-action job architecture, separate WebView2 interface and on-demand add-ons. Stage 3 corrective work reports 72 passing tests; Stage 4 reports 92 passing tests and zero failures. The new add-on infrastructure, Windows control and JARVIS Terminal are described in the [Stage 4 engineering checkpoint](docs/rebuild/2026-12-25-STAGE-4.md). Independent review and physical acceptance remain pending; Windows control and Terminal are disabled pending validation. Full implementation and acceptance remain ongoing.

Read the [Windows Heart rebuild and engineering checkpoint](docs/rebuild/2026-12-25-HEART-STATUS.md) for architecture, source structure, evidence and outstanding work. The older overview below is retained as historical context; the [completed Heart Stage 3 source snapshot](heart/stage-3/) is now published, including all eight projects and build/test scripts.

## Research, capabilities and engineering design

JARVIS is also a research programme, not only a software repository. Explore the [research library](docs/research/), including the [93-entry capability master list](docs/research/59-JARVIS-Capability-Master-List.md), [integrated research programme](docs/research/02-Research-programme-005-integrated-plan.md), and the eight-facet methodology (including six detailed evidence-review subfacets). The [locked six-part software design](docs/design/SOFTWARE-DESIGN-ALL-002.md) and [master-loop draft](docs/design/MASTER-LOOP-DRAFT-001.md) explain the new architecture. Research and design documents retain their historical status; they do not establish implementation or acceptance.

## Historical position — 15 December 2026

| Area | Recorded position | Where to start |
| --- | --- | --- |
| Windows | Selected local application baseline **0.42.68-r2**. Conversation, saved results, contextual reuse, Windows commands and spoken replies have recorded local walkthroughs. | [Windows modules](local-tools/candidates/intelligence-v0.42.68-r2/jarvis/) |
| Android tablet | Application baseline **0.47.0**. Later daily-profile, enrollment, composer and recovery work has focused offline qualification. The combined physical daily conversation finish remains open. | [Baseline Android sources](local-tools/candidates/intelligence-v0.47.0/android/app/src/main/java/local/jarvis/nativeapp/) · [Android status and flow](docs/PROJECT_STATUS.md#android-daily-integration) |
| Android NPU | Separate **0.2.3-harness / build007** completed one bounded CPU-reference / retained-NPU pilot. Windows verified its signed app-reported result; Architecture independently accepted and closed that normal-path milestone. | [Detailed NPU report](docs/npu/BUILD007.md) · [NPU reference source](local-tools/candidates/android-npu-harness-build007/) |

## Historical Android and NPU additions

- **18 NPU source files:** Android lifecycle and journal logic, the native LiteRT bridge, signed evidence packaging, Windows collection and verification, and selected synthetic test sources.
- **Four missing Android daily-integration helpers:** exact-turn reads and profile binding, ordinary-message construction, enrollment protocol and Android setup storage/controller. These are published separately as [run-013 reference fragments](local-tools/candidates/android-daily-run013-reference/).
- [Machine-readable NPU measurements](docs/npu/build007-measurements.json), with initialization, invocation and output-read timings kept separate.
- [Project status and remaining integration work](docs/PROJECT_STATUS.md), distinguishing installed baselines, offline results and physical acceptance.

The existing [integration-003 directory](local-tools/candidates/intelligence-android-integration-003/android/) and the later run-013 qualification are different snapshots. Neither that directory nor the new four-file reference subset represents the entire later Android candidate.

## NPU result at a glance

One fixed synthetic input was run once on CPU and twice on the same compiled NPU instance and buffers.

| Observation | CPU reference | NPU first use | NPU retained use |
| --- | ---: | ---: | ---: |
| Synchronous invocation | 119.783077 ms | 11.081231 ms | 8.511077 ms |
| Output read | 0.393923 ms | 8.201154 ms | 11.329615 ms |

NPU initialization was **1620.068692 ms**. Both NPU outputs matched each other and passed the recorded CPU comparison limits. These are observations from one pilot, not a sustained benchmark or an end-to-end acceleration claim. The [full report](docs/npu/BUILD007.md#measurements) explains the evidence and limitations.

## Repository boundaries

Running or rebuilding the complete applications requires additional modules, dependencies and local configuration. The NPU selection is a non-deployable reference snapshot: installation bindings, grant issuance, generated configuration, native binaries, model assets and some dependencies are intentionally absent.

Signing material, credentials, live databases, private evidence, device bindings and chat history remain local. This publication changes source visibility and documentation; it does not install an app, enable a listener, issue a grant or activate a model.

Source manifests identify the bytes actually published. Raw physical evidence remains privately retained, so the public measurements are an attributed summary rather than a self-contained reproduction of the signed pilot.

Repository licensing is unchanged by this update. External runtimes, SDKs and models are not included in the new source selections.
