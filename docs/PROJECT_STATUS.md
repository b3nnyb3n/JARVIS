# JARVIS project status

Updated **15 December 2026**. This page separates the Windows application, the daily Android integration candidate and the standalone NPU qualification harness.

## What is already established

| Workstream | Established result | Limit of that result |
| --- | --- | --- |
| Windows daily application | The selected local baseline is 0.42.68-r2. Recorded Windows walkthroughs cover ordinary conversation, saved results, contextual follow-up, cancellation, reopen, file-search reuse, registered Windows reports and selected spoken replies. | This repository contains selected modules, not the complete local installation or its private operational evidence. |
| Android baseline | The established tablet application baseline is 0.47.0. Its legacy profile and outstanding delivery state are preserved. | Baseline installation does not establish that the later daily integration candidate is installed. |
| Android daily integration | Focused offline checks cover isolated profiles, scoped bootstrap, group history, exact-turn projection, receipt recovery, unsent drafts, ordinary-message construction and separate enrollment/renewal. | Fixture completions and JVM checks do not establish a genuine model reply on the tablet. |
| NPU build007 | One bounded normal-path pilot produced a CPU reference and two NPU results using one retained NPU generation. Windows verified automatic readback; Architecture accepted and closed the milestone. | This separate harness does not establish everyday Android conversation, general LLM offload or production NPU integration. |

The Windows [conversation](../local-tools/candidates/intelligence-v0.42.68-r2/jarvis/conversation.py), [working-set](../local-tools/candidates/intelligence-v0.42.68-r2/jarvis/conversation_working_set.py), [saved-results](../local-tools/candidates/intelligence-v0.42.68-r2/jarvis/saved_results.py) and [Windows tool registry](../local-tools/candidates/intelligence-v0.42.68-r2/jarvis/windows_tool_registry.py) modules illustrate parts of the desktop work.

## Android daily integration

The daily client uses an isolated profile. Its vault, pending-command journal and callbacks are bound to the selected endpoint, authority, principal, device, project and conversation group. The legacy profile is retained separately.

The Windows host listens during an explicitly bounded connection window. Android initiates HTTPS and receives the foreground response on that outbound connection. A second tablet listener or utility is not required for this request/response flow. A background-delivery or notification capability would solve a different problem and needs its own design.

### Connect through reopen

| Stage | Android responsibility | Windows responsibility and observable result |
| --- | --- | --- |
| Provision | Review the eight nonsecret owner-supplied fields. Keep the one-use invitation in process memory. Persist a separate attempt marker before submission. | An approved setup window supplies the nominated profile and invitation. A successful response identifies the exact nominated enrollment. |
| Connect / reconnect | Renew through `POST /v1/session`; verify `authority_id`, principal, device, project, exact group and model route. | Return `shared_conversation` and advertised reads. A generic snapshot is not the daily bootstrap. |
| Reopen group | Read `conversation.page` for the authenticated group. Reject wrong scope and stale callbacks. | Project the retained turns for that exact group. The history read creates no model execution. |
| Review and send | Use the advertised, pinned `public-qwen4` route. Preview, stage and prepare the exact reviewed message; ordinary messages have no task or note requirement. | The daily Store, dispatcher and provider route remain Windows-owned. Preparation is visible for PC review; it does not itself grant model execution. |
| Inspect delivery | After a lost prepare response, issue a fresh `outcome` read targeting the original prepare ID. Only a matching terminal receipt may settle its journal entry. | Return the original command's durable outcome. A missing, denied, mismatched or unresolved lookup leaves the pending state intact. |
| Show model reply | Separately issue a fresh `conversation.turn` read targeting that same original prepare ID. | Return the linked preparation, canonical model request and exact answer in the bound conversation. |
| Follow up | Build the next preview from the authoritative group page and the latest completed exchange in that group. Retain an unsent draft across reconnect without sending it. | Retain the first exchange in the input prepared for dispatch. Reopen both ordered requests and answers through the same desktop conversation mapping. |

