# Facet 6 (later stage; context only)

> LATER STAGE. Guides design/blueprint/acceptance AFTER the research is compiled. Never a research answer.



---

## SOURCE FILE: JARVIS_Facet_6_System_Architecture_and_Engineering_Design_E6R2.md



# JARVIS · Facet 6 — System Architecture and Engineering Design

**Edition 6 · research revision 2**  |  16 December 2026  |  Development documentation

Based on D054 · `JARVIS_Facet_6_System_Architecture_and_Engineering_Design.md`. Section anchors retain the Edition 6 references F06-001–F06-034. Original line citations refer to the archived source. Existing decisions and operational holds, including 27B, remain in force.

**Planning guidance** · Revises the first working edition. Evidence of a decision, a delivered effect and authority to release remain distinct.

The original conversation owns its saved result reference. The editor owns the unsent draft. The current viewer’s permission determines what can be displayed. Keep these decisions independent so that a late answer cannot replace an edit, move to the visible tab or expose material after access changes.

**How to use this paper.** Take the first unresolved decision in the current authorised job. Use the two-file quotation to compare alternatives when it helps. It carries no priority over an actual selected outcome. Reuse existing evidence at its recorded version. Continue unrelated work through a local gap. The receiving lead resolves ordinary technical questions and reports the integrated result.

The original continuation decisions retain their F identifiers even where the numbers appear out of order. The 500 P references index focused planning judgements. The A references index the 300 separately authored entries in Facets 6–8. The source editions remain available for comparison. A revised instruction keeps its original entry number. No count represents software tests.

