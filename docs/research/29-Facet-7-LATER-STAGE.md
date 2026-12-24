# Facet 7 (later stage; context only)

> LATER STAGE. Guides design/blueprint/acceptance AFTER the research is compiled. Never a research answer.



---

## SOURCE FILE: JARVIS_Facet_7_Engineering_Blueprint_and_Verification_E6R2.md



# JARVIS · Facet 7 — Engineering Blueprint and Verification Plan

**Edition 6 · research revision 2**  |  16 December 2026  |  Development documentation

Based on D055 · `JARVIS_Facet_7_Engineering_Blueprint_and_Verification_Plan.md`. Section anchors retain the Edition 6 references F07-001–F07-034. Original line citations refer to the archived source. Existing decisions and operational holds, including 27B, remain in force.

**Planning guidance** · Revises the first working edition. Evidence of a decision, a delivered effect and authority to release remain distinct.

Specify what another engineer needs to reproduce the intended result, detect a plausible wrong answer and recover without repeating an effect. Use one operation definition across eligible controls. Keep a direct local action short. Add state only for an actual dependency, retained result, remote return or consequential step.

**How to use this paper.** Take the first unresolved decision in the current authorised job. Use the two-file quotation to compare alternatives when it helps. It carries no priority over an actual selected outcome. Reuse existing evidence at its recorded version. Continue unrelated work through a local gap. The receiving lead resolves ordinary technical questions and reports the integrated result.

The original continuation decisions retain their F identifiers even where the numbers appear out of order. The 500 P references index focused planning judgements. The A references index the 300 separately authored entries in Facets 6–8. The source editions remain available for comparison. A revised instruction keeps its original entry number. No count represents software tests.