The exact-turn envelope uses `jarvis.mobile-command/2`, operation `conversation.turn`, `expected_revision: null` and arguments `{conversation_id, command_id}`. The outer ID/project identify the fresh read. Its `result.data` contains:

`command_id, conversation_id, command_state, preparation_id, request_id, model, model_state, text, answer`.

Advertised-read detection and scope validation are required; absence of support does not justify substituting a different conversation or clearing the journal.

### What the offline work demonstrated

The recovery fixture durably accepted one synthetic prepare before dropping its response. Android retained the original pending identity. Reconnect reopened the bound group without inventing an answer. Wrong or unresolved receipts did not clear the journal; the matching outcome did. A separate exact-turn read later displayed the canonical synthetic completion, and reopening returned the same answer.

The later composer check exercised two messages through the production action builder and disposable Windows peer. The follow-up included the first completed exchange. Both answers reopened in order; no live model or task was used. Five negative controls accompanied the focused passing test.

The enrollment check exercised one fictional pair and a separately scoped renewal, with an attempt marker surviving reconstruction and legacy sentinels unchanged. Its Gradle/JUnit test passed. A post-test report wrapper then failed on a wrong evidence path; the report was recovered from preserved outputs without rerunning the test. This distinction is retained in the project record.

The new [run-013 source subset](../local-tools/candidates/android-daily-run013-reference/) contains four helpers extracted from the qualified patch chain. It does not include the full UI/native-client wiring. Two files match the qualified bytes directly; two differ only by documented CRLF-to-LF normalization.

### Remaining joint finish

| Next step | Owner | Observable finish |
| --- | --- | --- |
| Current gateway compatibility | Windows implementation owner with Android integration | The detached daily client and current Windows owner agree on enrollment, session binding, group, route, command outcome and exact reply projection. |
| Candidate and release review | Android implementation; independent Architecture review; Windows release coordination | One identified candidate and its dependencies are reviewed together, with signing and installation handled through the existing release process. |
| Physical connect and first reply | Android and Windows, under the separately authorized walkthrough | The tablet sends a public message and displays a genuine eligible PC-model reply in the nominated group. |
| Contextual follow-up | Android composer and Windows provider/history owners | A second question demonstrably uses the first exchange; Windows records exactly the intended dispatches. |
| Reopen on both devices | Android history reader and Windows desktop owner | Both exact ordered exchanges reopen in the same conversation on tablet and PC, without duplicate execution. |

The historical lost foreground response remains unexplained. The status-display defect and the synthetic loss fixture do not establish its cause. No pooling change is inferred from those observations.

## NPU milestone and roadmap

Read the [build007 report](npu/BUILD007.md) for the implementation, automatic readback, measurements and bounded acceptance. The consumed pilot does not authorize another run or a production mount.

| Later capability | Dependency before delivery |
| --- | --- |
| Routine tablet-side acceleration | A useful workload, compatible model/runtime, explicit task ownership, cancellation and uncertain-completion handling, longer reliability evidence and integration review. |
| Voice input and spoken replies on Android | Daily conversation identity and lifecycle continuity, microphone/audio UX and permissions, and physical checks. |
| Camera, screen sharing and visual work | Explicit capture scope, Android lifecycle/permission handling, model suitability and result provenance. |
| Notifications and background delivery | A separately designed background delivery contract, reconnect behavior, permission UX and duplicate protection. |
| Calling and phone form factors | Platform-specific permissions, controls and device qualification beyond the tablet's current scope. |

## Publication provenance

The status above reuses the existing Windows checkpoint and Android engineering returns. The new public files are source selections and rewritten summaries; private operational records, identities and raw receipts are not copied into the repository. Public source manifests verify exported bytes, not the private physical experiment.

This update includes no build, device action, enrollment, listener activation or model invocation.