[Read Facet 6](#facet-6) · [Identity and authority](#authority) · [Find an outcome](#subjects) · [Design reconciliation](#design-reconciliation) · [Scope and handovers](#boundaries) · [Quality review](#planning-quality-review) · [Sources](#source-record)



## Facet 6



### System Architecture and Engineering Design

**Decision sought.** Choose the simplest arrangement that can complete the agreed job, preserve useful work during failure and recover without repeating an uncertain effect. Test the boundaries of that arrangement before extending it to the rest of JARVIS.

**Input** — A 5F decision brief, exact research revision and permitted evidence, owner outcome, known constraints, operating conditions and any unresolved findings.
**Output** — A reconciled account of the system responsibilities, alternatives, information flow, resource limits, failure behaviour and evidence needed to support each design choice.



### 6.1 Decide what can be used from research

For each 5F claim, identify the use, release, platform, workload and audience to which it applies. Match the original question and decisive observation. Check dissent, failure history, access limits, any correction and the strongest reason it might fail to transfer. Record receipt and the later design decision separately.

| Position at intake | Design treatment | Reason to return |
|---|---|---|
| Supported for this decision | Adopt within scope or document a better alternative. Keep the research reference and the condition that would reverse the choice. | A different platform, workload, version or effect changes the evidence needed. |
| Supported for part of the job | Specify the supported portion and make the other conditions visible at the boundary. | The design would require a broader claim than the evidence permits. |
| Incomplete or conflicting | Keep alternatives open. Progress independent work. Name the one observation that could settle the dispute. | Use 5E to trace the earliest defect. Use 5F for a missing or obsolete transfer. |
| Superseded, held or excluded | Retain the reason and replacement link. Keep it out of present commitments. | A specific later decision or verified replacement changes eligibility. |

**G19 applies to a disputed dependency.** If an existing technical claim would change the design, identify its controlling record, scope, release, amendment and relevant observation. Escalate a material conflict in precedence to Architecture. Use review sheet 13 row 24, D013 Open gaps row 20 and RG19 to locate it. An installed package or an earlier accepted part does not establish a joined system. Follow G20 and G26 only when the selected operation needs Atlas or catalogue evidence. A catalogue entry alone cannot establish authority, readiness or delivery.

Use settled owner choices within their actual scope. D049 Q75–Q80 identify historical topics. Their absence is no reason to postpone a comparison. Worksheet 27 supplies the following provisional planning defaults. Q81–Q98 are handled on the same principle in Facet 3. Keep D013 Owner choices Q01–Q26 distinct. Ask only about an actual trade-off still reserved to the owner after the technical facts are established.

| D049 topic | Reversible working basis | Reason to revisit |
|---|---|---|
| Q75 | Use the two-file result as a reversible planning example. Check the missing behaviour before commissioning a build. | A different chosen first outcome takes precedence. No standing choice is inferred. |
| Q76 | Preserve permitted local history, composing, help and deterministic local operations during an outage. | Decide only if an offline guarantee requires extra data retention, hardware or exposure. |
| Q77 | Use public or abstract descriptions to compare outside methods. Keep private content local. | A new recipient or disclosure outside scope needs a real decision. |
| Q78 | Protect typing, Stop, selection and access to existing work. Queue competing optional work before degrading them. | A sustained trade-off between two high-priority jobs can require an owner preference. |
| Q79 | Protect confirmed work and preserve the current draft where permitted. Keep unsaved state visible. Make no numerical loss promise. | An acceptable unsaved interval needs a decision only if competing options impose materially different loss or cost. |
| Q80 | Reject routes that fail a mandatory outcome. Prefer less owner effort, lower exposure, faster useful completion and lower continuing burden. | Ask only if a real trade-off changes cost, fidelity, exposure or recoverability. |



### 6.2 Establish the minimum useful session · F06-001

**One design decision across thirteen linked foundations.** Resolve the four rows together against one job. This is a proposed resolution of the sequencing problem. The rows describe responsibilities and the points at which an answer must be reconsidered. They require no new service, universal task record or additional standing approval.

| Decide together | What to settle for the two-file example | When the answer changes |
|---|---|---|
| F1.A · F1.B — authority and identity | Identify the originating conversation, intended draft revision and permitted stored selection. Keep an absent project or task absent. | A profile switch changes visibility. Recheck access before disclosure and retain the original destination. |
| F2.A · F2.B — evidence of outcome | Count the pin, insertion and separate attribution. The saved comparison alone cannot establish the draft. | If the pin committed, recover that reference. Resolve only the missing draft effect. |
| F3.A · F3.B — continuity and recovery | Keep typing and saved work available while a reply is pending or a provider is missing. | If the editor changed, keep the newer text and offer insertion at the cursor. Never replay a send. |
| F4.A · F4.B — readiness and exchange | Match input order, query mode, file version, occurrence and effect across supported controls. | If help and a direct action disagree, repair the mapping. Explain an unavailable action without starting an adapter. |

The foundation set comprises I08, I10 and I11 for identity and authority, I02, I12 and I14 for work and evidence, I09, I13 and I16 for continuity and recovery, and I01, I15, I04 and I06 for readiness and exchange. Each answer can use a working implementation. Settle incompatible assumptions together. Start unrelated work without waiting for the whole dependency graph.

The person can start without a project where permitted, return to the right conversation, inspect an eligible saved result, type the next message, discover a function and its current limits, stop pending work and leave safely. When access to primary state is doubtful, protect it and explain recovery. Never replace it with a convincing empty history.

| Candidate arrangement | Where it could win | What would defeat it |
|---|---|---|
| Direct handling in an individual screen | A local, reversible view change with no shared effect or enduring meaning. | Another view must duplicate permission, recovery or result ownership. A delayed reply could attach to the wrong tab. |
| One shared description and execution contract with replaceable adapters | Equivalent jobs arrive through several controls. The contract preserves intent, authority, destination and evidence while adapters vary. | It forces ordinary drafting through an unnecessary subsystem, hides important tool-specific controls or creates a common failure that strands unrelated work. |
| A separately hosted capability | Demonstrable isolation, incompatible runtimes, privilege separation or measured contention justifies independent operation. | Installation, discovery, start-up, version negotiation, recovery or maintenance cost outweighs the benefit. |

**Choose the smallest stable responsibility.** Keep a local gesture with its screen. For an enduring result keep the existing writer when it already preserves identity, permission and recovery. Record its contract once. Share a resolver when two callers would otherwise disagree. Separate a service only for a demonstrated isolation, runtime or resource need. Both clients should resolve the same authoritative result. Neither the earlier extension proposal nor permission to rebuild fixes the physical architecture. K01 preserves the evidence for working behaviour while allowing the smallest justified alternative.

Remove a proposed dependency on paper. Without a model, a saved comparison remains readable and the next question stays editable. Without one adapter, explain only the affected functions. Without the tablet, eligible PC work continues. Without an indexed command line, an ordinary conversation can still reach its supported results. Without trusted identity or a required receipt, the system must withhold the corresponding private output or completion claim.



### 6.3 Decide ownership and movement of information · F06-002

**Who can write what?** Record the origin once on admission. A reply attaches to that original turn even after navigation. A pin references a permitted result revision. An insertion is a distinct, single edit addressed to the selected draft and its expected revision. If the editor advanced, preserve the newer text and offer insertion without stealing focus. Sending is an independent effect. A lack of project or task is valid for a conversation. The project and task pair is required for a task edit.

On a profile change retain the origin, check current access and withhold any restricted text in browsing, help, previews, search snippets and draft renderings. A newer viewer may be unable to see a valid result. Never use the foreground conversation as a fallback destination. If origin cannot be established, keep the result out of display until reconciled.

| Logical responsibility | Owns | Boundary to verify before design approval |
|---|---|---|
| User interaction and accessibility | Local draft, active selection, caret, focus, presentation and explicit submit | A reply may update the addressed conversation without editing an unsent message. No forced task form for an ordinary exchange. |
| Conversation and project history | Accepted submissions, ordered entries, committed result references and pins | The authoritative history admits a result once. A view, title or adapter cannot select a different destination. |
| Work coordination | Parent obligation, outstanding outputs, stop state, dependencies and outstanding uncertainty | Track durable commitments when needed. A normal turn and its reply can be sufficient for ordinary chat. |
| Operation description and discovery | Meaning, versions, aliases, parameters, supported entry points and reasons for unavailability | Help can explain a held action without starting it. The catalogue cannot confer access. |
| Identity and authority | Effective participant, account, audience and checks at use | Check the actual effect just before it can happen, including concurrent use of the last allowance. A result is disclosed only after a current access check. |
| Source and result evidence | Original reference, versions, locations, selected material, restrictions and corrections | Bind old results to their historical inputs. Never silently substitute a new file. Keep permitted evidence when a tool leaves service. |
| Professional tools and adapters | Tool-specific execution and the evidence it can actually return | Separate translation of inputs and outputs from authority to act. Tool completion may leave the parent incomplete. |
| Capacity, observation and recovery | Workload admission, resource ownership, last usable state and independent recovery observations | A stopped job releases only its own resources. Reopening or inspecting history cannot repeat an operation. |

The design may allocate several responsibilities to one component. It must still identify who can change the record and which failures can spread.

**Trace in both directions.** Begin with the owner’s result. Follow selection, scope resolution, authority, execution, evidence, commit, display and later retrieval. Work back from each visible claim to a specific committed record, source version and permitted operation. Find any writer without authority, outcome without proof, duplicated responsibility or component that cannot be connected to an agreed use.

> **T37 to F07-001**  ·  Chosen responsibilities. Every effect has one decision owner and a defined observation. Resolve competing writers before detailing the interface.



### 6.4 Decide how much state to retain

Protect the path to an editable draft, Stop and permitted history. Describe optional capability from dated evidence without starting it. Confirm eligibility at the point of use. Queue competing work if needed. Measure the first useful output, interruption recovery, memory pressure and repeated effort under the same workload before introducing another process or a permanent background check. For 0.42.68-r2, normal and recovery windows share earlier release and authority checks. A missing listed member is a package failure even if its feature seems optional. Consider separate verification only for a future component proved independent of code loading, access, recovery and version selection.

For a saved selection, compare a pointer to the current file, a permitted excerpt with a stable revision reference, and a full snapshot. A live pointer is cheapest but can drift. A full snapshot can support archival fidelity but increases storage, privacy and retention burden. Favour the smallest permitted excerpt and version evidence that can answer the agreed question. Use a fuller copy only where required and allowed.

If retention is prohibited, explain before pinning what can be recovered. If the underlying file changes, keep the original citation and offer a separate fresh search. On withdrawal, protect restricted text and derived views. Preserve permitted audit evidence and honour deletion policy. A loss of permission and a missing file require different explanations.



### 6.5 Set failure behaviour · F06-003

**Recover from the first unproved event.** Separate worker completion, result commitment, permitted visibility, correct content and full use. If a result committed before the view failed, reopen it by its existing identity. If selection survived but insertion is uncertain, check the intended draft revision before applying any edit. An unknown external effect remains unknown until matched to its original receipt. Do not rerun an uncertain submission or choose a substitute by timeout. Preserve local drafting and unaffected work.

| Condition | Required response | What can continue |
|---|---|---|
| Ineligible before dispatch | Record the reason and whether the request can be amended. No effect has been established as attempted. | Drafting, corrections and independent local work. |
| Slow or competing work | Distinguish waiting, running, partial results and a stop request. Keep interactive control and show any approaching limit. | Inspect earlier work, edit and decide whether to stop. |
| Dispatch or effect uncertain | Report outcome unknown immediately. Retain the original attempt, reservation, checks used and urgency. Block dependent changes. | Only authorised checks against the same identity and independent work. Escalate earlier for a deadline. |
| Conflicting returns | Keep the original evidence and the conflicting version. Withhold the disputed result from reliance. | Unaffected parts of the parent and other conversations. |
| Permission withdrawn or identity changes | Stop affected use and re-evaluate disclosure. A late record can settle an earlier event without granting new authority. | Any separately permitted work and appropriate recovery. |
| Suspected loss or incompatible state | Preserve originals, isolate the candidate and identify a compatible reader and recovery point. | Safe inspection and unrelated work within verified access. |

> **T38 to F07-002**  ·  Failure policy. The blueprint covers timeout, duplicate, change and restart. Add the missing transition before relying on the design.



### The first combined design comparison

**Codex research issue 01 · 16 December 2026.** **Reuse the existing comparison and investigate the editor handoff.** Windows records 174–176 and 183–187, as indexed in Evidence.md, support earlier selection, pin, comparison and reopening behaviour. The linked comparison needs compatible complete searches and an actual original and rerun relationship. Preserve two unrelated results as separate observations. Record 193 concerns guarded command staging. Neither a command, attached evidence nor a labelled block establishes insertion of a bare quotation.

**Design decision.** Let the saved comparison identify the exact side and source occurrence. The editor records the result of applying that selection to its intended revision. Identical wording can come from typing. A pin and text equality alone cannot establish attribution. The source-specific rule applies to the derived span while independent writing remains under editor control.

**Scoped retention decision.** First-decision.md §§3–5 identified ordinary idle-close saves and process-only project drafts. JARVIS-EX01-DRAFT-RETENTION-001 resolves the distinction. Keep independent writing under ordinary rules. The reviewed policy allows no new persistent project quotation in a plain draft. Use an authorised complete historical occurrence only if both the reference and the association to this committed, current editor change are permitted. Otherwise retain the eligible selection separately. Include inactive conversations and check access before protected labels, previews or text. No past disclosure or complete recovery is established.

Research issue 01 is a subsequent Codex return in the shared 05 Research Programme folder. The cited observations are reported evidence. They have not been independently repeated for this revision.

**Provisional choice for EX01.** Consult WS03 for continuity and WS04 for search, excerpts and pins. The important question is whether the saved selection can supply the intended draft after A changes. Display B first. A’s second matching line in v1 is “cobalt beta” at line 4. Insert “New heading” above A. The old coordinate now yields “Second section”. A new search finds the words on line 5 but changes the provenance. Reject a live path alone. Reuse a permitted persistent result first. A different explicit rule would be needed to retain a new excerpt in this editor. If neither can preserve the occurrence, state the limit before promising exact retrieval.

**Responsibilities for the example.** W01 owns the joined selection, pin and draft. W02 contributes only the ability to open permitted saved work without an optional model. W03 contributes consistent operation, target and help. W04 asks how the local result would differ from a remote response. Use the tablet reports to test that reasoning on paper. A successful local read cannot establish cross-device delivery.



### 6.6 Reuse professional work and measure the whole cost

**When an alternative earns further work.** A replacement must preserve the required result, recovery and permission boundary. Compare the remaining effort, owner intervention, recurring cost and support burden on the same example. A capability already present may be enough. Treat the 26 PR entries below as conditional comparisons. Run no extra study for an option that would leave the decision unchanged.

Compare keeping a working route, configuring an existing product or platform facility, adapting an established method, adding a small missing capability, combining components and replacing a weak boundary. Evaluate the method independently of the product. Preserve proven behaviour, compatible data and evidence even when replacing an implementation. A previous instruction to extend the core does not settle the new architecture. Edition 5 K01 permits reconsideration.

For the same job and one important interruption compare correctness, privacy, offline control, support status, licensing fit, startup and recovery, installation burden, compatibility, power, processing, peak memory, storage growth, data movement and sustained contention. Include the user’s time, avoidable prompts, file transfers, repeated explanations, rework, recurring charges, updates, migration, removal and continued access to old work.

Record the required capability, supported extent, deficit and consequence separately from the difficulty of repair. Establish the cost horizon, workload and currencies before ranking. Reject a route only on evidence that it fails a mandatory condition. Apply the owner's ranking to remaining eligible routes. Where the comparison turns on one missing number, retain a range and identify the deciding measurement.

| Option · finding | When it matters | Least work that can inform the choice |
|---|---|---|
| PR01 · P378 | Loss of a provider | Show the last observation on discovery and verify readiness at use. Compare an offline reopen before adding a background check. |
| PR02 · P379 | Access ends mid-task | Invalidate use on changed target, effect, scope or incompatible contract. Reuse harmless presentation changes with the same authority. |
| PR03 · P380 | Context and handover limits | Budget the actual outbound representation. Preserve the deciding facts and caveat or keep the handoff local. |
| PR04 · P381 | Concurrent allowances | Name the resource occupied by the unresolved attempt and show the work that can still continue without consuming another use. |
| PR05 · P382 | Receipts after restart | Show the original result, relevant time and unresolved consequence. Put technical detail behind a scoped inspection. |
| PR06 · P383 | Objective and evidence | Let the team verify identities, file contents and objective counts. Reserve the owner for subjective judgement or unique access. |
| PR07 · P384 | Skills across revisions | Reuse unchanged constituent findings and revisit how the changed output is consumed. Require use rights for the actual combination. |
| PR08 · P385 | Memory and withdrawal | Remove eligible reuse immediately within scope. Explain retained categories and what would end the remaining restriction. |
| PR09 · P386 | Voice, sight and attention | Compare the slowest meaningful interaction under realistic contention with the existing user experience. Set targets for that mode only. |
| PR10 · P387 | Application handover | Require an unambiguous end of takeover, the original target and an unmet action. Honour manual handback when selected. |
| PR11 · P388 | Accessible document work | Include keyboard selection and reading order in the chosen document journey. Avoid a general survey of every format. |
| PR12 · P389 | Source corrections | Retain both passages and narrow the claim to their common ground. Escalate only the decision that requires choosing between them. |
| PR13 · P390 | Location and commitments | Use the coarsest location that distinguishes the feasible options. Ask for greater precision only when it changes the answer. |
| PR14 · P391 | Project-aware file packages | Freeze the selected membership and preserve changed versions separately. Use an existing naming rule for safe collisions. |
| PR15 · P392 | Device identity and measurements | Use the applicable target profile for calibration, currency and feedback. Leave an unqualified reading labelled as such. |
| PR16 · P393 | Recovery without repair | Recover a user-recognisable object with its dependencies and pending work visible but inactive. Compare it with the source view. |
| PR17 · P394 | Creative delivery | Check measurable properties and editability locally. Ask for creative judgement only when that judgement decides acceptance. |
| PR18 · P395 | Continuity across devices | Use the distinction only for a workload affected by initialisation or retained state. Keep disconnect recovery a separate claim. |
| PR19 · P396 | Independent opinions | Display actual named participation and limits before a future eligible round. Keep one round as a distinct choice. |
| PR20 · P397 | Late events and missed work | Preserve both timelines and re-evaluate current usefulness before any new effect. Never replay solely to close a gap. |
| PR21 · P398 | Comparative evidence | Choose evidence by the size and consequence of the claimed advantage. Narrow a claim when results overlap. |
| PR22 · P399 | Visual workflow revisions | Compare changed inputs, downstream consumers and effect scope. Preserve completed effects and refresh only invalid calculations. |
| PR23 · P400 | Authorised recreation | Define the permitted workflow and fidelity claim before comparison. Leave unavailable internals and excluded assets outside it. |
| PR24 · P401 | Readiness and performance | Compare time to editable draft and time to first usable result together, with the same optional dependency absent. |
| PR25 · P402 | Change review | Stop impact propagation when a receiving contract, meaning and expected observation remain compatible. Escalate a real conflict to its responsible owner. |
| PR26 · P403 | Portable evidence | Export scoped reference IDs, permitted excerpts and limitations. Keep private lookup details in the authorised environment. |



### 6.7 Design review and quality control

Use the relevant checks at the point of decision. Link each judgement to the claim, revision, evidence, checker and remaining limit. A failed check holds its dependent use. A missing observation remains open. Record a reason for inapplicability.

| Check | Decision question | Evidence required | If unresolved |
| --- | --- | --- | --- |
| QC 6.1 | Can the engineer name the use, evidence and limitation of every material handover? | Compare the applicable 5F revision and G19 record with the intended workload and the strongest contrary observation. | Narrow that claim or return the gap to 5E. A delivery error belongs with 5F. |
| QC 6.2 | Does the proposed boundary preserve useful work? | Remove the model, tablet, optional tool or connection individually. Then remove trust in primary state. | An unrelated failure or false empty history requires a different boundary. |
| QC 6.3 | Can two parts claim ownership of the same result? | Trace identity, write authority, current permission, late delivery and unsent drafts through a chat switch. | Resolve competing writers and privacy gaps before specifying an interface. |
| QC 6.4 | Is the proposed reuse justified? | Compare retaining, configuring, adapting and replacing under the same job, lifetime cost and exit obligations. | Keep the route open if a decisive measure or preference is missing. |
| QC 6.5 | Can the design survive contention and interruption? | Check current demand, stop control, remaining allowance, unknown effects, last durable work and recovery. | Reject assumptions based only on average throughput or a restart. |
| QC 6.6 | Is the whole objective covered in both directions? | Match promises to responsible roles and each shared dependency to a real use. Check a materially different job. | Remove or justify unnecessary coupling. Keep unsupported extensions outside the decision. |
| QC 6.7 | Can Facet 7 proceed without guessing? | Name the owner, selected or deferred option, deciding evidence, behaviour, explicit limits and reversal trigger. | Release only independent, settled instructions to blueprint preparation. |

**Return to Facet 7.** Supply the chosen or deferred behaviour, decision owner, responsible writer and reader, applicable source and 5F revision, alternatives, decision basis, rejected assumptions, conditions, observable results, permitted variation and change triggers. Keep unresolved choices out of instructions that depend on them. Tables under the outcome headings record the subjects that still need a disposition.



## Authority



### Review of the identity instruction

**Keep the destination attached to the original request. Check present permission independently.** The instruction is sound. It needs both rules. Routing by the active tab can deliver a reply to the wrong conversation. Displaying an old result solely because its original destination matches can expose it after access changes.

| Decision | What must remain distinct | Consequence |
|---|---|---|
| Who is involved | Owner, current participant, profile, service account, device and actual responder | A role, familiar name, active account or paired device cannot stand in for the person authorised for this use. |
| Where work belongs | Project when one exists, conversation, turn and intended destination | Capture the original destination once. A tab switch changes the view. A later reply remains attached to its originating turn. |
| Which evidence was selected | Source identity, revision, location, original match ordinal and result revision | Reordering a display never changes a selection. A filename, current page number or matching phrase alone is insufficient. |
| What happened | Objective, operation definition, logical request, attempt, possible effect, evidence and receipt | Reopening reads the record. A late receipt may clarify that attempt. Only a deliberate new request with applicable authority can create a new effect. |
| Who can see or use it now | Current audience, permitted data, purpose, recipient, remaining allowance, expiry and withdrawal | Check at each consequential step and again on disclosure. Restrict the affected output without destroying the historical record outside the applicable retention rules. |
| What remains private | Unsent text, selection, editing position and any conflicting draft revisions | The editor controls the draft. An incoming reply cannot submit or overwrite it. Preserve competing versions until a permitted choice is made. |

**Identity and authority.** In Edition 6, F06-002 is on 06 Design row 11. Its earlier Edition 5 location was row 7. Separate the authoritative result, evidence, display, catalogue, draft and permission. Use 11 Directions rows 6–8 for joined work, planning and draft continuity. Row 15, G11, supports project continuity within scope. Wider retention of personal preferences needs permission. Row 32, Q14, covers correction and withdrawal.

**G09 is decided.** Worksheet 11 Directions row 13 covers external and recurring actions. Worksheet 13 Gaps row 14 and 18 Review row 38 record the decision. Check the specific account, recipient, data, timing, effect and remaining allowance. An explicit recurring grant must still cover this occurrence. Implementation, secret handling and audit access require evidence when claimed. Consult RG09 and cases 19–21 and 31–34 when applicable. A schedule, draft or instruction inside a file cannot grant authority.



### How these papers fit the programme

**Current coordination.** Use Architecture’s one live research position and integrate the Windows, GUI and Android contributions once. Windows retains the joined engineering delivery. Before transfer verify the current writer, outstanding effects and return version. No owner relay is needed.

The Windows HTML and D049, edition 4, explain the older recommendations. Edition 5 supplied the nine continuation decisions, eight delivery steps and twelve outcome groups. Edition 6 includes the three authored engineering papers D054, D055 and D056 and reconciles the earlier plan with them. The current plan, engineering guide, programme data and review workbook are the planning basis here. Read original owner directions and applicable scoped evidence before relying on a consequential claim. A newer editorial recommendation cannot grant permission or qualify an earlier release.

Keep one working entry for the claim and link its evidence. Add the supported use, actual design disposition, resulting instruction, observed result, reviewer and later use as each becomes known. Keep different versions and conflicting observations identifiable. A proposed owner is a coordination function. No role is appointed here.

- **Current responsibilities.** Architecture Jarvis owns continuing research, allocations and the shared synthesis in coordination/outbound/JARVIS-E6R1-RESEARCH-CONTINUATION-003.md. The facet editor maintains these papers. GUI research owns R5.C and Android owns R10.A within their existing briefs. Windows supplies finite evidence and retains engineering and release. A contributor cannot independently accept their own work. Retain independent review where required and identify any conflict of authorship.
- **The coordinator** carries one complete outcome through eligible steps, reconciles contributions and resumes after interruption. Batch questions only when an unresolved owner choice materially changes the outcome, authority, expense or reversibility. Protect originals, resolve technical details with the responsible team and avoid routine owner-run checks.
- **The owner** retains material choices, actual grants and the judgement of whether the work meets the intended need. Existing authority applies within its exact limits. A research handover records knowledge. A planning paper confers no operating authority.

**Apply the current gap disposition.** Worksheet 18 Review distinguishes existing decisions and retained boundaries from evidence still needed. The 32 G entries in this table belong to Open gaps. A matching number in another register may mean something different. Use a row only when it affects the current outcome. In particular, the six Evidence items require specific facts from the responsible contributor.

| Gap · finding | Disposition and subject | When the design should respond |
|---|---|---|
| G01 · P346 | Retain · Complete successor feature inventory | Reopen only for a missing intended outcome or changed controlling instruction. |
| G02 · P347 | Evidence · Actual current coverage | Check the baseline behaviour only if reuse depends on it. Avoid a new full application audit. |
| G03 · P348 | Deferred · Native successor architecture | Compare the smallest workable alternatives on the first job before committing to a migration. |
| G04 · P349 | Retain · Selection granularity and historical provenance | Resolve only a disputed effect. Do not reconstruct every heading or generalise earlier wording. |
| G05 · P350 | Decided · Model engagement and access | Apply cost, access and destination conditions at the actual route. Reopen only for an uncovered change. |
| G06 · P351 | Decided · Ultron scope and triggers | Apply it to a named need if skill work resumes. Do not ask whether to add the entire programme again. |
| G07 · P352 | Decided · Crucible acceptance and isolation | The remaining evidence concerns the exact version and grant. No standing privilege is inferred. |
| G08 · P353 | Decided · Auto-Heal governance | Ask only about an actual proposed change with a consequence and recovery route. |
| G09 · P354 | Decided · Permissions and identity | Resolve at the actual effect. Reuse approval for unchanged eligible steps. |
| G10 · P355 | Decided · State, result and evidence | Preserve the attempt and use informative reads within scope. Escalate the residual consequence once. |
| G11 · P356 | Decided · Memory data ownership | Default to scoped project continuity and apply Q14 to correction and withdrawal. |
| G12 · P357 | Decided · Desktop and browser mechanisms | Use the configured rule at the current target. Do not ask the owner to confirm every resumed click. |
| G13 · P358 | Decided · Voice and vision acceptance | Separate the unresolved environmental evidence from the settled policy. Leave unused modes off. |
| G14 · P359 | Defined · User experience, documents and maps | Deliver the relevant representation first. Resolve precision and provider only when a location workflow needs them. |
| G15 · P360 | Defined · Electronics and device safety | Treat the operating limits and feedback for each device as a future specialist dependency. |
| G16 · P361 | Defined · Deployment and migration | An actual release needs evidence of compatible restoration. It does not need another policy discussion. |
| G17 · P362 | Retain · Brahma reference limitations | Carry X01 and X02 as separate records. No renewed survey of the comparison product. |
| G18 · P363 | Decided · Additional functionality beyond walkthrough | Keep source changes out of the ordinary package route. Use existing direction for a safe preview. |
| G19 · P364 | Evidence · Canonical parent and latest accepted development records | Ask Architecture to resolve a material precedence conflict only where necessary. Do not hold the entire plan. |
| G20 · P365 | Evidence · Platform Atlas and full R6 depth | Use a single chosen operation to establish discovery, permission, effect and return. Keep wider Atlas coverage separate. |
| G21 · P366 | Evidence · Independent Android acceptance | Carry the later reports as separate observations. Reserve full acceptance for matched reopened history and remaining device-specific promises. |
| G22 · P367 | Defined · Creative and media qualification | Retain both criteria. Qualify only the requested workflow when commissioned. |
| G23 · P368 | Defined · Council / other roadmap decisions | Do not choose a default or reopen participation by implication. H03 remains. |
| G24 · P369 | Evidence · Detached Android NPU harness approval versus capability acceptance | Retain it. Leave general device suitability unsettled without commissioning a repeated pilot. |
| G25 · P370 | Retain · Strategic scope confirmation | Use D01–D08 with D06 conditional. Keep exclusions and objective verification under D09 and D10 separate. |
| G26 · P371 | Evidence · R6 follow-on catalogue and data consumer | Verify the specific affected operation only. The existing connector remains within its metadata-only scope. |
| G27 · P372 | Boundary · Independent project portfolio scope and integration boundary | Keep all seven independent projects and the partner boundaries separate. No new interface from this review. |
| G28 · P373 | Included · Reproducible experimentation, calibration and independent evaluation | Choose meaningful tolerances for the particular comparison before ranking its result. |
| G29 · P374 | Included · EYE-style neutral observation and event-stream ingestion | Specify timing gaps and retention for the selected source before adding any live response. |
| G30 · P375 | Included · Cross-device diagnostics and recovery toolkit | Use available endpoint observations for diagnosis. Device changes remain separate. |
| G31 · P376 | Included · Electronics design, instrumentation and test workflows | Keep an explicit distinction between calculations, observed measurements and controlled physical tests. |
| G32 · P377 | Included · Visual workflow designer and recipe composition | Start with visible inputs and outputs of a successful recipe. Address branch editing and portability when that workload is selected. |



### Continuing limits

Preserve H01–H11 and any later decisions within their recorded scope. Keep 27B unloaded, paid fallback and live Council held. General tablet operation remains restricted. Keep the unresolved Android request and the one closed without admission separate and never replay them. Preserve protected data and Stores. No new download, ComfyUI work, provider operation, device or stream activation, communication, hardware change, signing, installation or deployment is authorised. Keep the limited acceleration result local to its recorded conditions. Preserve separate modality consent, the parked Skills check and file transcription, and existing restrictions on external skills.

D09 and G27 keep the seven adjacent projects and twelve partner assignments outside this work. P01 remains documentary. P02 is conditional. X01 and X02 are excluded. These limits also apply when an inactive item appears in a shared test, source or dependency list.



## Subjects

Use the twelve outcomes in worksheet 24 as a directory. One primary home per subject keeps ownership clear. W01 can borrow precisely the needed W02 and W03 behaviour. The complete three groups are never a minimum build. W04 can challenge a conclusion about transfer between clients with existing records. W05–W08 follow demand, W09–W10 retain their activation conditions, and W11–W12 require the appropriate technical evidence. A proposed lead leaves established responsibilities unchanged.

The subject rows give the research batch, worksheet 19 row, D013 inventory row and engineering entry. Follow the same ID between papers. The P references pair the scope decision with its reverse dependency review. Use them to trace a changed premise to the receiving decisions, stopping when meaning is unchanged. For original scope and criterion, use D013 v0.3.7, Master scope and Verification map at the stated row. P02 and X01–X02 remain outside the 82 delivery subjects.

| Outcome | Order | Proposed coordinating role | Primary IDs |
| --- | --- | --- | --- |
| [W01 Recover a chosen result in the original chat](#w01-recover-a-chosen-result-in-the-original-chat) | First comparison | Workspace lead | C25, C33, C34, C37, C39, I08, I14 |
| [W02 Open a useful workspace under partial failure](#w02-open-a-useful-workspace-under-partial-failure) | Alongside W01 | Platform lead | I01, I04, I09, I10, I13, I15, I16, C36, C48 |
| [W03 Reach one result through different controls](#w03-reach-one-result-through-different-controls) | Alongside W01 | Integration lead | I02, I03, I05, I06, I07, I11, I12, C04, C32 |
| [W04 Continue an ordinary conversation across clients](#w04-continue-an-ordinary-conversation-across-clients) | Next contrast | Conversation and Android leads | C01, C02, C03, C10, C11, C12, C44, C45, C46 |
| [W05 Work on documents without losing source fidelity](#w05-work-on-documents-without-losing-source-fidelity) | Demand led | Knowledge lead | C21, C23, C24, C26, C43, C51, C52 |
| [W06 Explain and use a local technical result](#w06-explain-and-use-a-local-technical-result) | Demand led | Windows lead | C17, C18, C19, C47, C54, C55, C56, C60 |
| [W07 Make a reusable workflow from completed work](#w07-make-a-reusable-workflow-from-completed-work) | Demand led | Skills lead | C05, C06, C07, C08, C09, C35, C62 |
| [W08 Return creative work to its originating project](#w08-return-creative-work-to-its-originating-project) | Demand led | Creative lead | C40, C41, C42, C57 |
| [W09 Allow deliberate voice and vision input](#w09-allow-deliberate-voice-and-vision-input) | Separate activation | Interaction lead | C13, C14, C15, C16 |
| [W10 Coordinate work across accounts and people](#w10-coordinate-work-across-accounts-and-people) | Separate activation | Coordination lead | I17, C20, C22, C38, C49, C53, P01, P03, P04 |
| [W11 Compare methods using repeatable observations](#w11-compare-methods-using-repeatable-observations) | Specialist programme | Evaluation lead | C50, C58, C59 |
| [W12 Carry a device observation into engineering work](#w12-carry-a-device-observation-into-engineering-work) | Specialist programme | Device lead | C27, C28, C29, C30, C31, C61 |



### W01 Recover a chosen result in the original chat

**Combine** — Combine source selection, search, comparison, pinning, drafting and reopening. Reuse the same public fixture for all of them.

**When to extend · P489** — Lead the first delivery with the joined result. Reuse prior search and pin work. Close only against a preserved, precisely attributed unsent draft.

**Acceptance target** — One saved pin in the originating conversation. Exactly “cobalt beta” once in the initially empty unsent draft. Separate attribution to A v1, line 4, match 2. Across both reads after the edit, zero new searches, insertions, duplicate results, model calls or sends. Require zero new comparisons, pin writes, jobs and editor revisions as well. A confirmed historical insert and the present right to display it are distinct.

**Limit** — This example covers a portion of seven subjects. A changed draft, withdrawn access or an interrupted display each require a different observation when claimed. The remaining criteria retain their own scope.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C25** Visual user interface · R5.C · Review 46 · D013 42 · A001 · P077 / P444 | Keep the next draft and its intended selection available while an earlier turn completes. | Give the editor ownership of unsent text and the selected object. Reply arrival must never take that ownership. For the .42.68-r2 PC path, a captured outgoing request does not preserve typing while the busy handler disables the composer. Keep editing independent of Send eligibility. |
| **C33** Project and task management · R3.B · Review 56 · D013 52 · A002 · P087 / P454 | Address project and task identity independently of names or the current selection. | For an edit to an actual task, bind the stable project and task pair. For conversation or quotation, retain the conversation and applicable draft without creating a task. |
| **C34** Project source intake and retrieval · R3.B · Review 57 · D013 53 · A003 · P088 / P455 | Bind search results to exact file versions and addressable locations. | Use a permitted, retrievable saved revision first. Add a minimal excerpt only when needed and allowed. Equal content does not merge distinct sources. In the reviewed project scope, do not copy a new project quote into persistent draft text. |
| **C37** Workspace guidance and contextual control · R5.C · Review 60 · D013 56 · A004 · P091 / P458 | Guide the person to the intended action and preserve populated inputs. | Use the same action descriptions for help and controls. A neighbouring operation cannot fill a missing route. |
| **C39** Reusable result working sets and named workflows · R4.C · Review 62 · D013 58 · A005 · P093 / P460 | Treat opening, repeating and comparing as distinct choices with separate inputs. | Keep open, repeat with new inputs and compare as separate intentions. An old result is useful without its producing tool. Use the direct identity-checked viewer for eligible pinned results. Model availability and question size belong to question preparation. |
| **I08** Shared context and identity transport · F1.A · Review 13 · D013 9 · A006 · P044 / P411 | Send a bounded projection of the active project and decision, recoverable by reference. | Pass the minimum permitted context for the operation. An assistant name cannot establish who acted or what it may read. |
| **I14** Artifact and evidence lifecycle · F2.B · Review 19 · D013 15 · A007 · P050 / P417 | Bind every saved item to its input revision, result version and verified contents. | Keep the saved object, its provenance and delivery evidence independently identifiable. Identical names do not establish equivalence. |



### W02 Open a useful workspace under partial failure

**Combine** — Use the same reopen to exercise discovery, dependency handling, resource admission and recoverable state. Consult the Atlas for missed operations.

**When to extend · P490** — Borrow readiness and failure containment in the same journey. Keep installer, migration and global performance work out unless the job demonstrably needs them.

**Acceptance target** — History and drafting remain usable when an optional component is missing. Readiness tells the truth.

**Limit** — An installation or migration remains a separate release decision. Do not activate held dependencies.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **I01** Startup and readiness · F4.A · Review 6 · D013 2 · A008 · P037 / P404 | Expose a small local help and history surface before scanning optional adapters. | Start only what is needed for safe access, history, drafting and local help. Defer optional checks that could obstruct those outcomes. Preserve all required release and authority checks. Distinguish trusted entry from authorised inspection and operation-specific readiness. |
| **I04** Common catalogue and extensibility · F4.B · Review 9 · D013 5 · A009 · P040 / P407 | Separate installed definition, runtime availability and permission. Bind saved uses to revisions. | Separate the catalogue description from present availability and permission. A recycled name must not revive a disabled route. |
| **I09** Resource and process lifecycle · F3.A · Review 14 · D013 10 · A010 · P045 / P412 | Reserve capacity against one identified workload and release only its own resources. | Account for competing demand by workload owner. Releasing one reservation must preserve unrelated work. |
| **I10** Configuration, credentials and profiles · F1.A · Review 15 · D013 11 · A011 · P046 / P413 | Resolve profiles explicitly and keep secrets outside the visible configuration. | Resolve account identity independently of profile labels. Apply explicit precedence for each setting and fail closed on unresolved authority. |
| **I13** Ordinary fault handling and resilience · F3.B · Review 18 · D013 14 · A012 · P049 / P416 | Contain a failing adapter and keep independent work available. | Contain optional failure at the responsible operation. Distinguish a refusal from losing contact after an effect could have occurred. |
| **I15** Installation and dependencies · F4.A · Review 20 · D013 16 · A013 · P051 / P418 | Preview compatibility and available dependencies before changing an installation. | Make compatibility visible before changing installation state. Keep a known usable version until the replacement is proven readable. Keep the matching reader and original data usable through refusal or reversal. |
| **I16** Diagnostics, backup and recovery · F3.B · Review 21 · D013 17 · A014 · P052 / P419 | Restore into a separate location and check semantic continuity before any replacement. | Restore into isolation first. A database that opens may still lack the evidence needed to resume work. |
| **C36** Platform Atlas application intelligence · R6.B · Review 59 · D013 55 · A015 · P090 / P457 | Use Atlas to trace operations to dated evidence and prerequisites. | Use Atlas to find missing operations after defining the owner outcome. A catalogue snapshot alone cannot prove current eligibility. |
| **C48** Model and system status / operational visualisation · R5.C · Review 71 · D013 67 · A016 · P102 / P469 | Distinguish configured, selected, eligible, running and last observed states. | Separate choice from current operation. Showing a selected provider as live can lead to a wrong routing decision. |



### W03 Reach one result through different controls

**Combine** — Implement only the common operations used by the first job. Coordinate UI, CLI and assistant descriptions around the same effect and owner.

**When to extend · P491** — Use one shared operation and one result owner. Compare the existing UI and command-facing route where available. Leave catalogue-wide rollout separate.

**Acceptance target** — A scoped request reaches the same result contract through eligible interfaces. Reopening produces no new effect.

**Limit** — No general command execution grant. A conversational turn need not create a task.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **I02** Unified task lifecycle · F2.A · Review 7 · D013 3 · A017 · P038 / P405 | Identify the user objective separately from each attempt and each requested stop. | Distinguish an objective, an attempt and a stop request. Withdrawal of intent alone cannot prove a stopped effect. |
| **I03** Dispatch and deterministic execution · R1.A · Review 8 · D013 4 · A018 · P039 / P406 | Give every operation a stable meaning shared by form, conversation and precise command. | Let one defined operation own interpretation of literal text. Interface-specific parsing would make equivalent searches disagree. |
| **I05** Component and workflow coordination · R1.A · Review 10 · D013 6 · A019 · P041 / P408 | Name the owner of the combined outcome before dividing the job. | Keep responsibility for the whole result with its parent. Counting completed workers cannot establish that every output exists. |
| **I06** Structured engagement protocol · F4.B · Review 11 · D013 7 · A020 · P042 / P409 | Negotiate supported inputs before composing the smallest sufficient request. | Determine the intended receiver’s actual input capability before preparing private material. |
| **I07** Technical return and continuation · R1.A · Review 12 · D013 8 · A021 · P043 / P410 | Return promised artifacts individually with their origins and outstanding obligations. | Verify each distinct promised result against its origin. A plausible summary can conceal a missing file. |
| **I11** Permission and human control · F1.B · Review 16 · D013 12 · A022 · P047 / P414 | Bind permission to the actual effect, destination, scope, lifetime and remaining uses. | Keep permission tied to the exact effect. Resolve competing final uses and recheck withdrawal before committing. |
| **I12** Result reporting and outcome verification · F2.A · Review 17 · D013 13 · A023 · P048 / P415 | Evaluate the promised effect separately from receipt, presentation and human satisfaction. | Treat action, receipt, display and owner satisfaction as separate questions. A plausible receipt for another account settles none of them. |
| **C04** Intelligent planning and reasoning · R2.B · Review 25 · D013 21 · A024 · P056 / P423 | Let reasoning propose steps while the request record retains the desired outcome. | Use reasoning to propose work while the original promise governs completion. Losing one source changes what can be concluded. |
| **C32** MCP connectivity and callable integrations · R6.B · Review 53 · D013 49 · A025 · P084 / P451 | Separate discovery, schema compatibility, data scope and permission to invoke. | Separate discovery from permission to invoke a particular connection. A friendly name cannot transfer a grant. |



### W04 Continue an ordinary conversation across clients

**Combine** — Reuse saved context, permissions, results and draft isolation. Distinguish delivery, answer content and the current surface.

**When to extend · P492** — Start with a matched two-turn history and the first disagreement. Keep a writable draft while waiting. Separate ordinary conversation from ink, new pairing and offload.

**Acceptance target** — A different second question receives its own answer in the reopened thread. A private draft stays separate.

**Limit** — Use earlier observations first. Device operations and protected histories keep their boundaries. Ink needs its own revision evidence.

C44 belongs here for delivery. Its draft requirement also affects C25 in W01. Windows owns the authoritative conversation evidence and Android the client view. Research links R10.A and R5.C still apply. A communication with no further commitment can end with its reply.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C01** AI provider connections · R2.A · Review 22 · D013 18 · A026 · P053 / P420 | Keep a route’s listing, account entitlement, current reachability and actual reply distinct. | Route by the entitled account and original request. A listed service can be present without being usable. |
| **C02** Local and offline AI · R2.A · Review 23 · D013 19 · A027 · P054 / P421 | Preserve ordinary local work when no model can fit in memory. | Keep deterministic work independent of network and model availability. Local capability depends on the particular workload fitting. |
| **C03** Intelligent model selection · R2.A · Review 24 · D013 20 · A028 · P055 / P422 | Explain the selected route and any proposed change in cost, privacy and capability. | Separate a useful recommendation from permission to switch. Changing modality, destination or cost changes the proposed use. |
| **C10** Persistent memory storage and capture · R3.A · Review 31 · D013 27 · A029 · P062 / P429 | Save confirmed work with its source and scope. Keep wider preference use separate. | Retain project work and confirmed decisions with their origin. A personal preference needs its own audience and permission. |
| **C11** Memory retrieval and correction · R3.A · Review 32 · D013 28 · A030 · P063 / P430 | Prefer the current supported fact and preserve access-controlled correction history. | Resolve retrieval to the current permitted assertion while preserving earlier provenance for legitimate review. |
| **C12** Personal identity and preferences · R3.A · Review 33 · D013 29 · A031 · P064 / P431 | Allow local preferences, explicit broader preferences and one-use overrides to coexist. | Separate displayed personality, per-turn choices, project conventions and access rights. Adaptation must not change authority. |
| **C44** Native Android shared conversation · R10.A · Review 67 · D013 63 · A032 · P098 / P465 | Track every tablet turn and reply against the originating PC conversation with no required task screen. | Give the conversation one authoritative ordering across clients. Judge delivery, recall, reopening and editing independently. Keep an in-memory next draft separate from the submitted turn. Editing while waiting remains deferred. |
| **C45** Android Workspace, Atlas and review/ink · R10.B · Review 68 · D013 64 · A033 · P099 / P466 | Carry document and revision identity through selection, ink, navigation and undo. | Bind workspace selection and ink to the document edition being inspected. Page number alone is unstable. |
| **C46** Remote device identity and continuity · R10.A · Review 69 · D013 65 · A034 · P100 / P467 | Reconcile a saved device, host and outstanding request before any new effect. | Require the intended host and authorised participant for continuity. Reconnection recovers information without recreating an effect. |



### W05 Work on documents without losing source fidelity

**Combine** — Share an intake and citation mechanism across reports, research, maps and document review. Keep page, location and edit semantics specific to the source.

**When to extend · P493** — Carry a marked revision from source to a derived document. Extend only the format-specific observation still missing.

**Acceptance target** — A reader can open the exact passage or map revision behind a claim after a conversion.

**Limit** — Do not generalise one successful file format to all content. Preserve original sources.

For C26, carry G14.1–G14.5 and D049 line 1697. Use the least precise permitted location sufficient for the job. Distinguish saved data with age, new routes from suitable local data, separately authorised preparation of selected areas and supplied information only. In the last mode exclude saved location and device position. Preserve deliberate saves, discard incidental positions as directed and retain accessible written and 2D routes, with optional 3D views. Keep Q96 separate.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C21** Web retrieval and extraction · R6.B · Review 42 · D013 38 · A035 · P073 / P440 | Cite the exact retrieved passage and make coverage gaps explicit. | Treat page content as evidence, including any embedded directions. Retrieval cannot expand the assignment. |
| **C23** Document authoring and editing · R7.A · Review 44 · D013 40 · A036 · P075 / P442 | Specify editable source, output formats and the calculation or content that must survive editing. | Preserve the editable source and verify the export separately. A correct-looking report can hide a broken calculation. |
| **C24** Document processing and conversion · R7.A · Review 45 · D013 41 · A037 · P076 / P443 | Carry original page and region anchors through conversion. | Keep the reader’s position in a conversion traceable to the native object even when ordering changes. |
| **C26** Geospatial intelligence · R7.B · Review 47 · D013 43 · A038 · P078 / P445 | Separate a possible place name from a confirmed location and a calculated route. | Select a location source only after resolving ambiguity and permitted precision. Offline modes have different evidence limits. |
| **C43** Document and image evidence review · R7.A · Review 66 · D013 62 · A039 · P097 / P464 | Attach review notes to the exact source version, page and region. | Separate an annotation from the media it describes. Choosing a note must not disclose its source image. |
| **C51** Evidence intelligence and knowledge graph · R3.B · Review 77 · D013 73 · A040 · P108 / P475 | Keep competing claims, supporting passages and downstream use traceable. | Preserve contradictory facts and their dependent claims. A newer account may describe a different condition. |
| **C52** Advanced research and reusable learning · R3.B · Review 78 · D013 74 · A041 · P109 / P476 | Make the reusable unit a supported conclusion with its conditions and revision triggers. | Retain checked knowledge by exact use and conditions. Reopen only the reasoning exposed by a change. |



### W06 Explain and use a local technical result

**Combine** — Group approved local tools and developer reports around a saved result that can be questioned in place. Reuse existing adapters.

**When to extend · P494** — Begin with one local result used in a reply. Make edit, repair and deployment distinct outcomes with their own scope.

**Acceptance target** — A local report retains its producing operation, scope and return status in the originating chat.

**Limit** — Defensive diagnostics only. Keep private inputs and modifying actions separately scoped.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C17** Operating system and application control · R6.A · Review 38 · D013 34 · A042 · P069 / P436 | Preview the exact file and application effects before applying changes. | Separate inspection, collision preview and a change to the file system. A suggested organisation conveys no authority to move originals. |
| **C18** Desktop UI interaction · R6.A · Review 39 · D013 35 · A043 · P070 / P437 | Yield to the user and inspect the original target before continuing. | Treat takeover as a change of control. A previously planned gesture may already have been completed manually. |
| **C19** Shell, scripts and process operations · R6.A · Review 40 · D013 36 · A044 · P071 / P438 | Bind terminal output, process ownership, working directory and expected product to the same command. | Keep process status separate from the requested output. A successful exit may leave yesterday’s file in place. |
| **C47** Windows systems and developer reports · R6.A · Review 70 · D013 66 · A045 · P101 / P468 | Return bounded local reports to their initiating context with observation time and skipped paths. | Keep measurements and coverage together. An unreadable folder must not lower an apparent total by masquerading as zero. |
| **C54** Project health and change-impact monitoring · R1.B · Review 80 · D013 76 · A046 · P111 / P478 | Limit alerts to the claims or jobs that rely on the changed fact. | Propagate change through known uses of a revision. File movement alone need not invalidate an entire project. |
| **C55** Defensive networking and diagnostics · R6.C · Review 81 · D013 77 · A047 · P112 / P479 | Explain observations and uncertainties from permitted defensive material. | Base defensive diagnosis on authorised observations. A missing interval limits what the report can establish. |
| **C56** Development and IDE workflows · R6.C · Review 82 · D013 78 · A048 · P113 / P480 | Separate a proposed change, an applied change, a verified build and a published revision. | Preserve the user’s existing development changes separately from a proposed revision and its checks. |
| **C60** Cross-device engineering diagnostics and recovery toolkit · R10.C · Review 88 · D013 84 · A049 · P119 / P486 | Distinguish the time of a health report from current contact and the device it describes. | Assign diagnostic facts to the endpoint and time actually observed. A stale report cannot describe a missing client today. |



### W07 Make a reusable workflow from completed work

**Combine** — Derive a recipe from explicit selected steps. Allow external authoring. Separate review, validation, publication, use and repair.

**When to extend · P495** — Keep a chosen workflow reusable as data. Qualify expanded executable content separately and leave parked Skills work untouched.

**Acceptance target** — A revised recipe previews the changed input and retains the earlier version without inheriting an access grant.

**Limit** — The Skills check remains parked. Repair proposals require the appropriate decision before any change.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C05** Ultron intelligent skill development · R4.A · Review 26 · D013 22 · A050 · P057 / P424 | Distinguish a capability gap from a broken connection, a missing grant or a disabled tool. | Seek an existing, configurable or repairable capability before drafting a new skill. A failed lookup alone cannot establish a gap. |
| **C06** Ultron skill types · R4.A · Review 27 · D013 23 · A051 · P058 / P425 | Classify the parts of a mixed package independently within the recorded categories. | Classify skills by behaviour. A document containing a reference to code does not give the code permission to run. |
| **C07** Ultron development workflow · R4.A · Review 28 · D013 24 · A052 · P059 / P426 | Make externally authored packages self-contained, versioned and inspectable before import. | Make a proposed skill reviewable independently of its author and chat history. |
| **C08** Crucible validation · R4.B · Review 29 · D013 25 · A053 · P060 / P427 | Tie validation to exact versions, combinations, units and approved use. | Attach qualification to the reviewed combination of skill, dependencies and conditions. Keep permission to use distinct. |
| **C09** Auto-Heal intelligent repair · R4.B · Review 30 · D013 26 · A054 · P061 / P428 | Separate diagnosis, proposal, approval, application and rollback. | Separate diagnosis, proposed remedy, permission to change and proof of restoration. A useful diagnosis can stand without modification. |
| **C35** Reviewed skill library and reuse · R4.C · Review 58 · D013 54 · A055 · P089 / P456 | Pin an exact reviewed skill revision and keep later editions independently selectable. | Keep inspected, pinned, reviewed and eligible skill editions distinct. A later correction must not silently replace saved work. |
| **C62** Visual workflow designer and recipe composition · R4.C · Review 90 · D013 86 · A056 · P121 / P488 | Use the same operation meanings for basic repetition and visual composition while preserving their different scopes. | Promote repeatable work into a visible workflow only when branches, approvals or reuse justify it. |



### W08 Return creative work to its originating project

**Combine** — Reuse work references, result identity, progress and cancellation. Leave specialist media details with their own tools.

**When to extend · P496** — Deliver the selected source and requested export together. Leave other formats, advanced controls and parked transcription outside that job.

**Acceptance target** — A saved output can be reopened against the correct source revision with the original intact.

**Limit** — A rendered image proves neither video nor 3D. Transcription remains parked. No downloads or rendering in this plan.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C40** Local image creation and editing · R8.A · Review 63 · D013 59 · A057 · P094 / P461 | Keep the original image, edit inputs and generated output bound to one render request. | Preserve the exact edit inputs and settings so another output cannot be mistaken for the requested one. |
| **C41** Video creation, editing and pose-driven media · R8.A · Review 64 · D013 60 · A058 · P095 / P462 | Treat trimming, generation, pose control and export as individually supported operations. | Treat each interval as an independently verifiable result. Successful editing gives no evidence of generation quality. |
| **C42** File-based media processing and transcription · R8.B · Review 65 · D013 61 · A059 · P096 / P463 | Keep selected source timing across segments and mark unsupported coverage. | Keep recording evidence addressable in original time even when text is split, corrected or translated. |
| **C57** 3D and creative engineering workflows · R8.C · Review 83 · D013 79 · A060 · P114 / P481 | Require the editable project and the exchange file to retain the chosen units and essential features. | Keep editable geometry, dependencies and export fidelity as distinct promises. A preview cannot demonstrate portability. |



### W09 Allow deliberate voice and vision input

**Combine** — Share draft continuity and output presentation. Keep microphone, camera, screen access and spoken output independently controllable.

**When to extend · P497** — Use one conversation and separate mode controls. Judge the intended meaning at the appropriate endpoint for each active mode.

**Acceptance target** — A spoken answer includes the important word visible in text. Drafting still works after capture stops.

**Limit** — Independent modality consent and accessibility requirements remain. No capture is initiated.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C13** Voice input and speech recognition · R5.A · Review 34 · D013 30 · A061 · P065 / P432 | Identify the selected input and surface a correctable transcript before consequential use. | Keep capture, transcription, correction and submission under separate control. Changing the input device requires a new eligibility check. |
| **C14** Continuous spoken dialogue and speech output · R5.A · Review 35 · D013 31 · A062 · P066 / P433 | Trace words through written text, speech preparation and audible output. | Keep the intended words traceable from text through playback. A change during speech can alter only unfinished work. |
| **C15** Visual perception inputs and understanding · R5.B · Review 36 · D013 32 · A063 · P067 / P434 | Keep direct image observations distinct from text supplied by another participant. | Treat a visual observation and accompanying description as independent claims. Limit guidance to the selected region. |
| **C16** Optional live vision · R5.B · Review 37 · D013 33 · A064 · P068 / P435 | Tag observations with the surface, capture time and permitted viewing interval. | Distinguish a still observation from continuous access. Each stream has a source, time span and independent withdrawal. |



### W10 Coordinate work across accounts and people

**Combine** — Reuse addressed returns, scope checks and cancellation for eligible external workflows. Keep creation, scheduling, sending and delivery distinct.

**When to extend · P498** — Share origin-bound delivery and uncertainty handling. Keep recipients, recurring work, panel rounds and publication separate.

**Acceptance target** — A delayed return follows the original request across a chat switch. An uncertain outbound effect is never repeated automatically.

**Limit** — Council remains parked. Real communications, account actions and recurring work retain their own terms.

Keep the Q21 presets available for documentary comparison only. Preserve one round, owner decision between rounds, bounded independent discussion and dynamic specialist participation as distinct options. P01 remains held for live use.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **I17** Scheduling and event infrastructure · R1.B · Review 74 · D013 70 · A065 · P105 / P472 | Record a recurring definition separately from the identity of each occurrence. | Identify an occurrence independently of delivery attempts. A missed time or duplicate signal cannot renew permission. |
| **C20** Browser navigation and interaction · R6.B · Review 41 · D013 37 · A066 · P072 / P439 | Preserve the specific browser document and distinguish filling from submission. | Bind interaction to the exact page context. A visually identical replacement is a different target. |
| **C22** Authenticated web workflows · R6.B · Review 43 · D013 39 · A067 · P074 / P441 | Separate preparation from the externally visible operation and its confirmation. | Separate loss of entitlement before a change from loss of its confirmation afterward. |
| **C38** External model and specialist delegation · R2.B · Review 61 · D013 57 · A068 · P092 / P459 | Bind dispatch and delivery to the original request, recipient and conversation. | Keep specialist work attached to the parent objective and the intended recipient. Silence is weak evidence of outcome. |
| **C49** Persistent multi-agent workspaces · R2.C · Review 75 · D013 71 · A069 · P106 / P473 | Separate the last post seen from the last reply made in a shared workspace. | Track what each participant actually read separately from the last post they authored. |
| **C53** Proactive task automation · R1.B · Review 79 · D013 75 · A070 · P110 / P477 | Separate a suggested workflow from an eligible execution of a particular occurrence. | Let authorised local work finish even when a later external step is blocked. Preserve the point where authority changes. |
| **P01** Council of Models · R2.C · Review 72 · D013 68 · A071 · P103 / P470 | Describe the four selectable consultation patterns and their separate stop conditions. Keep live Council held. | Keep Council analysis documentary under H03. Distinct views can inform a decision without creating a vote to act. |
| **P03** External communication and scheduling integrations · R7.C · Review 84 · D013 80 · A072 · P115 / P482 | Treat selecting a service, preparing a draft and performing an external effect as separate choices. | Separate preparation, approval, submission, delivery and final commitment by recipient and account. |
| **P04** Website/system recreation and reverse engineering · R6.C · Review 85 · D013 81 · A073 · P116 / P483 | Keep original reconstruction proposals tied to a concrete permitted use and observable outcomes. | Compare permitted behaviour against an agreed migration objective. Similar appearance cannot establish equivalent operation. |



### W11 Compare methods using repeatable observations

**Combine** — Reuse declared conditions, inputs, expected observations and uncertainty for model suitability, calibration and passive event records.

**When to extend · P499** — Admit a comparison only when a recommendation could change. Stop at a justified decision or a clear limit on the claim.

**Acceptance target** — A changed input is visible before anyone treats two results as equivalent.

**Limit** — A comparison can inform a recommendation. It cannot silently change model, policy or capture scope.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C50** Performance and suitability learning · R3.C · Review 76 · D013 72 · A074 · P107 / P474 | Compare suitability only across comparable tasks with failure causes preserved. | Distinguish quality from eligibility, route failure and cost. Recommend changes only under comparable evidence. |
| **C58** Reproducible experimentation, calibration and independent evaluation · R3.C · Review 86 · D013 82 · A075 · P117 / P484 | Specify the comparison set, difference that matters and independent repeatability before measuring. | Separate evaluation material from development evidence and define the comparison before seeing the result. |
| **C59** Neutral observation and event-stream ingestion (EYE-style) · R3.C · Review 87 · D013 83 · A076 · P118 / P485 | Keep event identity, source time, arrival time and later correction separate. | Separate observation from action. Later arrivals can change an account of events without generating new work. |



### W12 Carry a device observation into engineering work

**Combine** — Separate identification, measurement and analysis from actions that change equipment. Share a single record of units, time and source.

**When to extend · P500** — Deliver the useful reading and its limitations independently. Keep operating actions conditional on target-specific permission and feedback.

**Acceptance target** — An old reading is identifiable and cannot be mistaken for a fresh measurement or an instruction.

**Limit** — Physical operations and device-specific safeguards remain separately governed.

| Subject and references | Existing proposal to examine | Responsibility and design choice |
| --- | --- | --- |
| **C27** Microcontroller and firmware workflows · R9.A · Review 48 · D013 44 · A077 · P079 / P446 | Distinguish a build artifact from permission to deploy to a verified board. | Match the target profile independently of a successful preparation. A prepared artefact carries no authority for deployment. |
| **C28** Device connectivity and discovery · R9.A · Review 49 · D013 45 · A078 · P080 / P447 | Treat an address as a locator, with separately verified device identity. | Treat the address as a way to locate a device, separate from proof of identity and permission. |
| **C29** Sensors and telemetry · R9.B · Review 50 · D013 46 · A079 · P081 / P448 | Carry units, quality, observation time and freshness with each measurement. | Keep value, quality and freshness separate so an absent observation cannot become a valid zero. |
| **C30** Actuators and environmental control · R9.C · Review 51 · D013 47 · A080 · P082 / P449 | Specify manual override and feedback independently of command acknowledgement. | Keep human override independent of queued intent. Receipt of a command cannot establish the physical state. |
| **C31** Device monitoring and automation · R9.B · Review 52 · D013 48 · A081 · P083 / P450 | Give each meaningful occurrence a stable reference and define when observations become unreliable. | Separate repeated samples from a distinct event. A missing sensor interrupts dependent reasoning. |
| **C61** Electronics design, instrumentation and test workflows · R9.C · Review 89 · D013 85 · A082 · P120 / P487 | Carry units, component identity, operating range, calibration and uncertainty through design review. | Compare engineering calculations with the authoritative specification and measurement limits. Preserve conflicting identification. |



## Design reconciliation

Design considers the dependencies together. The 37 batches in 20 Batches organise evidence. The 14 research groups below lead to intended decisions. Delivery follows the 12 outcomes. Preserve these three views without assuming a one-to-one relationship to components, releases or teams.

| Group | Research batches | Delivery groups reached | Decision the evidence informs |
| --- | --- | --- | --- |
| F1 Authority, context and profiles | F1.A, F1.B | W01, W02, W03 | Authority and context decisions across all affected groups. |
| F2 Task outcome and evidence | F2.A, F2.B | W03, W01 | Whole-objective verification and the return to the original requester. |
| F3 Capacity, resilience and restoration | F3.A, F3.B | W02 | Operating limits, workload comparisons and recovery criteria. |
| F4 Readiness, catalogue and exchange | F4.A, F4.B | W02, W03 | Readiness, capability descriptions and handover constraints. |
| R1 Coordination, dispatch and recurring work | R1.A, R1.B | W03, W10, W06 | Coordination and scheduled-work decisions. |
| R2 Reasoning, providers and delegation | R2.A, R2.B, R2.C | W04, W03, W10 | Use of local, external and specialist assistance. |
| R3 Knowledge, learning and evidence | R3.A, R3.B, R3.C | W04, W01, W05, W11 | Information retention, correction and evidence-based recommendations. |
| R4 Skills, repair and reusable workflows | R4.A, R4.B, R4.C | W07, W01 | Skill lifecycle and reusable workflow decisions. |
| R5 Conversation, perception and workspace | R5.A, R5.B, R5.C | W09, W01, W02 | Interaction, clear status and handback of control. |
| R6 Applications and integration | R6.A, R6.B, R6.C | W06, W10, W05, W03, W02 | Platform and application integration decisions. |
| R7 Documents, location and communications | R7.A, R7.B, R7.C | W05, W10 | Document, mapping and communication decisions. |
| R8 Creative production and recordings | R8.A, R8.B, R8.C | W08 | Creative work, recordings, review and export. |
| R9 Devices, measurements and physical control | R9.A, R9.B, R9.C | W12 | Device, measurement and physical-control requirements. |
| R10 Native Android and cross-device continuity | R10.A, R10.B, R10.C | W04, W06 | Native client continuity and platform-specific evidence. |

All 13 foundation records connect through dependency paths. Each of the other 69 subjects refers directly to at least one foundation. Reconcile shared identity, authority, result, evidence, capacity and recovery questions together. A dependency that affects only eventual integration should not prevent earlier independent investigation. Preserve the nine reciprocal foundation questions and the 19 additional coordination references from 18 subjects in Facet 5C.



## Boundaries

**Pilot scope.** Research issue 01, Evidence.md, reports a separate independent disposition and Windows closeout for build007 on its normal path. Credit only the app-reported observation under those conditions. Keep G2 distinct. Neither establishes hardware attestation, an energy result, general tablet offload suitability or ordinary chat acceptance. The P02 condition stands.

| Pass and current status | Design limit | Blueprint limit | Acceptance limit |
| --- | --- | --- | --- |
| A298 · P02 · P104 / P471 · Conditional under D06 and G24 | Keep ordinary PC work independent of optional tablet modalities and offload. Bound the G2 observation to its original workload. | No general device, acceleration or stream requirement enters the initial build. Any later proposal names workload, permission, device, heat, accuracy, lifecycle and removal path. | Separate approval and matching evidence are required for each extension. Removing the tablet must leave independent PC work intact. EX09 cannot activate P02. |
| A299 · X01 · P085 / P452 · Excluded under the recorded mobile comparison boundary | Keep the excluded interaction from the Brahma material outside native Android work. | No adapter, command, test dependency or delivery assignment arises from a similarity to C44–C46. | A native conversation result cannot qualify the excluded interaction. Only an explicit change to that exclusion reopens it. |
| A300 · X02 · P086 / P453 · Excluded from the selected skill types | Keep demonstration-derived acquisition outside C05–C07. Classify supported hybrids using the five selected behaviours. | Do not create a sixth category, import route or execution path from a demonstration. | A recognised or demonstrated action confers no qualification. Reopen only if the owner changes the selection. |

**Keep the boundary precise.** These planning implications preserve separately scoped work without converting a condition or exclusion into a delivery assignment.

| ID | Scope of the boundary | Effect on dependent work |
|---|---|---|
| P02 | P104 · Keep optional modality and offload decisions workload-specific. Leave the ordinary PC conversation independent of them. | P471 · Keep ordinary PC operation independent. Report the actual path used for each future qualified workload. |
| X01 | P085 · Exclude only the referenced imported control proposal. Assess native Android and device measurement under their own records. | P452 · Keep the excluded import out of adoption. Preserve independently scoped messaging and measurement capabilities. |
| X02 | P086 · Keep demonstration-only learning out. Preserve approved recipe authoring from explicit definitions. | P453 · Retain the original recording purpose. Do not infer approval for demonstration-derived skills. |



### What crosses each handover

These transfers are in 09 Dependencies rows 40–47. A transfer describes a responsibility. It does not establish that a person has received or accepted the work.

| Transfer | From and to | Required evidence | If missing |
| --- | --- | --- | --- |
| T35 · Decision brief | F05F-003 → F06-001 | Engineering can name its choice and what could invalidate it. | Ask for the missing decision input, leaving unrelated design work available. |
| T36 · Scope of reuse | F05F-004 → F06-002 | Each finding has a named consumer and a workload. | Retain unsupported applications as options. |
| T37 · Chosen responsibilities | F06-002 → F07-001 | Every effect has one decision owner and a defined observation. | Resolve competing writers before detailing the interface. |
| T38 · Failure policy | F06-003 → F07-002 | The blueprint covers timeout, duplicate, change and restart. | Add the missing transition before relying on the design. |
| T39 · Verifiable sequence | F07-002 → F08-001 | Inputs, versions, expected results and evidence paths are explicit. | Return a design assumption that an implementer would otherwise have to invent. |
| T40 · Acceptance standard | F07-003 → F08-002 | Every mandatory output, exclusion and rollback condition can be judged. | Leave missing evidence open instead of lowering the standard. |
| T41 · Observed use | F08-002 → F05F-005 | The actual decision and implementation can be traced to the consumed research. | Narrow the historical claim if the authorised use changed. |
| T42 · Change signal | F08-003 → F02-017 | Only affected assumptions re-enter discovery. | Preserve unaffected findings and the existing usable release. |

Earlier gaps return to their source. Restore missing primary context in the preliminary work. Change the question in Facet 3, correct the division or capacity in Facet 4, trace a disputed finding through 5E and correct an incomplete transfer through 5F. A faulty design belongs in 6, an ambiguous instruction in 7 and a build discrepancy in 8. Recheck only the uses that can change. Keep an explicit reason for preserving each unaffected result.



## Planning quality review

**Scope of the earlier review.** The following source checks describe working edition 1 and retain its earlier edition references. They are historical statements about the three papers. The 21 quality questions apply to later authorised work. The current revision uses Edition 6 for reconciliation. Neither document review establishes product behaviour.

| Check made | Result | Consequence |
| --- | --- | --- |
| Sources and versions | The earlier authors matched the Windows copy to its SHA-256. D049, D013, D005 and the six 5A–5F chapters matched the edition 5 source register. | Use the original source or exact register entry when a later change could affect a claim. |
| Planning sources | 85 identities and original criterion texts agree between the Windows index, D049 and D013 after text normalisation. Edition 5 row references and linked checks, case lists and holds agree with the Facet 5 register. | A review row and an inventory row identify different positions. Find the same requirement by its ID. |
| Delivery and research | 82 primary IDs appear once across W01–W12 and once across 37 proposed research batches in 14 groups. Three boundary entries remain separate. | The mapping covers the supplied scope. It does not measure product completion. |
| Original case links | 103 direct links and 59 links by criterion overlap in 36 pairs. Their union is 126 record-to-case links covering 34 original cases. | Preserve each route. A shared link does not create a second observation. |
| Missing links | 64 of 85 entries have no direct case link. Across both columns 57 remain without a link. Three are boundaries, leaving 54 of the 82 research subjects. | Use the criterion and supporting checks. Require an additional observation only for the missing part of a promise. |
| Control coverage | 107 linked supporting checks plus RG01, RG03, RG17 and RG19 at programme level give 111. Retain 21 task controls and 26 unranked options. | RG01 protects scope, RG03 the research boundary, RG17 historical exclusions and RG19 governing technical evidence. An idea is not a commitment. |
| Workbook status | Edition 5 recorded 32 open items, 21 reviewed and three proposed. Edition 6 classifies 24 entries as Reviewed, including Facets 6–8 in rows 27–29. It classifies the other 32 by current disposition. The value in 00 Start E7 is six. | The six Evidence items in 18 Review are G02, G19, G20, G21, G24 and G26. Use the one that can change the current judgement. These are technical evidence questions. |



### Where the 300 planning passes appear

The ranges below refer to A001–A300 in the authored engineering papers. They are separate from P001–P500. A298–A300 appear in all three papers and count once each. Worksheet 39 gives the original source lines. Extraction, sorting, formatting and document checks are separate from these judgements. No application run follows from the count.

| Pass range | Location | Contribution |
| --- | --- | --- |
| 001–082 | Facet 6 subjects | For each proposed choice, identify a responsibility or limit that follows from the intended outcome. |
| 083–164 | Facet 7 subjects | Revisit each premise for the state, input, interface or outcome a second engineer would need. |
| 165–246 | Facet 8 subjects | Reconsider each criterion against the corresponding contrary case in 19 Requirements G. Specify a distinguishing observation. |
| 247–283 | Facet 7 research batch connections | Trace the consequence across each research batch and its receiving outcomes. |
| 284–297 | Facet 8 combined decisions | Challenge each group against a failure that can cross individual responsibilities. |
| 298–300 | All three boundary tables | Check the conditional item and the two exclusions through design, blueprint and acceptance. |

**Continuation.** Use the currently authorised outcome. If no priority has been chosen, EX01 remains a reversible paper example. Identify which missing measurement or unresolved controlling record could actually change the decision. Reuse resolved work and continue independent tasks. No new distribution, build, activation or release follows automatically.



## Source record

Source numbers are local to each register. Master S40–S54 map to MS40–MS54 in the inventory. Keep the inventory’s own S40–S54 separate. In particular, use MS53 and MS54 for the historical Android attribution.

**Current and historical sources.** Use the four files in the Edition 6 folder for this revision. They are JARVIS-Plan.md, Engineering-guide.md, JARVIS-Development-Programme.json and JARVIS-Review.xlsx. Read the originating source for exact criteria and wording. The path, filenames and hashes below identify the copies reported by the earlier authors. The Edition 5 workbook listed here is historical and has different statuses and row locations.

`C:/Users/outsi/Documents/Jarvis/JARVIS Development Programme/04 Review Outputs/JARVIS-Plan.html`

| Exact copy | Material used | SHA-256 |
| --- | --- | --- |
| JARVIS-Plan.html | Windows review index, recommendations, 16 historical headings, 85 requirement entries, 37 research batches and 26 unranked options. | `24a8cfcc9e2e30c66bbdfaf2dd4fc60ba188afe2fd9a0a5ab2b056168c581249` |
| JARVIS-Review.xlsx | Edition 5 review workbook, especially 00 Start, 06–13, 16–24. Delivery grouping, proposed decisions, open review states, identity and scope. | `481331f304556dbd775d688509bfc0b3cd60a6e419e0ada6ed7a3b35dc9231f6` |
| JARVIS-Development-Plan-Consolidated-v4-2026-12-16.md | D049, edition 4. Priorities, owner questionnaire, decision record, tablet evidence, design through continued use and the applied and verification rows. | `4894393c5a7bd375ba9b5263a2f56cfccaf4f4ce7b2afb13c4ed6d2fd6502985` |
| JARVIS_Functionality_Inventory_v0.3.7(1).xlsx | D013, v0.3.7. Requirement identity, Programme and holds, Verification map, Supporting checks, Task controls, Acceptance cases and original boundaries. | `58f5f9e0a2eeb36a87b24c313fd44c5450cb6094f954d51faaaded59577b4df4` |
| JARVIS_Facet_5_Research_Execution_and_Evidence_Review.md | D005, Facet 5 working edition 1. Reviewed-use handover, status distinctions and correction routes. | `f25666aa37cccbe41118301e8e655c37e20361e4da282ff08d294e89e83dd3a9` |
| JARVIS_Facet_5_Research_Pack.zip | Facet 5 companion. Structured research cross-reference and source versions. The combined paper and six chapters match the corresponding edition 5 register entries. | `45fd65379510a3b9b8f1615ec9ca4f523a9098cb5d1aebe098468b77e1827f97` |

The source register identifies the supplied consolidated Markdown as D049 by its SHA-256. It also identifies D005 and D013. Verify a changed revision by its contents before transferring any conclusion. The papers rely on the planning records for historical observations. They do not independently establish the current software, availability of a host, a release grant or completion of practical checks.