[Read Facet 7](#facet-7) · [Identity and authority](#authority) · [Find an outcome](#subjects) · [Quotation fixture](#quotation) · [Batch connections](#research-batch-connections) · [Scope and handovers](#boundaries) · [Quality review](#planning-quality-review) · [Sources](#source-record)



## Facet 7



### Engineering Blueprint and Verification Plan

**Decision sought.** Give a second engineer enough information to implement the same agreed outcome and a reviewer enough information to reject a plausible but wrong result. The blueprint translates a settled design. It cannot settle an unanswered design or owner choice by implication.

**Input** — The accepted part of the design record, exact requirements, operating conditions, authority limits, last supported reader and applicable evidence.
**Output** — Coordinated instructions for each affected team, shared definitions, integration order, verification criteria and a route to correct ambiguity. The definitions below are planning proposals for that work.



### 7.1 Describe one meaningful operation · F07-001

**State the shortest complete path.** For an existing local result, resolve the permitted reference, open it in its original scope and display it. A question about an action uses inert help. A new submission, fresh search, insertion, retry or release changes a different state and requires its own applicable authority. The fields below form a reusable vocabulary. An ordinary turn can use the existing conversation record without a separate task.

Write the operation in the owner's terms before deciding how it is invoked. Assign one stable identity and revision. Use the same definition to describe eligible controls, contextual help, conversation and a proposed command interface. Preserve interactive terminal work as a separate C19 capability with its own target and session. A catalogue is never a grant for arbitrary commands.

| Required part | What an implementer must be able to determine |
|---|---|
| Purpose and identity | Intended effect, stable name, aliases, adjacent operations, definition version and compatible revisions. Reject ambiguous aliases. |
| Inputs | Required and optional fields, types, unit, valid values, defaults, selected object, revision, missing values and ambiguity handling. Resolve dynamic options in the current scope. |
| Readiness | Dependency and capability checks, freshness, supported platform, data classification and reason for any restriction. Help and preview must remain inert. |
| Authority | Actor, account, audience, exact effect, permitted data, destination, cost, time, expiry, revocation and remaining uses. Name the last check before the effect. |
| Execution | Preconditions, responsible writer, ordered transitions, effect boundary, checkpoint, late or duplicate return policy, available stop and proof of cancellation. |
| Return | Result type and revision, original request and destination, coverage, exceptions, observations, evidence of effects, unresolved obligations and retention. |
| Recovery and compatibility | Reconciliation lookup, permitted number or budget of checks, escalation trigger, old-reader behaviour, version negotiation, migration and reversal limits. |

**Measure outcomes in a declared environment.** Count distinct eligible outcomes reached by at least one permitted route divided by all outcomes eligible under the stated version, platform, account, permissions and supported conditions. Report discovery, correct execution and reopening independently, each with its own numerator and denominator. A second button for the same result adds no outcome. If none are eligible report “undefined, 0 eligible”. Show the actual counts and the reason for every exclusion.

**Keep failures visible.** Classify a route as direct, guided, human-only, held, technically unavailable, missing or inapplicable. State the reason, observation date and what could change it. A route promised in the declared environment that is missing or broken remains an unmet eligible outcome. A policy exclusion is explicit. Finding help about a held route can establish discoverability while execution stays held. Keep local view gestures separate from effects. A map of the wider catalogue can wait for a coverage claim.

**Compatibility rule.** An older client missing a required target, consent or effect field must refuse that operation and explain the incompatibility. Permit omission of an optional field only when its documented default preserves meaning. Retain a reader for historical records. An unknown effect state cannot be interpreted as success. A renamed provider or replacement account needs its own current identity check.



### Proposed identity fields for the shared contract

These logical fields make F06-002 verifiable across clients. Names and wire formats remain design choices. Opaque references must resolve within the permitted scope. An unresolved reference never defaults to the active object.

| Field and logical type | Binding rule | On conflict |
|---|---|---|
| Owner, actor, profile and service account · scoped references | Keep the actual actor distinct from the displayed assistant and the account performing any effect. | Re-evaluate authority for the actual actor. Never copy permission by display name. |
| Project or task · optional typed references. Conversation and turn · original references for a reply | Preserve explicit absence. Require the stable project and task pair only for an addressed task operation such as editing an existing task. A request for a quote need not create either object. | If a required target is missing, explain the missing reference. Hold an unmatched return out of display. Never substitute the active view. |
| Source ID, immutable revision, query mode, input position, per-file match ordinal and native line | Count matching lines from one for this example. Preserve input order independently of visual order. Retain only the permitted text or a reference that can resolve it. | A new search records a new comparison. Keep the previous citation unchanged. An unavailable source cannot be treated as a successful empty search. |
| Operation and definition revision · stable pair, request ID and attempt ID · distinct references | Equivalent returns use the same binding. A new authorised request gets its own identity. | Reused identity with a changed payload is a conflict. Reconcile before continuing. |
| Result ID and revision · stable pair, receipt · optional evidence reference | A view may read a committed result after a current permission check. A missing receipt cannot prove an effect. | Retain contradictory evidence. Withhold a disputed success claim. |
| Draft ID and expected editor revision · local reference and version | Insert only at the intended selection when the revision still matches. Keep the insertion identity with the edit so recovery can distinguish applied from pending. Sending is separate. | On a competing edit preserve the newer text, selection and focus. Offer insertion at the current cursor. If the original edit may already have applied, reconcile before acting. |



### 7.2 State, receipt and failure contracts · F07-002

**Separate origin, visibility and effect.** An accepted request keeps its original target across a view switch. Before showing the return, verify the present viewer. A result can be committed, currently hidden and still correctly attributed. A request ID relates its attempts. A returned receipt can resolve an outstanding attempt. Reusing that identity with changed content is a conflict. Do not automatically repeat an operation whose outcome is uncertain. An unavailable responder never silently triggers paid or unapproved substitution.

Use a consistent meaning across every surface. Keep submission status, the actual effect, delivery, what the user saw and any stop request independently observable. A single status label cannot represent all five.

| Transition | Who records what | Rule at interruption or disagreement |
|---|---|---|
| Edit or prepare | The editor holds the draft and original selection. Preparation may create a reviewable local proposal. | No send, effect or new attempt. A reply arriving now cannot overwrite the draft. |
| Submit or reject | Validate the resolved intent and current authority. Bind the request to the original conversation and applicable project, revision and recipient. | Reject a changed target before any effect. Retain the editable proposal. A proven refusal differs from uncertain dispatch. |
| Admit or wait | Record the proposed attempt, capacity, permission reservation where relevant and point of need. | At resumption recheck prerequisites, available allowance and current authority. A queue position confers no lasting grant. |
| Dispatch or start | Record the identity and last safe transition before an irreversible step. Distinguish local processing from an external effect. | If interruption prevents determining whether submission occurred, mark unknown. Never start a replacement just because a reply is late. |
| Stop requested | Record the request and observed progress separately. Prevent further dependent steps where possible. | Confirm cancellation only on reliable evidence. Record any earlier completed effect separately. A late result remains attributable. |
| Receive and validate | Match sender, request, attempt, target, version and promised items. Preserve the actual observation and its receipt. | Admit equivalent duplicates once. Keep conflicts or mismatched receipts apart for review. A receipt may establish delivery without proving quality. |
| Commit and display | Commit one authoritative result reference and outstanding items before treating the view as current. The view reads only permitted content. | After a failure between commit and display, reopen by reference. A different active tab receives nothing. |
| Reconcile or close | Compare the result with each promised effect. Persist checks consumed and any outstanding uncertainty. | A matching late receipt may narrow the uncertainty. Keep confirmed, known failed, partial and unknown outcomes distinct. Escalate within G10 and Q13. |
| Open or repeat | Opening retrieves an eligible recorded revision. A deliberate repeat identifies the changed inputs and creates a distinguishable request. | A read cannot dispatch work. Preserve unresolved effects and prohibit automatic repeats. Historic no-replay decisions remain absolute within scope. |

**Competing final permissions.** When two requests seek the last permitted use, establish a single valid reservation. Recheck revocation, scope and expiry before the consequence. Account for a possible effect until reconciled. Restore an unused allowance only on adequate evidence that the effect never occurred and the applicable rule permits release. A withdrawn grant cannot be revived through recovery.

**One interface, two accountable ends.** The producing side states who committed which version, when and with what evidence. The receiving side states how it matched identity, authorised display, resolved duplicates and handled an unknown version. The blueprint names the person responsible for a mismatch. An acknowledgement and evidence of subsequent use are separate records.

> **T39 to F08-001**  ·  Verifiable sequence. Inputs, versions, expected results and evidence paths are explicit. Return a design assumption that an implementer would otherwise have to invent.



## Quotation



### 7.3 A precise reference for W01, W02 and W03

**Codex research issue 01 · 16 December 2026.** Use the example below as a reference case. Its clean inputs cannot distinguish the reported case-sensitive fixed-string file route from the ranked project index. In First-decision.md §§1–2 the file route can shorten long lines and cap the visible matches. The project index can split one native line into multiple chunks or split a term across a boundary. Filtering only returned chunks cannot recover omitted inputs.

**Discriminating example.** With “cobaltblue”, “COBALT”, “cobalt alpha”, “cobalt beta” on four successive lines, the requested lowercase whole-word rule selects lines 3 and 4. The reported literal route selects 1, 3 and 4. The token route returns 2, 3 and 4. Taking the second displayed row gives the wrong line on both. Verify each qualifying native line once, in source order, before selecting the ordinal. State partial coverage if the complete occurrence cannot be established. Do not describe identical text in independent files as proof that someone moved it.

**Exact occurrence.** In the LF-normalised synthetic text from Occurrence.json the zero-based character span is [41, 52) in A v1 and [53, 64) in A v2. Both exclude the terminator. The two selected spans hash alike while the source hashes differ. Keep the original bytes’ digest, decoding and newline rules, character coordinates and selection identity distinct. The same span digest cannot establish the same source revision.

**Editor contract.** Bind the actual comparison side, selected occurrence, destination editor, expected and resulting draft revisions and applied or pending status. Treat independent typed words as author text. A later edit to a quoted span removes its verbatim status. A deletion is final unless the user deliberately inserts again. If only the pin committed, report that the quote remains uninserted. On restore, recheck current access before rendering any derived text. A reference-only restriction must also cover ordinary draft persistence. When authority or evidence is insufficient, leave the exact recovery claim open. For the reviewed project route, allow no new persistent plain-text quotation. Verify both reference and association before relying on a protected edit. Bind its insertion identity, exact editor position and current revision. Cover inactive drafts and recheck before any protected label. An uncertain commit remains unknown. Never repair by inserting during a read.

Research issue 01 is a subsequent Codex return in the shared 05 Research Programme folder. The cited observations are reported evidence. They have not been independently repeated for this revision.

The earlier plan proposed EX01 as a comparison. The Windows HTML adds questions about located material. D049 compares two public drafts to distinguish changed words from a moved line. Preserve those uses separately. The reproducible Edition 6 selection below uses D055 lines 73–97 plus the nonmatching heading from the batch brief. It leaves the actual priority under Q75 open where an authorised job has already been chosen.

> “Find cobalt in these two files. Compare the results and put the second match from the first file into my reply.”

**Search rule.** Use invented public files A and B in that input order. Count native lines from one. Search for the exact lowercase whole word “cobalt” and count one hit per matching line, in source order within that file. “cobaltblue” is a useful separate discriminator if a control offers substring search. The primary inputs alone cannot distinguish these modes. For this example the selected quotation is the complete matching line. The em dash indicates no such line.

| Line | A v1 · first input | B v1 · second input | A v2 · after edit |
|---|---|---|---|
| 1 | Project note | cobalt alpha | New heading |
| 2 | cobalt alpha | Review note | Project note |
| 3 | Second section | cobalt gamma | cobalt alpha |
| 4 | cobalt beta | — | Second section |
| 5 | — | — | cobalt beta |

| Intended operation | Proposed contract and exact expected observation | Disqualifying result |
|---|---|---|
| Search | A has two matches at lines 2 and 4. B has two at lines 1 and 3. Keep file order, native coordinates and per-file ordinal independent of display order. | Combined sorting changes the identity of the second match in A. |
| Compare | One shared line, cobalt alpha, at A2 and B1. A-only text is cobalt beta at A4. B-only text is cobalt gamma at B3. | The changed location is reported as changed wording, or the two distinct lines are conflated. |
| Select and pin | Display B first. Select A v1 match 2, native line 4, by original input and revision. Save one pin in the original conversation with its comparison, selection and attribution. | Selecting by display order yields B line 3 and “cobalt gamma”. A changed tab must never redirect the pin. |
| Draft | Begin with an empty, unchanged target revision. Insert exactly **cobalt beta** once. Display A v1, line 4, match 2 alongside the text. Keep the draft unsent. | The body contains attribution, a second insertion, a different line or an unintended send. |
| Reopen | Add “New heading” above A, switch conversations, return to the origin and read the same saved pin twice. Keep A v1 line 4, the quote and one pin. State that A changed when known. If freshness cannot be checked, say so. Include normal close and reopen, a stable original editor revision and no new comparison, pin or job. | The current A v2 line 4 is “Second section”. The older example with “Draft” is a separate fixture. A new search, insertion, duplicate, model call or send defeats the read claim. |
| Explicit new search | Only a deliberate request may produce a separate A v2 result. The corresponding line is now 5. A v1 stays identifiable. | An earlier quotation silently acquires the new revision. |
| Access loss | Revoke the viewer's access. Reopening prevents restricted content from appearing in the result, draft preview, thumbnails or help. Preserve only permitted evidence. | A cached excerpt bypasses the new permission check. |
| Coverage loss | A readable file with no matching lines reports zero. For unreadable B keep A’s known matches, mark the comparison incomplete and leave the draft unchanged. If A has no second match, preserve the draft and state why. | A failed read is treated as a zero, the wrong file supplies the missing passage, or a partial result is called a complete comparison. |

**Counter boundary.** Take the initial snapshot after the single intended insertion and pin. Capture the same counters after each read and compare the final values with that snapshot. Across both reads require zero new searches, insertions, duplicate results, model calls and sends. One saved pin and one insertion remain. In the initial deterministic comparison no model or outgoing message is needed. A later explicit refresh or question is a new operation outside the two-read measurement. A missing observation leaves its specific absence claim unverified. A screen image cannot establish that a hidden call never occurred.

**Conditional branches.** Start each branch from the relevant known state. Do not use a withdrawn permission to explain a missing result after interruption.

| Condition | Required behaviour | Decisive evidence |
|---|---|---|
| Editor revision advanced before insertion | Leave text, caret and focus intact. Offer the pending quote. No silent edit or send. | Compare the new revision before and after arrival. Confirm that the quote remains available only if permitted. |
| Commit completed before the view failed | Recover the committed comparison by the same result identity. Inspect the edit receipt separately. | The same pin and origin return once. An applied insertion does not repeat. An uncertain edit is reconciled. |
| Viewer or permission changed | Re-evaluate every surface before display. Preserve only permitted history and independent drafting. | No restricted excerpt in the result, draft preview, snippet, thumbnail or help. No retargeting. |
| Optional search service unavailable | Read a permitted saved version where available. Explain any limitation on refresh. | Local access to the permitted quotation does not require a new search or provider. |
| Retention disallowed | Explain which reference can be retained and how far reopening works before promising durable text. Without a permitted editor association, keep the eligible pin and selection outside saved text. | No hidden full copy, stale attribution or substitute source. |

**Completion message when demonstrated.** “Comparison pinned to this chat. Your unsent draft contains ‘cobalt beta’ from A v1, line 4. A has changed.” Omit the freshness statement when unknown and report the actual limitation. The target is zero routine owner prompts after the intended selection.



### 7.4 Define acceptance before the work starts · F07-003

**Evidence proportionate to the promise.** Indicate which existing observation already covers the proposed use. For a direct action the output and its source may suffice. For a joined action identify one shared example and the first condition that would disprove it. For a consequential step specify destination, current permission, evidence of the actual effect and a recovery route. An implementation can meet a narrow claim while a broader owner or release decision stays open.

For each promise supply exact starting revision, fixture, environment and conditions, preconditions, responsible producer, observable output, forbidden effects, permitted variation, evidence owner, review role and reopening trigger. Record the first failure that defeats the claim and the recovery observation that would permit reliance again.

| Measure | How to define the comparison | Treatment before an applicable target exists |
|---|---|---|
| Correct identity, count and content | Compare the ordered identifiers, native source revision, expected text and observed result count to the defined fixture. | Exact where specified. Wrong identity fails even if the wording is right. |
| Responsiveness and recovery | Measure entry to first editable draft, intent to first useful result, stop to observed cessation, restart to usable prior state and recoverable loss. | Establish the supported machine, workload, competing demand and approved limits first. Do not fabricate a tolerance. |
| Efficiency and user effort | Compare matched first use and repeat use. Retain elapsed time, peak resources, extra calls, manual transfers, explanations, forced prompts and corrections. | Show disagreement, missing data and meaningful trade-offs. A faster result that needs manual reconstruction fails the original promise. |
| External effect | Compare authorised request, actual attempts, effect evidence, receipt and visibility. Include evidence of absence for prohibited effects. | Silence in one view is insufficient. If the observation cannot establish absence, leave that part unverified. |
| Compatibility and reversal | Specify prior reader, representative state, conversion, recovery copy, removal route and comparison of old and new observations. | Keep the earlier path until it can recover the agreed work without duplication or hidden loss. |

> **T40 to F08-002**  ·  Acceptance standard. Every mandatory output, exclusion and rollback condition can be judged. Leave missing evidence open instead of lowering the standard.



### 7.5 Build sequence to put in the later blueprint

The order below follows the unproved dependency. Reuse established answers. A design that keeps every optional service out of startup is worth retaining only if required local results remain usable. Test a competing design on the same input and interruption. Record any added burden on the owner or the maintained system.

1. Identify the applicable design revision, working baseline, recovery point and representative inputs. Compare WS03 and WS04 with the whole required behaviour. If existing evidence covers it, stop. Otherwise isolate the first missing fact.
2. Settle the shared meaning of target, read-only request, original revision, visibility, result, draft and receipt. Compare the description with each participating client before implementing dependent paths.
3. Define one narrow route through the minimum workspace, deterministic search, selection, save and reopen. Document old-reader compatibility before introducing a new persisted field. Keep professional tools replaceable.
4. Specify the failure condition capable of defeating the intended use. Include a changed draft, access loss, partial input, interruption, duplicate return or unavailable dependency only where relevant to the claim. Identify the last safe point and authoritative reader.
5. Add alternate routes only where the agreed operation requires them. Keep required but missing routes visible. For a cross-client claim, use the existing W04 evidence to identify what remains unobserved before proposing any authorised work.
6. Plan remaining outcomes by actual demand and risk. Keep activation, migration and release decisions separate. Coordinate shared changes once and split where access, ownership or rollback conditions differ.



### 7.6 Blueprint quality control

Use the relevant checks at the point of decision. Link each judgement to the claim, revision, evidence, checker and remaining limit. A failed check holds its dependent use. A missing observation remains open. Record a reason for inapplicability.

| Check | Decision question | Evidence required | If unresolved |
| --- | --- | --- | --- |
| QC 7.1 | Can an independent reader recover the intended operation? | Inspect purpose, effects, version, typed input, defaults, target, result and unsupported routes. | Return a missing decision to Facet 6. Repair ambiguity in the instruction here. |
| QC 7.2 | Do eligible interfaces agree on consequences? | Compare literal input, scope, authority, cost, destination, return type and visible errors under the same conditions. | Retain intentional variations. Record each missing or unsafe route. |
| QC 7.3 | Can interruption be located precisely? | Mark the last safe point, possible effect, receipt, durable result, pending stop and reopening response. | Add the missing transition and block any automatic repeat of an uncertain effect. |
| QC 7.4 | Can a correct-looking wrong result be rejected? | Change source order, revision, conversation, account and permission separately. Check exact expected and forbidden effects. | Strengthen identity and evidence requirements where a wrong match would pass. |
| QC 7.5 | Are old and new versions compatible? | Define required fields, old-reader response, rollback point, scope change and evidence renewal. | Refuse incompatible effects and preserve reading of eligible historical results. |
| QC 7.6 | Can expected outcomes be judged before a build? | Check each promise for a fixture, target or open threshold, adverse case, evidence owner and independent or human review need. | Keep unmeasurable obligations open. Do not invent a passing tolerance. |
| QC 7.7 | Can receiving teams join their work? | Have both ends describe the same accepted and rejected return, integration order and ownership of errors. | Resolve any conflicting interpretation before dependent work is issued. |

**Return to Facet 8.** Supply the reviewed blueprint revision, applicable design references, compatible readers, platform responsibilities, inputs, all promised outputs, expected negative results, resource and recovery targets, unresolved decisions and exact evidence locations. Any implementer forced to invent a meaningful behaviour returns that point to the responsible stage before depending on it.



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

The Windows HTML and D049, edition 4, explain the older recommendations. Edition 5 supplied the nine continuation decisions, eight delivery steps and twelve outcome groups. Edition 6 includes the three authored engineering papers D054, D055 and D056 and reconciles the earlier plan with them. The current plan, engineering guide, programme data and review workbook are the planning basis here. Read original owner directions and applicable scoped evidence before relying on a consequential claim. A newer editorial recommendation cannot grant permission or qualify an earlier release.

Keep one working entry for the claim and link its evidence. Add the supported use, actual design disposition, resulting instruction, observed result, reviewer and later use as each becomes known. Keep different versions and conflicting observations identifiable. A proposed owner is a coordination function. No role is appointed here.

- **Current responsibilities.** Architecture Jarvis owns continuing research, allocations and the shared synthesis in coordination/outbound/JARVIS-E6R1-RESEARCH-CONTINUATION-003.md. The facet editor maintains these papers. GUI research owns R5.C and Android owns R10.A within their existing briefs. Windows supplies finite evidence and retains engineering and release. A contributor cannot independently accept their own work. Retain independent review where required and identify any conflict of authorship.
- **The coordinator** carries one complete outcome through eligible steps, reconciles contributions and resumes after interruption. Batch questions only when an unresolved owner choice materially changes the outcome, authority, expense or reversibility. Protect originals, resolve technical details with the responsible team and avoid routine owner-run checks.
- **The owner** retains material choices, actual grants and the judgement of whether the work meets the intended need. Existing authority applies within its exact limits. A research handover records knowledge. A planning paper confers no operating authority.



### Continuing limits

**Apply an established decision at the operation it affects.** The following index uses D013 Owner choices, separate from D013 Open gaps and D049's later questionnaire. It describes the planning consequence, with the original choice controlling. Resolve changed authority at the point of effect. An uncovered recurring action, a paid fallback or a repair cannot be authorised by an example here.

| Owner choices · topic | Edition 6 application |
|---|---|
| G05 · Model substitution | P001 · Bind substitution to the approved destination and purpose. Keep local reading available while that choice is open. |
| G06 · Drafting a skill | P002 · Require a documented missing ability on a real job before drafting. Reuse an existing draft if its scope fits. |
| G07 · First use of research skills | P003 · Match both the reviewed skill and the relevant dependencies. Return a new version to draft if its behaviour changed. |
| G08 · Repair authority | P004 · End the diagnostic result with a proposed change and a clear undo path. Separate repair from inspection. |
| G09 · External and recurring actions | P005 · Bind the actual recipient, content category and expiry to the permitted recurrence. Keep the draft if those no longer match. |
| G10 · Uncertain outcomes | P006 · Display uncertainty on the affected item immediately. Check the old attempt using read-only evidence. Keep unrelated work moving. |
| G11 · Memory and identity | P007 · Store the decision with the project. Make any broader preference an explicit separate choice. |
| G12 · Across applications | P008 · Carry the authorised objective across compatible apps. Recheck the actual target after takeover or a context change. |
| G13 · Conversation and vision | P009 · Answer from the permitted context. Keep the viewing state and Stop control visible and re-evaluate any changed audience. |
| G18 · File organisation | P010 · Show locations and proposed changes in one preview. Package only the selected files and leave originals intact. |
| Q01 · Ask before someone joins | P011 · Keep the existing view private until both admission and access scope are resolved. |
| Q02 · Choose what may be spoken aloud | P012 · Reassess the output at playback including queued speech. Offer a neutral indication if the route changed. |
| Q03 · Choose one device and allow an override | P013 · Choose the responding device separately from the request identity. Move presentation without dispatching again. |
| Q04 · Access levels | P014 · Check the current grant when reading a saved result and when committing a change. Remove access from stale views on withdrawal. |
| Q05 · Disagreement | P015 · Prioritise the strongest contradictory observation. Record which finding changes the recommendation and why. |
| Q06 · Initiative | P016 · Park unrelated leads in the final return if useful. No new investigation until the objective includes them. |
| Q07 · Competing work | P017 · Limit the work in progress by integration capacity and shared resources. Finish a usable item before adding another dependent one. |
| Q08 · Personality | P018 · Apply tone to presentation within the current audience. Preserve evidence, uncertainty and restrictions across styles. |
| Q09 · Exploration | P019 · Try alternatives inside the existing outcome and cost limits. Apply Q06 once the outcome itself changes. |
| Q10 · Voice | P020 · Let the configured session determine idle closure. Finish the admitted turn without reopening capture. |
| Q11 · Processing | P021 · Evaluate capture, retention, processing destination and onward sharing separately, reusing settled choices where applicable. |
| Q12 · Desktop | P022 · Resume automatically only with a clear handback and unchanged target. Preserve manual return when the state is ambiguous. |
| Q13 · Verification | P023 · Choose the cheapest authoritative observation first. Stop at confirmation or when another observation cannot change the decision. |
| Q14 · Memory | P024 · Track affected derivatives. Correct their current interpretation and respect archive and deletion scope. |
| Q15 · Missed work | P025 · Check the specific occurrence and continuing usefulness. Skip stale occurrences and reconcile uncertain ones. |
| Q16 · Documents | P026 · Verify the features the user relies on in the delivered format. Preserve an editable original and identify unsupported content. |
| Q17 · Interaction | P027 · Keep the active draft independent of incoming results. Preserve selection and focus through layout changes. |
| Q18 · Electronics | P028 · Keep proposals and readings usable independently of physical action. Reserve device changes for the relevant operating authority. |
| Q19 · Recovery | P029 · Preview missing items and prove a useful object can be reopened before switching away from the known-good version. |
| Q20 · Creative work | P030 · Treat editability and final playback or viewing as separate deliverables under one job. Name the missing part on partial return. |
| Q21 · Council | P031 · Keep the four preferences selectable in design. Preserve the chosen mode and actual contributors. Live Council stays held. |
| Q22 · Reproducible experiments and calibration | P032 · Use matched inputs and preserve contrary observations. Keep changes to default routing separate from comparisons. |
| Q23 · Read-only observation streams | P033 · Preserve event and arrival times plus gaps. Recompute derived conclusions without firing past actions. |
| Q24 · Cross-device diagnostics and recovery guidance | P034 · Show the evidence age per endpoint and the smallest safe discriminator before recommending any repair. |
| Q25 · Electronics design and instrumentation | P035 · Keep planned values, tolerances, observed readings and units distinct. Mark missing measurements explicitly. |
| Q26 · Visual workflow designer | P036 · Preview the changed inputs and branches. Resume at the first invalid step and keep confirmed external effects out of replay. |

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

**Acceptance target** — One saved pin in the originating conversation. Exactly “cobalt beta” once in the initially empty unsent draft. Separate attribution to A v1, line 4, match 2. Across both reads after the edit, zero new searches, insertions, duplicate results, model calls or sends.

**Limit** — This example covers a portion of seven subjects. A changed draft, withdrawn access or an interrupted display each require a different observation when claimed. The remaining criteria retain their own scope.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C25** Visual user interface · R5.C · Review 46 · D013 42 · A083 · P077 / P444 | Give the editor ownership of unsent text and the selected object. Reply arrival must never take that ownership. For the .42.68-r2 PC path, a captured outgoing request does not preserve typing while the busy handler disables the composer. Keep editing independent of Send eligibility. | Address the draft by editor, conversation and revision. Route an incoming reply to its turn. Preserve caret, selection and focus until explicit edit, discard or Send. Keep one active Send. Match late callbacks to the captured request and preserve the newer revision, caret, selection and focus across updates. Do not require a second queue. |
| **C33** Project and task management · R3.B · Review 56 · D013 52 · A084 · P087 / P454 | For an edit to an actual task, bind the stable project and task pair. For conversation or quotation, retain the conversation and applicable draft without creating a task. | For a task edit capture the target pair and expected revision at edit start. A conflicting revision offers comparison. A project switch leaves unfinished dependencies attached to their origin. |
| **C34** Project source intake and retrieval · R3.B · Review 57 · D013 53 · A085 · P088 / P455 | Use a permitted, retrievable saved revision first. Add a minimal excerpt only when needed and allowed. Equal content does not merge distinct sources. In the reviewed project scope, do not copy a new project quote into persistent draft text. | Record source identity, revision, query mode, coverage, native line and per-file ordinal. Distinguish zero matches from a skipped or unreadable source. For reference-based recovery require the full permitted historical occurrence, a valid association and a surviving editor change. |
| **C37** Workspace guidance and contextual control · R5.C · Review 60 · D013 56 · A086 · P091 / P458 | Use the same action descriptions for help and controls. A neighbouring operation cannot fill a missing route. | Resolve the stated purpose to a versioned action and prefill only permitted inputs. Opening help or a held action preserves the current draft and causes no effect. Apply separate eligibility to local View and question preparation. Distinguish selected context from insertion, refresh, question replacement and Send. |
| **C39** Reusable result working sets and named workflows · R4.C · Review 62 · D013 58 · A087 · P093 / P460 | Keep open, repeat with new inputs and compare as separate intentions. An old result is useful without its producing tool. Use the direct identity-checked viewer for eligible pinned results. Model availability and question size belong to question preparation. | Opening reads the chosen revision. Repeat creates a new result linked to its predecessor. Comparison carries both references and a side-specific selection. Resolve origin, pin, eligibility, revision and integrity before the full local view. Withhold absent or changed objects. Attach context only by a separate request. |
| **I08** Shared context and identity transport · F1.A · Review 13 · D013 9 · A088 · P044 / P411 | Pass the minimum permitted context for the operation. An assistant name cannot establish who acted or what it may read. | Bind the originating conversation, purpose, permitted context and actual responder. Carry the project, task and pending step only where applicable. Decline mismatched scope. Mark omitted context. |
| **I14** Artifact and evidence lifecycle · F2.B · Review 19 · D013 15 · A089 · P050 / P417 | Keep the saved object, its provenance and delivery evidence independently identifiable. Identical names do not establish equivalence. | Record each item’s source revision, relative destination, content fingerprint and preservation rule. Verify the reopened item against the manifest before claiming delivery. |



### W02 Open a useful workspace under partial failure

**Combine** — Use the same reopen to exercise discovery, dependency handling, resource admission and recoverable state. Consult the Atlas for missed operations.

**When to extend · P490** — Borrow readiness and failure containment in the same journey. Keep installer, migration and global performance work out unless the job demonstrably needs them.

**Acceptance target** — History and drafting remain usable when an optional component is missing. Readiness tells the truth.

**Limit** — An installation or migration remains a separate release decision. Do not activate held dependencies.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **I01** Startup and readiness · F4.A · Review 6 · D013 2 · A090 · P037 / P404 | Start only what is needed for safe access, history, drafting and local help. Defer optional checks that could obstruct those outcomes. Preserve all required release and authority checks. Distinguish trusted entry from authorised inspection and operation-specific readiness. | Report each prerequisite as current, absent, unknown or held. Offer independent operations when their own requirements are met. Distrusted primary state enters recovery. Show the first shared failure. Recovery must meet its own trust and reader requirements. A missing required member cannot be silently reclassified. |
| **I04** Common catalogue and extensibility · F4.B · Review 9 · D013 5 · A091 · P040 / P407 | Separate the catalogue description from present availability and permission. A recycled name must not revive a disabled route. | Resolve operation ID, definition revision and handler identity. Preserve retired entries for old results. Revalidate a saved reference at use time. |
| **I09** Resource and process lifecycle · F3.A · Review 14 · D013 10 · A092 · P045 / P412 | Account for competing demand by workload owner. Releasing one reservation must preserve unrelated work. | Declare peak and sustained demand, resource owner, waiting reason and release evidence. Recheck capacity before admitting the next item. Reserve against competing demand before admission. An estimate is insufficient. Preserve interaction and verify owner exit. |
| **I10** Configuration, credentials and profiles · F1.A · Review 15 · D013 11 · A093 · P046 / P413 | Resolve account identity independently of profile labels. Apply explicit precedence for each setting and fail closed on unresolved authority. | Record effective profile, account reference, source of the setting and revocation state. Exclude secret values from visible options, receipts and diagnostics. |
| **I13** Ordinary fault handling and resilience · F3.B · Review 18 · D013 14 · A094 · P049 / P416 | Contain optional failure at the responsible operation. Distinguish a refusal from losing contact after an effect could have occurred. | Track the last confirmed transition, scope of impact, safe remaining work and recovery route. For uncertain dispatch, permit only authorised reconciliation. Separate compatible read-only inspection from ordinary recovery that may change pending work. |
| **I15** Installation and dependencies · F4.A · Review 20 · D013 16 · A095 · P051 / P418 | Make compatibility visible before changing installation state. Keep a known usable version until the replacement is proven readable. Keep the matching reader and original data usable through refusal or reversal. | Specify package identity, required and optional prerequisites, unsupported versions, migration reader and reversible failure point. Assessment has no download effect. Separate prerequisites for trusted entry, authorised inspection and individual operations. Preserve the previous reader and its data until compatibility and reversal have both been demonstrated. |
| **I16** Diagnostics, backup and recovery · F3.B · Review 21 · D013 17 · A096 · P052 / P419 | Restore into isolation first. A database that opens may still lack the evidence needed to resume work. | Define a recovery copy, required references, unresolved effects, integrity comparison and criteria for switching readers. Preserve the untouched source. Verify logical state, physical identity, the prior reader and each external artefact before switching. Never renew permission by restoring. |
| **C36** Platform Atlas application intelligence · R6.B · Review 59 · D013 55 · A097 · P090 / P457 | Use Atlas to find missing operations after defining the owner outcome. A catalogue snapshot alone cannot prove current eligibility. | Link description, release, handler, prerequisites, last observation and local permission check. Keep help available when execution is blocked. |
| **C48** Model and system status / operational visualisation · R5.C · Review 71 · D013 67 · A098 · P102 / P469 | Separate choice from current operation. Showing a selected provider as live can lead to a wrong routing decision. | Carry configured, selected, eligible, running and last-observed values separately with source and time. Show uncertainty when the observation expires. Use selected for a choice and idle for no current job. A stronger live claim requires current evidence. Bind progress and outcome to the captured route, including after a switch. |



### W03 Reach one result through different controls

**Combine** — Implement only the common operations used by the first job. Coordinate UI, CLI and assistant descriptions around the same effect and owner.

**When to extend · P491** — Use one shared operation and one result owner. Compare the existing UI and command-facing route where available. Leave catalogue-wide rollout separate.

**Acceptance target** — A scoped request reaches the same result contract through eligible interfaces. Reopening produces no new effect.

**Limit** — No general command execution grant. A conversational turn need not create a task.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **I02** Unified task lifecycle · F2.A · Review 7 · D013 3 · A099 · P038 / P405 | Distinguish an objective, an attempt and a stop request. Withdrawal of intent alone cannot prove a stopped effect. | Preserve operation and attempt IDs, request revision, last confirmed state, cancellation request, outstanding checks and late receipts across restarts. |
| **I03** Dispatch and deterministic execution · R1.A · Review 8 · D013 4 · A100 · P039 / P406 | Let one defined operation own interpretation of literal text. Interface-specific parsing would make equivalent searches disagree. | Map each eligible surface to the same query bytes, literal or pattern mode, scope, version and result address. Reject unsupported semantics before work. Keep view, attachment, replacement, insertion and send distinguishable. A label shared by different effects is insufficient. |
| **I05** Component and workflow coordination · R1.A · Review 10 · D013 6 · A101 · P041 / P408 | Keep responsibility for the whole result with its parent. Counting completed workers cannot establish that every output exists. | List mandatory contributions, accepted revision per contribution, missing item and parent completion rule. Attach a late item without regenerating valid siblings. Leave incomplete parents partial and admit an outstanding matching attachment once. |
| **I06** Structured engagement protocol · F4.B · Review 11 · D013 7 · A102 · P042 / P409 | Determine the intended receiver’s actual input capability before preparing private material. | Bind objective, destination, permitted representations, size limits and return terms to the receiver revision. Surface unsupported content before transfer. |
| **I07** Technical return and continuation · R1.A · Review 12 · D013 8 · A103 · P043 / P410 | Verify each distinct promised result against its origin. A plausible summary can conceal a missing file. | Match expected item ID, producing attempt, revision, location, accessibility and unfinished obligation. Treat duplicate references as one item unless two copies were requested. Check each distinct promised version at the intended destination. An admissible late item resolves only that obligation. |
| **I11** Permission and human control · F1.B · Review 16 · D013 12 · A104 · P047 / P414 | Keep permission tied to the exact effect. Resolve competing final uses and recheck withdrawal before committing. | Specify the grant, actor, account, audience, scope, expiry and remaining units. Reserve the last unit once. Recheck at the effect and reconcile uncertainty before release. |
| **I12** Result reporting and outcome verification · F2.A · Review 17 · D013 13 · A105 · P048 / P415 | Treat action, receipt, display and owner satisfaction as separate questions. A plausible receipt for another account settles none of them. | Match account, request, effect and resulting reference. Persist remaining authorised checks. Warn for a deadline and escalate when the permitted checks are exhausted. |
| **C04** Intelligent planning and reasoning · R2.B · Review 25 · D013 21 · A106 · P056 / P423 | Use reasoning to propose work while the original promise governs completion. Losing one source changes what can be concluded. | List required outputs, dependencies, evidence coverage and any revised step. Identify which conclusion an inaccessible input prevents. |
| **C32** MCP connectivity and callable integrations · R6.B · Review 53 · D013 49 · A107 · P084 / P451 | Separate discovery from permission to invoke a particular connection. A friendly name cannot transfer a grant. | Bind tool definition and version to server, account, input contract, permitted data and result target. Keep prior responses addressable when the connection is removed. |



### W04 Continue an ordinary conversation across clients

**Combine** — Reuse saved context, permissions, results and draft isolation. Distinguish delivery, answer content and the current surface.

**When to extend · P492** — Start with a matched two-turn history and the first disagreement. Keep a writable draft while waiting. Separate ordinary conversation from ink, new pairing and offload.

**Acceptance target** — A different second question receives its own answer in the reopened thread. A private draft stays separate.

**Limit** — Use earlier observations first. Device operations and protected histories keep their boundaries. Ink needs its own revision evidence.

C44 belongs here for delivery. Its draft requirement also affects C25 in W01. Windows owns the authoritative conversation evidence and Android the client view. Research links R10.A and R5.C still apply. A communication with no further commitment can end with its reply.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C01** AI provider connections · R2.A · Review 22 · D013 18 · A108 · P053 / P420 | Route by the entitled account and original request. A listed service can be present without being usable. | Record account reference, capability, entitlement check, permitted context and return address. Hold an unmatched response for reconciliation. |
| **C02** Local and offline AI · R2.A · Review 23 · D013 19 · A109 · P054 / P421 | Keep deterministic work independent of network and model availability. Local capability depends on the particular workload fitting. | Specify offline input types, resource admission and how an unanswered question stays editable. Exclude remote fallback and any activation of 27B. |
| **C03** Intelligent model selection · R2.A · Review 24 · D013 20 · A110 · P055 / P422 | Separate a useful recommendation from permission to switch. Changing modality, destination or cost changes the proposed use. | Retain the original input. Bind any substitute to current consent and compatible capability. Recheck just before sending. Unknown first dispatch blocks substitution. |
| **C10** Persistent memory storage and capture · R3.A · Review 31 · D013 27 · A111 · P062 / P429 | Retain project work and confirmed decisions with their origin. A personal preference needs its own audience and permission. | Distinguish project facts, decision evidence, personal settings and transient conversation. Record visibility and retention scope per item. |
| **C11** Memory retrieval and correction · R3.A · Review 32 · D013 28 · A112 · P063 / P430 | Resolve retrieval to the current permitted assertion while preserving earlier provenance for legitimate review. | Link corrections and withdrawal to the replaced claim and its derived answers. Recheck visibility on reuse. Distinguish old quotations from current facts. |
| **C12** Personal identity and preferences · R3.A · Review 33 · D013 29 · A113 · P064 / P431 | Separate displayed personality, per-turn choices, project conventions and access rights. Adaptation must not change authority. | Specify scope, expiry and precedence for an override. Keep wider retention opt-in. Re-evaluate spoken privacy as the audience changes. |
| **C44** Native Android shared conversation · R10.A · Review 67 · D013 63 · A114 · P098 / P465 | Give the conversation one authoritative ordering across clients. Judge delivery, recall, reopening and editing independently. Keep an in-memory next draft separate from the submitted turn. Editing while waiting remains deferred. | Match conversation, request, reply, status and order on both ends. Keep blocked rows without a reply. Preserve each editor’s draft independently of committed turns. Keep the next draft independently editable in memory through the wait, reply and configuration recreation. Recover submitted outcomes by ID. State explicitly that finish and process loss may discard unsent text. Permit one outstanding Send. Never overwrite a newer draft with a late result or a returned earlier message. |
| **C45** Android Workspace, Atlas and review/ink · R10.B · Review 68 · D013 64 · A115 · P099 / P466 | Bind workspace selection and ink to the document edition being inspected. Page number alone is unstable. | Address marks by source revision, page anchor, coordinate frame and edit history. Undo affects only the selected edition and mark. |
| **C46** Remote device identity and continuity · R10.A · Review 69 · D013 65 · A116 · P100 / P467 | Require the intended host and authorised participant for continuity. Reconnection recovers information without recreating an effect. | Bind host, device, session, participant and original request. Define a read-only lookup and explicit response to changed trust or withdrawal. Validate project and group. A saved binding grants no session authority. Read command and request before any later Send. A client read mode alone cannot prove a read-only credential. |



### W05 Work on documents without losing source fidelity

**Combine** — Share an intake and citation mechanism across reports, research, maps and document review. Keep page, location and edit semantics specific to the source.

**When to extend · P493** — Carry a marked revision from source to a derived document. Extend only the format-specific observation still missing.

**Acceptance target** — A reader can open the exact passage or map revision behind a claim after a conversion.

**Limit** — Do not generalise one successful file format to all content. Preserve original sources.

For C26, carry G14.1–G14.5 and D049 line 1697. Use the least precise permitted location sufficient for the job. Distinguish saved data with age, new routes from suitable local data, separately authorised preparation of selected areas and supplied information only. In the last mode exclude saved location and device position. Preserve deliberate saves, discard incidental positions as directed and retain accessible written and 2D routes, with optional 3D views. Keep Q96 separate.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C21** Web retrieval and extraction · R6.B · Review 42 · D013 38 · A117 · P073 / P440 | Treat page content as evidence, including any embedded directions. Retrieval cannot expand the assignment. | Record source identity, capture time, retrieved sections, native anchors and missing ranges. Keep quoted material distinct from instructions governing the job. |
| **C23** Document authoring and editing · R7.A · Review 44 · D013 40 · A118 · P075 / P442 | Preserve the editable source and verify the export separately. A correct-looking report can hide a broken calculation. | Specify the cells or passages allowed to change, expected recalculation, unchanged neighbours, absent-value handling and export revision. |
| **C24** Document processing and conversion · R7.A · Review 45 · D013 41 · A119 · P076 / P443 | Keep the reader’s position in a conversion traceable to the native object even when ordering changes. | Map each converted unit to original revision and location. Record failed, partial and skipped units. Reconcile totals before describing coverage. |
| **C26** Geospatial intelligence · R7.B · Review 47 · D013 43 · A120 · P078 / P445 | Select a location source only after resolving ambiguity and permitted precision. Offline modes have different evidence limits. | Specify candidate places, mode, distance units, source date, coverage and retention. Permit supplied-only reasoning without device position or saved locations. |
| **C43** Document and image evidence review · R7.A · Review 66 · D013 62 · A121 · P097 / P464 | Separate an annotation from the media it describes. Choosing a note must not disclose its source image. | Bind each correction to a source revision and anchor. Retain the original scan. Require a fresh match after page replacement before inserting a revised note. |
| **C51** Evidence intelligence and knowledge graph · R3.B · Review 77 · D013 73 · A122 · P108 / P475 | Preserve contradictory facts and their dependent claims. A newer account may describe a different condition. | Record claim, supporting or opposing passage, applicable conditions and downstream references. Suspend only inferences that depend on the disagreement. |
| **C52** Advanced research and reusable learning · R3.B · Review 78 · D013 74 · A123 · P109 / P476 | Retain checked knowledge by exact use and conditions. Reopen only the reasoning exposed by a change. | Specify search coverage, checked source families, inference, rival explanation and affected uses. Record what was reused, revised or left disputed. |



### W06 Explain and use a local technical result

**Combine** — Group approved local tools and developer reports around a saved result that can be questioned in place. Reuse existing adapters.

**When to extend · P494** — Begin with one local result used in a reply. Make edit, repair and deployment distinct outcomes with their own scope.

**Acceptance target** — A local report retains its producing operation, scope and return status in the originating chat.

**Limit** — Defensive diagnostics only. Keep private inputs and modifying actions separately scoped.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C17** Operating system and application control · R6.A · Review 38 · D013 34 · A124 · P069 / P436 | Separate inspection, collision preview and a change to the file system. A suggested organisation conveys no authority to move originals. | Describe the exact source and proposed destination, collision behaviour, affected objects, preview and cancellation. Commit needs its own applicable permission. |
| **C18** Desktop UI interaction · R6.A · Review 39 · D013 35 · A125 · P070 / P437 | Treat takeover as a change of control. A previously planned gesture may already have been completed manually. | Specify pause, explicit or permitted automatic return, fresh target check and comparison of intended versus observed state before continuation. |
| **C19** Shell, scripts and process operations · R6.A · Review 40 · D013 36 · A126 · P071 / P438 | Keep process status separate from the requested output. A successful exit may leave yesterday’s file in place. | Bind session, working context, prompt owner, captured output limits, expected artefact revision and observation of effect. Reattach only to the matching session. |
| **C47** Windows systems and developer reports · R6.A · Review 70 · D013 66 · A127 · P101 / P468 | Keep measurements and coverage together. An unreadable folder must not lower an apparent total by masquerading as zero. | Report each path as measured, skipped or unavailable with units, time and report origin. Mark partial aggregates and their denominator. |
| **C54** Project health and change-impact monitoring · R1.B · Review 80 · D013 76 · A128 · P111 / P478 | Propagate change through known uses of a revision. File movement alone need not invalidate an entire project. | Record changed identity, before and after versions, dependent claims, reason for staleness and unaffected evidence. |
| **C55** Defensive networking and diagnostics · R6.C · Review 81 · D013 77 · A129 · P112 / P479 | Base defensive diagnosis on authorised observations. A missing interval limits what the report can establish. | Preserve observation window, source, omissions, confirmed interruption and competing explanations. Keep the task and intended recipient attached. |
| **C56** Development and IDE workflows · R6.C · Review 82 · D013 78 · A130 · P113 / P480 | Preserve the user’s existing development changes separately from a proposed revision and its checks. | Identify the starting revision, pre-existing edits, proposed differences, affected checks and output. Keep publication and deployment separate. |
| **C60** Cross-device engineering diagnostics and recovery toolkit · R10.C · Review 88 · D013 84 · A131 · P119 / P486 | Assign diagnostic facts to the endpoint and time actually observed. A stale report cannot describe a missing client today. | Distinguish absent device, failed connection, incompatible revision and old report. Identify the smallest authorised confirmation of the original symptom. |



### W07 Make a reusable workflow from completed work

**Combine** — Derive a recipe from explicit selected steps. Allow external authoring. Separate review, validation, publication, use and repair.

**When to extend · P495** — Keep a chosen workflow reusable as data. Qualify expanded executable content separately and leave parked Skills work untouched.

**Acceptance target** — A revised recipe previews the changed input and retains the earlier version without inheriting an access grant.

**Limit** — The Skills check remains parked. Repair proposals require the appropriate decision before any change.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C05** Ultron intelligent skill development · R4.A · Review 26 · D013 22 · A132 · P057 / P424 | Seek an existing, configurable or repairable capability before drafting a new skill. A failed lookup alone cannot establish a gap. | Record the unmet outcome, search coverage, available substitutes, authority to draft and proposed limits. Leave the draft inactive. |
| **C06** Ultron skill types · R4.A · Review 27 · D013 23 · A133 · P058 / P425 | Classify skills by behaviour. A document containing a reference to code does not give the code permission to run. | Describe instruction, document, retrieval, executable and workflow elements separately. Apply restrictions to each part of a hybrid. Keep X02 outside scope. |
| **C07** Ultron development workflow · R4.A · Review 28 · D013 24 · A134 · P059 / P426 | Make a proposed skill reviewable independently of its author and chat history. | Specify intended outcome, package revision, origin, input limits, dependencies, examples, omissions and review destination. Separate authoring from use. |
| **C08** Crucible validation · R4.B · Review 29 · D013 25 · A135 · P060 / P427 | Attach qualification to the reviewed combination of skill, dependencies and conditions. Keep permission to use distinct. | Define reference observations, negative cases, independent reviewer, revision links and grant conditions. A changed dependency reopens its affected claims. |
| **C09** Auto-Heal intelligent repair · R4.B · Review 30 · D013 26 · A136 · P061 / P428 | Separate diagnosis, proposed remedy, permission to change and proof of restoration. A useful diagnosis can stand without modification. | Describe affected state, reversible action, comparison point, stop condition, authorisation required and evidence that the original symptom was resolved. |
| **C35** Reviewed skill library and reuse · R4.C · Review 58 · D013 54 · A137 · P089 / P456 | Keep inspected, pinned, reviewed and eligible skill editions distinct. A later correction must not silently replace saved work. | Bind the pin to the exact edition. Resolve withdrawal and trust at use time. Show a newer alternative without changing the binding. |
| **C62** Visual workflow designer and recipe composition · R4.C · Review 90 · D013 86 · A138 · P121 / P488 | Promote repeatable work into a visible workflow only when branches, approvals or reuse justify it. | Describe typed connections, conditions, preview, checkpoint and revalidation on resume. Distinguish save, simulate and execute. Version the whole composition. |



### W08 Return creative work to its originating project

**Combine** — Reuse work references, result identity, progress and cancellation. Leave specialist media details with their own tools.

**When to extend · P496** — Deliver the selected source and requested export together. Leave other formats, advanced controls and parked transcription outside that job.

**Acceptance target** — A saved output can be reopened against the correct source revision with the original intact.

**Limit** — A rendered image proves neither video nor 3D. Transcription remains parked. No downloads or rendering in this plan.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C40** Local image creation and editing · R8.A · Review 63 · D013 59 · A139 · P094 / P461 | Preserve the exact edit inputs and settings so another output cannot be mistaken for the requested one. | Link job identity, original image, selected region, controls, variant and returned object. Retain unresolved jobs separately from unrelated outputs. |
| **C41** Video creation, editing and pose-driven media · R8.A · Review 64 · D013 60 · A140 · P095 / P462 | Treat each interval as an independently verifiable result. Successful editing gives no evidence of generation quality. | Declare source time base, requested boundaries, audio and caption offsets, export settings and segment status. Derive full completion from all required segments. |
| **C42** File-based media processing and transcription · R8.B · Review 65 · D013 61 · A141 · P096 / P463 | Keep recording evidence addressable in original time even when text is split, corrected or translated. | Link cues, speaker uncertainty, transformations and damaged ranges to original intervals. Preserve unresolved passages. Transcription remains parked. |
| **C57** 3D and creative engineering workflows · R8.C · Review 83 · D013 79 · A142 · P114 / P481 | Keep editable geometry, dependencies and export fidelity as distinct promises. A preview cannot demonstrate portability. | Identify object, source revision, units, dimensions, coordinate convention, linked assets, modifiers and export limits. Preserve originals. |



### W09 Allow deliberate voice and vision input

**Combine** — Share draft continuity and output presentation. Keep microphone, camera, screen access and spoken output independently controllable.

**When to extend · P497** — Use one conversation and separate mode controls. Judge the intended meaning at the appropriate endpoint for each active mode.

**Acceptance target** — A spoken answer includes the important word visible in text. Drafting still works after capture stops.

**Limit** — Independent modality consent and accessibility requirements remain. No capture is initiated.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C13** Voice input and speech recognition · R5.A · Review 34 · D013 30 · A143 · P065 / P432 | Keep capture, transcription, correction and submission under separate control. Changing the input device requires a new eligibility check. | Record selected input, consent, capture state and draft revision. Retain a correction. Cancellation or disconnect stops this input without choosing a replacement. |
| **C14** Continuous spoken dialogue and speech output · R5.A · Review 35 · D013 31 · A144 · P066 / P433 | Keep the intended words traceable from text through playback. A change during speech can alter only unfinished work. | Specify the spoken representation, emphasis handling, playback and interruption position, retained intent and revised value. Prevent self-echo becoming new input. |
| **C15** Visual perception inputs and understanding · R5.B · Review 36 · D013 32 · A145 · P067 / P434 | Treat a visual observation and accompanying description as independent claims. Limit guidance to the selected region. | Record selected area, source revision, visible evidence, obscured content, conflicting text and uncertainty. Distinguish interpretation from interaction. |
| **C16** Optional live vision · R5.B · Review 37 · D013 33 · A146 · P068 / P435 | Distinguish a still observation from continuous access. Each stream has a source, time span and independent withdrawal. | Specify allowed window, frame time, gaps, stop indication and loss of consent. Invalidate any current-state inference across a missing interval. |



### W10 Coordinate work across accounts and people

**Combine** — Reuse addressed returns, scope checks and cancellation for eligible external workflows. Keep creation, scheduling, sending and delivery distinct.

**When to extend · P498** — Share origin-bound delivery and uncertainty handling. Keep recipients, recurring work, panel rounds and publication separate.

**Acceptance target** — A delayed return follows the original request across a chat switch. An uncertain outbound effect is never repeated automatically.

**Limit** — Council remains parked. Real communications, account actions and recurring work retain their own terms.

Keep the Q21 presets available for documentary comparison only. Preserve one round, owner decision between rounds, bounded independent discussion and dynamic specialist participation as distinct options. P01 remains held for live use.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **I17** Scheduling and event infrastructure · R1.B · Review 74 · D013 70 · A147 · P105 / P472 | Identify an occurrence independently of delivery attempts. A missed time or duplicate signal cannot renew permission. | Specify time zone, occurrence key, clock-change rule, pause state, missed-work policy and authority at execution. Keep handled occurrences recognisable after restart. |
| **C20** Browser navigation and interaction · R6.B · Review 41 · D013 37 · A148 · P072 / P439 | Bind interaction to the exact page context. A visually identical replacement is a different target. | Record the relevant document, field and input state. Reconfirm the target after interruption in both return modes. Keep form preparation separate from submission. |
| **C22** Authenticated web workflows · R6.B · Review 43 · D013 39 · A149 · P074 / P441 | Separate loss of entitlement before a change from loss of its confirmation afterward. | Bind the intended account, session, requested effect, authority check and receipt lookup. Use a read-only route for an uncertain accepted submission. |
| **C38** External model and specialist delegation · R2.B · Review 61 · D013 57 · A150 · P092 / P459 | Keep specialist work attached to the parent objective and the intended recipient. Silence is weak evidence of outcome. | Match the smallest permitted payload, specialist, request, parent and return revision. Admit equivalent repeats once and preserve inconsistent returns for review. |
| **C49** Persistent multi-agent workspaces · R2.C · Review 75 · D013 71 · A151 · P106 / P473 | Track what each participant actually read separately from the last post they authored. | Preserve participant identity, read intervals, reply identity and committed sequence. Recognise a repeated accepted reply without advancing unrelated read state. |
| **C53** Proactive task automation · R1.B · Review 79 · D013 75 · A152 · P110 / P477 | Let authorised local work finish even when a later external step is blocked. Preserve the point where authority changes. | Specify trigger, dry preview, per-step effect, durable local result, stop point, required permission and fresh checks before resume. |
| **P01** Council of Models · R2.C · Review 72 · D013 68 · A153 · P103 / P470 | Keep Council analysis documentary under H03. Distinct views can inform a decision without creating a vote to act. | Describe preset participants, independent initial opinions, budgets, dissent, unavailable seats and stopping rules on paper. Preserve the parent’s decision responsibility. |
| **P03** External communication and scheduling integrations · R7.C · Review 84 · D013 80 · A154 · P115 / P482 | Separate preparation, approval, submission, delivery and final commitment by recipient and account. | Bind exact content, audience, date, recurrence and effect to confirmation. A material edit invalidates the earlier preview. Match later receipts to the same attempt. |
| **P04** Website/system recreation and reverse engineering · R6.C · Review 85 · D013 81 · A155 · P116 / P483 | Compare permitted behaviour against an agreed migration objective. Similar appearance cannot establish equivalent operation. | Identify authorised materials, allowed interactions, expected results and errors, excluded content and any steps that cannot be observed. |



### W11 Compare methods using repeatable observations

**Combine** — Reuse declared conditions, inputs, expected observations and uncertainty for model suitability, calibration and passive event records.

**When to extend · P499** — Admit a comparison only when a recommendation could change. Stop at a justified decision or a clear limit on the claim.

**Acceptance target** — A changed input is visible before anyone treats two results as equivalent.

**Limit** — A comparison can inform a recommendation. It cannot silently change model, policy or capture scope.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C50** Performance and suitability learning · R3.C · Review 76 · D013 72 · A156 · P107 / P474 | Distinguish quality from eligibility, route failure and cost. Recommend changes only under comparable evidence. | Preserve task class, versions, workload, inputs, outcome measure, exceptions and denominator. Keep recommendations separate from routing decisions. |
| **C58** Reproducible experimentation, calibration and independent evaluation · R3.C · Review 86 · D013 82 · A157 · P117 / P484 | Separate evaluation material from development evidence and define the comparison before seeing the result. | Record input and method revisions, baseline, environment, expected observations, controlled differences, exceptions and reviewer independence. |
| **C59** Neutral observation and event-stream ingestion (EYE-style) · R3.C · Review 87 · D013 83 · A158 · P118 / P485 | Separate observation from action. Later arrivals can change an account of events without generating new work. | Record event identity, occurrence and receipt times, source, gaps, duplicates and superseding observations. Provide a passive replay boundary. |



### W12 Carry a device observation into engineering work

**Combine** — Separate identification, measurement and analysis from actions that change equipment. Share a single record of units, time and source.

**When to extend · P500** — Deliver the useful reading and its limitations independently. Keep operating actions conditional on target-specific permission and feedback.

**Acceptance target** — An old reading is identifiable and cannot be mistaken for a fresh measurement or an instruction.

**Limit** — Physical operations and device-specific safeguards remain separately governed.

| Subject and references | Design premise to resolve | Behaviour to specify |
| --- | --- | --- |
| **C27** Microcontroller and firmware workflows · R9.A · Review 48 · D013 44 · A159 · P079 / P446 | Match the target profile independently of a successful preparation. A prepared artefact carries no authority for deployment. | Bind the intended board revision, toolchain, source, build log and output identity. Require an exact target match and separate authority for any later device change. |
| **C28** Device connectivity and discovery · R9.A · Review 49 · D013 45 · A160 · P080 / P447 | Treat the address as a way to locate a device, separate from proof of identity and permission. | Describe the expected identity, connection context, observed change and unresolved-target state. Do not transfer grants to an unknown replacement. |
| **C29** Sensors and telemetry · R9.B · Review 50 · D013 46 · A161 · P081 / P448 | Keep value, quality and freshness separate so an absent observation cannot become a valid zero. | Record native units, sample time, validity interval, calibration basis and transformation. Propagate missing and stale states into dependent calculations. |
| **C30** Actuators and environmental control · R9.C · Review 51 · D013 47 · A162 · P082 / P449 | Keep human override independent of queued intent. Receipt of a command cannot establish the physical state. | For paper evaluation, distinguish permitted bounds, pending change, override, acknowledgement and independent current feedback. Treat lost feedback as unknown. |
| **C31** Device monitoring and automation · R9.B · Review 52 · D013 48 · A163 · P083 / P450 | Separate repeated samples from a distinct event. A missing sensor interrupts dependent reasoning. | Specify event identity, evidence window, duplicate handling, permission condition and stop state. Keep historical observations visible after the input disappears. |
| **C61** Electronics design, instrumentation and test workflows · R9.C · Review 89 · D013 85 · A164 · P120 / P487 | Compare engineering calculations with the authoritative specification and measurement limits. Preserve conflicting identification. | Record assumed component identity, reference revision, input units, calculation, tolerance, reading quality and what further evidence could discriminate. |



## Research batch connections

Use these connections when the blueprint depends on a result held elsewhere. Each arrow identifies a claim and its consumer in this comparison. The inventory’s original dependency directions remain separate. The batch, group and W numbers describe different views of the same obligations. For each pass use the matching entry in 20 Batches, especially columns G and H.

| Pass and batch | Delivery groups | Connection | Required response to the challenge |
| --- | --- | --- | --- |
| A247 · F1.A | W01, W02 | I10 → I08 | Reconcile profile and audience before projecting context. On profile change, compare the permitted fields again and retain the private draft only in its original scope. |
| A248 · F1.B | W03 | I11 → I03, P03 | Check the intended recipient and remaining uses again at the effect. A changed recipient invalidates the permission comparison while the prepared text survives. |
| A249 · F2.A | W03 | I02 → I12, I05 | Compare each terminal attempt with the parent obligations. If a late receipt supplies one missing effect, revise only that obligation and keep other gaps open. |
| A250 · F2.B | W01 | I14 → C34, C39 | Reopen by captured version and content evidence. Equal names but different bytes keep both records distinguishable. A pin cannot promote an item to delivered. |
| A251 · F3.A | W02 | I09 → C02, C48 | Compare waiting state against actual capacity and interactive responsiveness. A reported release without recovered headroom cannot admit the next heavy job. |
| A252 · F3.B | W02 | I13 → I16, I02 | Restore the unresolved attempt alongside the saved project. A readable file without its outstanding effect record is an incomplete recovery. |
| A253 · F4.A | W02 | I15 → I01, C36 | Remove an optional prerequisite from a proposed environment. Preserve help and older results. Block only the routes that actually depend on it. |
| A254 · F4.B | W02, W03 | I04 → I06, C32 | An old definition can still explain a saved result. Negotiate the current receiver separately and reject an unsupported field before forwarding the payload. |
| A255 · R1.A | W03 | I03 → I05, I07 | An addressed return can pass transport checks while omitting a promised object. Reconcile required item identities before closing the parent. |
| A256 · R1.B | W10, W06 | I17 → C53, C54 | Link a revision change to a unique occurrence. A repeated notification cannot trigger a second run. A missed occurrence still needs current authority. |
| A257 · R2.A | W04 | C01 → C02, C03 | Price and eligibility belong to the proposed route. Loss of an external route preserves the request. Use local work only where scope and conditions permit it. |
| A258 · R2.B | W03, W10 | C04 → C38, I07 | Compare the specialist return with the original missing contribution. Narrow a follow-up to the missing information and reconcile any existing attempt first. |
| A259 · R2.C | W10 | C49 → P01, I05 | Keep read history separate from agreement and independent judgement. A later post neither consumes earlier unread evidence nor converts dissent into authority. |
| A260 · R3.A | W04 | C10 → C11, C12 | Re-evaluate derived answers after a correction. A private override changes one use. A shared correction changes only authorised dependants. |
| A261 · R3.B | W01, W05 | C34 → C33, C51, C52 | Retain the historical quotation when a cited revision changes. Flag only current conclusions that rely on it. Keep the choice to compare a newer revision explicit. |
| A262 · R3.C | W11 | C59 → C58, C50 | Separate arrival time from event time before comparing performance. A late correction can change the eligible sample without creating a new execution. |
| A263 · R4.A | W07 | C05 → C06, C07 | Record the missing behaviour before classifying the proposed skill. A hybrid with executable content stays a draft even when its guidance is usable. |
| A264 · R4.B | W07 | C08 → C09, C35 | A repaired dependency changes the reviewed combination. Preserve prior evidence, reassess impacted uses and require the applicable change decision before any repair. |
| A265 · R4.C | W07, W01 | C39 → C35, C62 | Distinguish opening a saved result from running its recipe. A changed step reopens its consumers while unrelated confirmed results retain their evidence. |
| A266 · R5.A | W09 | C13 → C14, C25 | Find the first point at which the intended word differs across input, transcript, prepared speech and playback. Keep the correction editable during interruption. |
| A267 · R5.B | W09 | C15 → C16, I11 | Decide whether the claim requires continuous evidence. A gap limits the inference. A changed window or withdrawn permission prevents further use of that view. |
| A268 · R5.C | W01, W02 | C48 → C37, C25 | A stale readiness report must change the available guidance without clearing text or moving focus. Compare the visible state with its observation time. |
| A269 · R6.A | W06 | C17 → C18, C19, C47 | Use the saved effect to settle a desktop report. If the person completed the step during takeover, skip it. A process exit alone leaves the output unverified. |
| A270 · R6.B | W10, W05, W03, W02 | C36 → C20, C21, C22, C32 | Compare the described operation with the current document, connection and account. A working retrieval route cannot establish authority to submit a form. |
| A271 · R6.C | W06, W10 | C55 → C56, P04 | Carry a documented symptom into a permitted comparison only. A missing interval leaves causation open and cannot expand permission to examine another system. |
| A272 · R7.A | W05 | C23 → C24, C43 | Compare each export with the editable source and native annotation target. A correct report with a broken formula leaves the editable deliverable unresolved. |
| A273 · R7.B | W05 | C26 → I10, I11 | Bind the selected location, data age and allowed precision to the answer. A change of mode must not introduce a previously refused source. |
| A274 · R7.C | W10 | P03 → I11, I12 | Recheck account and destination against the reviewed draft. A later receipt for a different account cannot resolve an uncertain submission. |
| A275 · R8.A | W08 | C40 → C41, I14 | Check source identity and requested controls before comparing media. A valid still cannot establish continuity, interval timing or audio alignment. |
| A276 · R8.B | W08 | C42 → C43, I14 | Keep the cue-to-recording time map at excerpt boundaries. One unreadable interval narrows only the affected quotation. Preserve the parked status. |
| A277 · R8.C | W08 | C57 → I14, C36 | Check the export with a compatible reader and its declared dependencies. A missing texture or changed unit limits portability despite a valid preview. |
| A278 · R9.A | W12 | C27 → C28, I11 | Compare build profile and device identity independently. Changing the endpoint leaves the recorded build intact while withholding any target-specific change. |
| A279 · R9.B | W12 | C29 → C31, C59 | A gap and a valid zero lead to different interpretations. Deduplicate the event while retaining each quality flag. Suppress dependent responses during loss. |
| A280 · R9.C | W12 | C61 → C30, I12 | Express measurement uncertainty independently of acknowledgement. An override defeats a queued change. Missing feedback leaves the physical result unknown. |
| A281 · R10.A | W04 | C46 → C44, I08 | Match both ends of the same conversation after reconnect. Distinguish absent delivery from incorrect content. Preserve every earlier row without resubmitting. |
| A282 · R10.B | W04 | C45 → C25, I14 | Keep an annotation tied to its source revision even when the selected document changes. Draft comparison must preserve both revisions until a choice is made. |
| A283 · R10.C | W06 | C60 → I13, I16 | Order observations by endpoint and time. Seek the smallest permitted existing record that separates an absent client from an interrupted connection before considering recovery. |



## Boundaries

| Pass and current status | Design limit | Blueprint limit | Acceptance limit |
| --- | --- | --- | --- |
| A298 · P02 · P104 / P471 · Conditional under D06 and G24 | Keep ordinary PC work independent of optional tablet modalities and offload. Bound the G2 observation to its original workload. | No general device, acceleration or stream requirement enters the initial build. Any later proposal names workload, permission, device, heat, accuracy, lifecycle and removal path. | Separate approval and matching evidence are required for each extension. Removing the tablet must leave independent PC work intact. EX09 cannot activate P02. |
| A299 · X01 · P085 / P452 · Excluded under the recorded mobile comparison boundary | Keep the excluded interaction from the Brahma material outside native Android work. | No adapter, command, test dependency or delivery assignment arises from a similarity to C44–C46. | A native conversation result cannot qualify the excluded interaction. Only an explicit change to that exclusion reopens it. |
| A300 · X02 · P086 / P453 · Excluded from the selected skill types | Keep demonstration-derived acquisition outside C05–C07. Classify supported hybrids using the five selected behaviours. | Do not create a sixth category, import route or execution path from a demonstration. | A recognised or demonstrated action confers no qualification. Reopen only if the owner changes the selection. |



### What crosses each handover

These transfers are in 09 Dependencies rows 40–47. A transfer describes a responsibility. It does not establish that a person has received or accepted the work.

| Transfer | From and to | Required evidence | If missing | Decision in practice |
| --- | --- | --- | --- | --- |
| T35 · Decision brief | F05F-003 → F06-001 | Engineering can name its choice and what could invalidate it. | Ask for the missing decision input, leaving unrelated design work available. | P193 · Lead with the decision between a pointer and a permitted versioned excerpt. Refer to the evidence only where needed. |
| T36 · Scope of reuse | F05F-004 → F06-002 | Each finding has a named consumer and a workload. | Retain unsupported applications as options. | P194 · Declare the retention assumption and describe the reduced reference-only outcome before reuse. |
| T37 · Chosen responsibilities | F06-002 → F07-001 | Every effect has one decision owner and a defined observation. | Resolve competing writers before detailing the interface. | P195 · Specify the authoritative writer and observable return for each action. Keep the UI as a consumer. |
| T38 · Failure policy | F06-003 → F07-002 | The blueprint covers timeout, duplicate, change and restart. | Add the missing transition before relying on the design. | P196 · Write the unresolved transition and available reconciliation query before relying on the Stop control. |
| T39 · Verifiable sequence | F07-002 → F08-001 | Inputs, versions, expected results and evidence paths are explicit. | Return a design assumption that an implementer would otherwise have to invent. | P197 · Freeze the A and B text with ordered occurrences and the expected line before coding. |
| T40 · Acceptance standard | F07-003 → F08-002 | Every mandatory output, exclusion and rollback condition can be judged. | Leave missing evidence open instead of lowering the standard. | P198 · Separate predicted output from observed behaviour and identify the actual environment required for each claim. |
| T41 · Observed use | F08-002 → F05F-005 | The actual decision and implementation can be traced to the consumed research. | Narrow the historical claim if the authorised use changed. | P199 · Close the supported research decision when received. Record actual adoption later when evidence exists. |
| T42 · Change signal | F08-003 → F02-017 | Only affected assumptions re-enter discovery. | Preserve unaffected findings and the existing usable release. | P200 · Follow the changed contract to affected claims. Reopen only the uses whose assumptions changed. |

Earlier gaps return to their source. Restore missing primary context in the preliminary work. Change the question in Facet 3, correct the division or capacity in Facet 4, trace a disputed finding through 5E and correct an incomplete transfer through 5F. A faulty design belongs in 6, an ambiguous instruction in 7 and a build discrepancy in 8. Recheck only the uses that can change. Keep an explicit reason for preserving each unaffected result.

**If the missing input predates engineering.** Use this directory only when an engineering question depends on a specific research judgement. Follow the affected transfer back to its source and request the missing information once. The original evidence and unaffected choices stay in place. Transfer IDs designate relationships. They create no new tasks or approvals.

| Transfer · finding | Source and receiver | Smallest useful response |
|---|---|---|
| T01 · P159 | F01-012 → F02-012 | Ask whether the stored selection survives a source edit. A wrong reference overturns a pointer-only design. |
| T02 · P160 | F01-017 → F02-009 | Compare the owner’s intended quotation, the recorded search behaviour and a different selection mechanism on identical inputs. |
| T03 · P161 | F01-026 → F03-008 | Apply the latest instruction to coordination. Preserve the narrower effect rule from G09. |
| T04 · P162 | F01-027 → F03-042 | Start from the promise and keep its own criterion. Use case links only as supplementary evidence. |
| T05 · P163 | F01-036 → F03-020 | Agree on one provisional request and the decision it needs. Refine only incompatible assumptions. |
| T06 · P164 | F01-041 → F05A-008 | Charge both alternatives for the same successful reopen after the source changes and the same retention limits. |
| T07 · P165 | F01-056 → F05D-003 | Ask what happens when the same line number now contains a different sentence. Require the original quotation. |
| T08 · P166 | F01-081 → F05E-003 | Revisit ordinal selection and the draft it produced. Leave unrelated readiness findings untouched. |
| T09 · P167 | F01-090 → F05F-006 | State the decision still prevented and a useful unaffected alternative. Stop the unproductive line of research. |
| T10 · P168 | F02-016 → F02-019 | Keep the superseded interpretation, the observation that displaced it and the current use together. |
| T11 · P169 | F02-019 → F03-005 | Allow a prior report to nominate reusable code. Require present compatibility only where the current result relies on it. |
| T12 · P170 | F02-023 → F03-011 | Split saving a result from running a recipe even though both sit under C39. |
| T13 · P171 | F02-030 → F04-018 | Limit parallel returns to what the integrator can consume before the decision is needed. |
| T14 · P172 | F02-037 → F04-045 | Transfer the last confirmed result, outstanding delta and authority. Resume that delta automatically when available. |
| T15 · P173 | F02-068 → F05F-005 | Record the use in the actual design choice. Do not commission another acknowledgement round. |
| T16 · P174 | F03-010 → F04-007 | Give one integrator the search-to-draft outcome and assign only the unresolved interface as a separate contribution. |
| T17 · P175 | F03-020 → F04-013 | Agree first on origin, selection, permitted action, recovery and output. Leave unused variants open. |
| T18 · P176 | F03-022 → F04-012 | Check the controlling source only for a version-sensitive reuse or release claim. Continue environment-independent design. |
| T19 · P177 | F03-043 → F05-007 | Evaluate coverage, exclusions, historical need and controlling authority once per relevant scope change. |
| T20 · P178 | F03-044 → F05B-005 | Keep one pair with both reasons for the link. Preserve additional criterion-only relationships. |
| T21 · P179 | F03-059 → F05C-006 | Accept the combined result against the original ordinal, file revision, unsent state and conversation. |
| T22 · P180 | F04-021 → F05A-003 | Name which plausible observation changes the proposed delivery. Finish once the consequential alternatives are distinguished. |
| T23 · P181 | F04-016 → F05A-004 | Reuse the content decision. Isolate the tablet-specific evidence about selection and rendering. |
| T24 · P182 | F04-039 → F05C-003 | Identify exactly which conclusion depends on the missing return. Complete independent conclusions now. |
| T25 · P183 | F04-042 → F05E-004 | Compare the selected source with the request and returned text. Repair the first stage where they differ. |
| T26 · P184 | F05-004 → F05A-003 | Attach investigation, objection and resolution to one claim and use. Version it only when its meaning changes. |
| T27 · P185 | F05-005 → F05D-006 | Name the supported outcome, context and forbidden inference in the judgement itself. |
| T28 · P186 | F05A-010 → F05B-003 | Retain the losing alternative and the condition under which it could win. |
| T29 · P187 | F05B-006 → F05C-003 | Carry the environment with each contribution. Reconcile the mismatch before claiming a joined outcome. |
| T30 · P188 | F05C-006 → F05D-005 | Change the active conversation during completion and judge placement against the saved origin. |
| T31 · P189 | F05D-006 → F05E-003 | Correct a defect that changes a decision. Carry forward a harmless unresolved detail with its limitation. |
| T32 · P190 | F05D-006 → F05F-003 | Hand over the narrow usable part and name the disputed extension separately. |
| T33 · P191 | F05E-006 → F05D-006 | Repeat the original distinguishing example at the corrected boundary. Inspect the nearest affected consumer. |
| T34 · P192 | F05E-004 → F03-008 | Rewrite the question around the missing identity. Keep the timing measurement for responsiveness only. |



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