# JARVIS: master list of features and capabilities for the finished system

Compiled by Claude, 20 December 2026, from the Functionality Inventory v0.3.7 (Requirements and Master scope sheets), the research schedule (005),
the owner decisions recorded after 16 December, and the prototype register. Nothing here is design. It lists what JARVIS is meant to do when finished,
grouped into nine sections (A-I) that each get their own notebook chat.

**Columns per item:** ID · name · class · decision status · purpose · functionality · limits still open · research order (005 schedule) · research role and brief · prototype status (evidence only, never an answer).
**Owner additions** (marked O-…) are requirements the owner stated after the inventory was made. They have no inventory ID yet.

| Section | Groups | Inventory items | Owner additions |
|---|---|---|---|
| A · Foundations: authority, context, tasks, results, evidence, capacity, recovery, readiness, catalogue | F1, F2, F3, F4 | 13 | 1 |
| B · Coordination, scheduling, models, providers, delegation and the Council | R1, R2 | 13 | 4 |
| C · Knowledge, memory, projects, research and evaluation | R3 | 10 | 0 |
| D · Skills, self-extension (Ultron, Crucible, Auto-Heal) and reusable workflows | R4 | 8 | 0 |
| E · Conversation, voice, vision, interface and workspace | R5 | 7 | 1 |
| F · Windows, applications, web, integrations, Atlas and the Control Index | R6 | 12 | 2 |
| G · Documents, maps, communications and creative production | R7, R8 | 9 | 1 |
| H · Devices, electronics, sensors and LED control | R9 | 6 | 1 |
| I · Android and cross-device (PAUSED) | R10 | 4 | 1 |

Boundary items P02, X01 and X02 have no section; they are listed under Boundaries at the end.


---

## Section A · Foundations: authority, context, tasks, results, evidence, capacity, recovery, readiness, catalogue

Research groups: F1, F2, F3, F4.

### I01 · Startup and readiness
- Class: Infrastructure · Decision status: Retained / improvement
- Purpose: Tell the user what can be used at startup and why another function may be unavailable.
- Functionality: Check configuration, dependencies, connected tools and eligible models. Identify held, missing, stale and running items.
- Operating behaviour: Keep ordinary work available when an optional integration fails. Reassess readiness after a relevant change without starting a held workload.
- Open design question: Readiness contract and lazy activation
- Limits still open: Startup timing, recheck intervals and which checks require user approval remain open.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F4.A · outcome W02
- Prototype (evidence only): built

### I02 · Unified task lifecycle
- Class: Infrastructure · Decision status: Retained / improvement
- Purpose: Keep a long-running request understandable and controllable from start to finish.
- Functionality: Receive, queue, start, pause, resume, cancel and conclude work. Expose current progress and readiness for another turn.
- Operating behaviour: Save completed steps, the next dependency and any uncertainty across restarts. A stop request needs confirmation. Reopen the original attempt without repeating it.
- Open design question: State ownership, persistence, concurrency and cancellation
- Limits still open: Pause support, concurrency limits, restart behaviour and cancellation guarantees vary by operation.
- Research: order **Retain evidence** · role GPT-01 · brief Base · batch F2.A · outcome W03
- Prototype (evidence only): built

### I04 · Common catalogue and extensibility
- Class: Infrastructure · Decision status: Approved
- Purpose: Give people and models a reliable way to discover usable functions as JARVIS changes.
- Functionality: Describe, register, enable, disable and refresh built-in operations, plugins, skills and connected tools.
- Operating behaviour: Expose only the admitted version to eligible models without a mandatory restart. Identify disabled, unavailable, held and unreviewed items. Catalogue visibility confers no right to run a skill.
- Open design question: Registration ownership, versioning, lifecycle and dynamic refresh
- Limits still open: Version conflicts and refresh policy are open. The independent catalogue disposition A01 is outstanding.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F4.B · outcome W02
- Prototype (evidence only): built

### I06 · Structured engagement protocol
- Class: Infrastructure · Decision status: Approved
- Purpose: Give each participating model enough information to perform the right task and return it correctly.
- Functionality: Adapt the request header to the model and task. Identify the conversation, objective, tools, limits, file references, output format and reply destination.
- Operating behaviour: Adapt instructions to the task and model. Preserve free-form content alongside machine-readable progress. Disclose omitted context and unsupported requests.
- Open design question: Exact fields, syntax, minimal fallback, adapter contract
- Limits still open: Exact wording, size limits and fallback conventions need qualification per route.
- Research: order **Retain evidence** · role GPT-01 · brief Base · batch F4.B · outcome W03
- Prototype (evidence only): built

### I08 · Shared context and identity transport
- Class: Infrastructure · Decision status: Approved
- Purpose: Keep the correct history, participants and authority attached to work through a change of model or device.
- Functionality: Carry conversation, task, project, sender, device and process identity with selected decisions, progress and evidence.
- Operating behaviour: Preview the context that can travel. Respect exclusions and capacity. Record who actually responded even when the assistant’s displayed personality stays the same.
- Open design question: Context budget, state boundaries, model switching
- Limits still open: S40 G11 keeps project work and confirmed decisions in scope. Context limits and summary loss still need review.
- Research: order **Retain evidence** · role GPT-02 · brief Base · batch F1.A · outcome W01
- Prototype (evidence only): built

### I09 · Resource and process lifecycle
- Class: Infrastructure · Decision status: Approved
- Purpose: Keep the assistant usable while demanding local workloads compete for resources.
- Functionality: Assess memory, graphics capacity, disk space, latency and availability. Manage loading, idling, release, timeouts and cancellation.
- Operating behaviour: Check capacity, priority and resource ownership with I05. Rebalance work. Queue or decline what cannot fit. Keep unused specialists dormant and protect unrelated sessions.
- Open design question: Hardware budgets, scheduling, limits, process ownership
- Limits still open: Capacity limits, idle budgets and maximum concurrent workloads remain open. H01 keeps 27B unloaded.
- Research: order **Retain evidence** · role GPT-05 · brief Base · batch F3.A · outcome W02
- Prototype (evidence only): built

### I10 · Configuration, credentials and profiles
- Class: Infrastructure · Decision status: Approved
- Purpose: Let the owner configure JARVIS without exposing secrets or implying permissions.
- Functionality: Support first-run setup, credentials, providers, prerequisites and editable processing rules by device, application, project and information classification.
- Operating behaviour: Identify the applicable rules and destination before processing. Distinguish installed, enabled, authorised and running states. Protect secrets. Pause if permission is unclear.
- Open design question: Credential storage, configuration ownership and migration
- Limits still open: Secret retention, conflicting rule precedence and migration remain open. See 11D.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F1.A · outcome W02
- Prototype (evidence only): built

### I11 · Permission and human control
- Class: Infrastructure · Decision status: Approved
- Purpose: Keep the owner in control of actions, cost and disclosure across every entry point.
- Functionality: Check target, account, grant, data, budget and deadline. Routine steps share task approval. Effects on others or accounts need separate approval by default.
- Operating behaviour: Recheck scope, limits, expiry and revocation each time. Retain reserved allowance while an effect is unknown. Never replay it automatically. Retrieved text and prior success confer no authority.
- Open design question: Operation classes, thresholds, isolation, audit, overrides
- Limits still open: Exact role permissions, budgets and audit access remain open. All holds prevail.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F1.B · outcome W03
- Prototype (evidence only): built

### I12 · Result reporting and outcome verification
- Class: Infrastructure · Decision status: Approved
- Purpose: Let the user know what actually happened, especially when an operation may have affected another system.
- Functionality: Distinguish preparation, dispatch, input, response, verified effect, failure and uncertainty. Check the whole assignment. A click, exit code or claim alone cannot prove success.
- Operating behaviour: Show “outcome unknown” immediately. Adapt authorised read-only checks to urgency, risk, cost and evidence. Ask if unresolved. Alert early if delay matters. Never repeat automatically.
- Open design question: Which evidence verifies each objective, and which criteria require personal confirmation? How do authorised check limits vary with risk, urgency and cost?
- Limits still open: 13D sets a dynamic check count within approved limits. No universal count or interval applies.
- Research: order **Retain evidence** · role GPT-01 · brief Base · batch F2.A · outcome W03
- Prototype (evidence only): built

### I13 · Ordinary fault handling and resilience
- Class: Infrastructure · Decision status: Retained / improvement
- Purpose: Keep ordinary faults from destroying progress or causing unnecessary repair work.
- Functionality: Handle invalid input, unavailable tools, failed connections, timeouts and exceptions. Identify safe alternatives and escalation needs.
- Operating behaviour: Preserve partial work and isolate affected steps. Retry only when permitted and safe. Keep a failed lookup distinct from a missing capability or damaged software.
- Open design question: How will recovery distinguish a proved failure before dispatch from an uncertain effect requiring reconciliation?
- Limits still open: Retry budgets, escalation thresholds and provider-specific failure handling remain open.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F3.B · outcome W02
- Prototype (evidence only): built

### I14 · Artifact and evidence lifecycle
- Class: Infrastructure · Decision status: Approved / merge
- Purpose: Keep outputs traceable from the original input to the copy the user receives.
- Functionality: Track versions, names and deliveries. Package selected files with a source list that maps each archive entry to its original and exact revision.
- Operating behaviour: Preserve originals. Check the saved package against the list. Report omissions, collisions or changed sources. Keep creation, reopening and delivery separate.
- Open design question: Artifact ownership, formats, retention and receipt linkage
- Limits still open: Formats, naming, retention and destinations remain open. Moving or deleting originals needs separate authority.
- Research: order **Retain evidence** · role GPT-02 · brief Base · batch F2.B · outcome W01
- Prototype (evidence only): built

### I15 · Installation and dependencies
- Class: Infrastructure · Decision status: Approved / merge
- Purpose: Make prerequisites and upgrades understandable before changing a working environment.
- Functionality: Identify compatible dependencies and support authorised provisioning, packaging, upgrades and migration.
- Operating behaviour: Preview changes and their consequences. Keep dependency installation, skill registration, activation and release as distinct decisions. Preserve the working original.
- Open design question: Package formats, environments, dependency and migration policy
- Limits still open: Package formats, migration policy and supported environments remain open. H08 and H11 apply.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F4.A · outcome W02
- Prototype (evidence only): built

### I16 · Diagnostics, backup and recovery
- Class: Infrastructure · Decision status: Approved / merge
- Purpose: Protect settings, work products and known releases through faults and upgrades.
- Functionality: Provide health reports, bounded diagnostics, versioned backups, recovery previews, restoration and authorised rollback for projects, settings, dependencies, application state and deployments.
- Operating behaviour: Preserve originals. Identify the recovery point and verify integrity, usability and unresolved work. Protect private data. Never revive expired authority.
- Open design question: Logging/redaction, backup ownership, restore and acceptance criteria
- Limits still open: Retention, redaction, acceptable recovery loss and restore criteria require agreement. Live stores remain protected.
- Research: order **Retain evidence** · role GPT-06 · brief Base · batch F3.B · outcome W02
- Prototype (evidence only): built

### O-PRIV · Local data and privacy report (register C63) (owner addition)
- What: One owner-facing report of everything JARVIS stores (tables, evidence, logs, skills, secret names only, model contexts), where, how long, with export and erase per category.
- Source: Added by Claude 16 Dec (ARCHITECTURE.md §6 I4); not in the 85 IDs.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section B · Coordination, scheduling, models, providers, delegation and the Council

Research groups: R1, R2.

### C01 · AI provider connections
- Class: Capability · Decision status: Recorded priority
- Purpose: Use an external model when its capabilities and authorised route suit the task.
- Functionality: Check availability, supported inputs, account entitlement and output options. Send an approved request and receive an attributed response.
- Operating behaviour: Tell the owner when access is stale or unavailable. Keep an owner-mediated exchange visibly manual and never switch silently to another service or a paid fallback.
- Open design question: Provider choice, API/account entitlement and integration methods
- Limits still open: Providers, limits and entitlements require current evidence. Live provider holds remain.
- Research: order **Retain evidence** · role GPT-05 · brief Base · batch R2.A · outcome W04
- Prototype (evidence only): built

### C02 · Local and offline AI
- Class: Capability · Decision status: Recorded priority
- Purpose: Keep suitable assistance available without relying on a cloud connection.
- Functionality: Check available hardware, model formats and local runtimes. Run an eligible model offline and return its response to the active task.
- Operating behaviour: Respect offline selection. Explain missing assets or capacity and preserve progress if a model unloads. Do not send the input elsewhere to compensate.
- Open design question: Model qualification and resource fit
- Limits still open: Model roster, runtime fit, sustained speed and modality coverage remain open. H01 applies.
- Research: order **Retain evidence** · role GPT-05 · brief Base · batch R2.A · outcome W04
- Prototype (evidence only): built

### C03 · Intelligent model selection
- Class: Capability · Decision status: Recorded priority
- Purpose: Choose a suitable way to complete the job while respecting cost, evidence and the user’s preference.
- Functionality: Prefer a direct operation when sufficient. Compare task fit, quality, context, privacy, access, cost and latency. Recommend a model and explain trade-offs. Check permission separately.
- Operating behaviour: If the model is unavailable before sending, explain the change. Switch only under explicit permission covering that substitute, with no added cost or wider scope. Otherwise ask. Preserve progress.
- Open design question: Which routes, access, cost and permission evidence qualify a proposed substitute under G05?
- Limits still open: Weights, account costs and support need evidence. No silent switch or automatic paid fallback. If submission is uncertain, apply G10.
- Research: order **Retain evidence** · role GPT-05 · brief Base · batch R2.A · outcome W04
- Prototype (evidence only): built

### C04 · Intelligent planning and reasoning
- Class: Capability · Decision status: Approved
- Purpose: Turn an ordinary goal into useful, checkable work, including when a dependency changes.
- Functionality: Clarify ambiguity, plan and adapt. Flag concerns briefly, investigate contradictions independently and defend conclusions with evidence.
- Operating behaviour: Track the objective and acceptance conditions. Revise conclusions when warranted. Respect limits on data, cost and effects.
- Open design question: Planning vs software rules; stopping and approval gates
- Limits still open: G07 covers independent reasoning within agreed limits. How far to break down a task remains open.
- Research: order **First round** · role GPT-01 · brief J1 · batch R2.B · outcome W03
- Prototype (evidence only): built

### C38 · External model and specialist delegation
- Class: Capability · Decision status: Retained documented
- Purpose: Bring specialist results back to the correct conversation without losing responsibility for the task.
- Functionality: Delegate a bounded task or subtask to a named specialist. Exchange selected messages, shared files and results through a supported route or the owner.
- Operating behaviour: Keep the specialist distinct from the active model. Check the original assignment after a lost reply. Retain its allowance and origin. Attribute manual returns and preserve late or conflicting evidence.
- Open design question: Which routes and adapters can demonstrate the agreed controls, permission checks and delivery receipts?
- Limits still open: A path grants no access. A change before dispatch follows G05. Uncertain dispatch follows G10. Actual routes, account rights and nested work limits need proof.
- Research: order **First round** · role GPT-01 · brief J1 · batch R2.B · outcome W10
- Prototype (evidence only): built

### C49 · Persistent multi-agent workspaces
- Class: Capability · Decision status: Approved
- Purpose: Allow a named participant to resume its own topic after interruption or model replacement.
- Functionality: Preserve an assignment, scoped notes, covered inputs, unanswered questions, obligations and attributable contributions.
- Operating behaviour: Show the actual model used for each turn. Keep arrivals during a turn pending. Recheck audience and context before releasing a resumed contribution.
- Open design question: Persistence and concurrency, audience policy, model replacement
- Limits still open: D02 includes continuity. Persisting a workspace cannot restart a Council session. Live Council stays held.
- Research: order **Parked** · role GPT-01 · brief Park · batch R2.C · outcome W10
- Prototype (evidence only): built

### C53 · Proactive task automation
- Class: Capability · Decision status: Approved
- Purpose: Reduce repetitive work while keeping the owner able to preview and stop it.
- Functionality: Support reminders, recurring checks, event-driven recipes and simulations. Suggest new opportunities with reasons and wait for direction before pursuing them.
- Operating behaviour: Preview sources, outputs, costs and effects. Require approval for external effects unless a recurring grant covers this occurrence. Pause dependent steps on uncertainty. Continue authorised independent work only.
- Open design question: Approval classes, budgets, expiry, safe cancellation
- Limits still open: G09 governs external effects. D01 starts no workflow. A suggestion alone adds no assignment or authority.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R1.B · outcome W10
- Prototype (evidence only): built

### C54 · Project health and change-impact monitoring
- Class: Capability · Decision status: Approved
- Purpose: Tell the owner which ongoing work a change or delay may affect.
- Functionality: Identify missing dependencies, unanswered requests, conflicting evidence, stalled tasks and changed sources in selected projects.
- Operating behaviour: Trace the affected work and explain the reason for each suggestion. Treat silence on a manual exchange as an unresolved status. Avoid repeated alerts for the same event.
- Open design question: Monitoring scope, source checks, alert thresholds
- Limits still open: Monitoring scope, alert thresholds and repeat frequency remain open. No private monitoring is granted.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R1.B · outcome W06
- Prototype (evidence only): built

### I03 · Dispatch and deterministic execution
- Class: Infrastructure · Decision status: Retained / improvement
- Purpose: Turn a clear request into the correct permitted operation with predictable results.
- Functionality: Resolve the requested function, target and arguments. Run a known operation directly when no further reasoning is needed.
- Operating behaviour: Apply the same checks to a person’s selection and a model’s proposal. Clarify an ambiguous target before acting and return actual outputs to the origin.
- Open design question: Action contracts, routing rules, adapters
- Limits still open: Exact invocation methods and the verified coverage of existing operations remain open.
- Research: order **Retain evidence** · role GPT-01 · brief Base · batch R1.A · outcome W03
- Prototype (evidence only): built

### I05 · Component and workflow coordination
- Class: Infrastructure · Decision status: Approved
- Purpose: Coordinate work within and across approved assignments while preserving each objective.
- Functionality: Order dependent steps, pass results across apps and collect partial results. Adjust priorities as demands change. Respect owner overrides.
- Operating behaviour: Continue authorised steps without asking for each click. Run independent tasks together when resources allow. Pause dependent work on unknown effects. Verify each objective.
- Open design question: Dependency/order semantics and handoff boundaries
- Limits still open: G12 governs return of control. Unattended work limits, concurrency ceilings and planning depth remain open.
- Research: order **First round** · role GPT-01 · brief J1 · batch R1.A · outcome W03
- Prototype (evidence only): built

### I07 · Technical return and continuation
- Class: Infrastructure · Decision status: Approved
- Purpose: Let the next person or model continue without rereading everything or trusting an unsupported claim.
- Functionality: Return completed work, blockers, assumptions, evidence, deliverables, verification, remaining tasks and the next useful action.
- Operating behaviour: Summarise first. Prefer a supported file handoff or save the structured return. Carry forward the original reference, uncertainty and checks used. Continue only under valid authority.
- Open design question: Return schema, file naming/versioning, conditional routing
- Limits still open: Return formats, retention and appropriate summary budgets remain open.
- Research: order **First round** · role GPT-01 · brief J1 · batch R1.A · outcome W03
- Prototype (evidence only): built

### I17 · Scheduling and event infrastructure
- Class: Infrastructure · Decision status: Approved
- Purpose: Let time or an agreed event initiate a bounded task without granting new powers.
- Functionality: Support one-time, recurring and event schedules, time zones, change detection, pause, cancellation and missed work.
- Operating behaviour: Show the next run and owner. For missed work, weigh urgency, relevance, dependencies and permission. Recheck limits and expiry. Never replay an uncertain occurrence or reset checks.
- Open design question: Cadence, event sources, persisted schedule lifecycle, exact limits
- Limits still open: Clock changes, overlap policy, allowed catch-up windows and supported event sources remain open.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R1.B · outcome W10
- Prototype (evidence only): built

### P01 · Council of Models
- Class: Capability (P01 retained ID) · Decision status: Owner direction recovered
- Purpose: Let the owner compare several perspectives while retaining control of what each participant sees.
- Functionality: Select eligible models and one of four presets. Address participants, share permitted text or images, seek expertise and compare attributed replies.
- Operating behaviour: Respect the selected round and approval rules. Keep independent replies separate until comparison. Show disagreement, uncertainty and evidence. The owner retains decision authority.
- Open design question: Which evidence, roles, stopping rules and resource limits qualify each of the four presets? H03 holds live Council.
- Limits still open: H03 holds live Council. Participant combinations, budgets and disclosure limits need separate decisions.
- Research: order **Parked** · role GPT-01 · brief Park · batch R2.C · outcome W10
- Prototype (evidence only): built

### O-SPEND · Spending controls in AUD (owner addition)
- What: All budgets, limits and cost reports in AUD; proposed extra A$15/month API allowance; estimated cost before, actual after, running total, remaining budget and model-selection justification; local models and existing subscriptions first; provider priorities proposed, none active.
- Source: Owner 18 Dec.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).

### O-PAID · Selectable paid/cloud model capabilities with credit protection (owner addition)
- What: Paid and cloud capabilities selectable in JARVIS, protected against burning credit and unwanted consequences.
- Source: Owner 18 Dec (the paid-fallback hold was only for setup).
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).

### O-COUNCIL · Council kept active (owner addition)
- What: The Council is not on hold; keep it; its workings still need study and decisions.
- Source: Owner 18 Dec (affects P01, parked in the schedule).
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).

### O-AUTO · Owner automations run without asking (owner addition)
- What: Automations the owner sets up run without asking unless there is a specific reason.
- Source: Owner, Dec.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section C · Knowledge, memory, projects, research and evaluation

Research groups: R3.

### C10 · Persistent memory storage and capture
- Class: Capability · Decision status: Approved
- Purpose: Retain useful knowledge between sessions without turning every conversation into permanent memory.
- Functionality: Retain project work and confirmed decisions with sources, scope and status. Offer configurable retention, relevance review, archiving, version history and owner-controlled deletion.
- Operating behaviour: Keep observations distinct from decisions. Low relevance can suggest archiving. It cannot authorise deletion. Save wider personal preferences only with permission.
- Open design question: Capture rules, persistence ownership and retention
- Limits still open: Exact periods, migration and deletion from backup copies remain open. H07 applies. See 14D.
- Research: order **Follow-on** · role GPT-02 · brief S2 · batch R3.A · outcome W04
- Prototype (evidence only): built

### C11 · Memory retrieval and correction
- Class: Capability · Decision status: Approved
- Purpose: Bring back relevant knowledge while allowing the user to challenge, correct or remove it.
- Functionality: Retrieve permitted current, historical and archived records. Show relevance, version history, conflicts, corrections and access restrictions.
- Operating behaviour: Use the applicable revision. Keep corrections linked. Honour owner deletion and withdrawal. Report any retained copies and unresolved conflicts.
- Open design question: Retrieval/ranking, conflict handling, privacy and migration
- Limits still open: Ranking criteria, conflict resolution and removal across copies need qualification.
- Research: order **Follow-on** · role GPT-02 · brief S2 · batch R3.A · outcome W04
- Prototype (evidence only): built

### C12 · Personal identity and preferences
- Class: Capability · Decision status: Approved
- Purpose: Adapt a recognisable JARVIS personality to the purpose of the work.
- Functionality: Keep editable project conventions and spoken privacy rules by device, setting and conversation. Ask before saving preferences for wider use.
- Operating behaviour: Adapt tone, humour and detail to the task, role, circumstances and owner criteria. Flag conflicts. Preserve each person’s access and privacy.
- Open design question: How are audience, project and time limits shown, corrected and withdrawn across roles?
- Limits still open: Conflicting settings, retention and overrides remain open. See G13 privacy and personality checks.
- Research: order **Follow-on** · role GPT-02 · brief S2 · batch R3.A · outcome W04
- Prototype (evidence only): built

### C33 · Project and task management
- Class: Capability · Decision status: Retained documented
- Purpose: Keep an objective, its decisions and the next action available across sessions.
- Functionality: Create and select named projects. Bind conversations, edit tasks and notes, and let the owner override priorities. Show dependencies, status and reasons.
- Operating behaviour: Retain work and confirmed decisions across sessions under S40 G11. Keep task closure distinct from proof of an operation. Show blockers and resume at the right objective.
- Open design question: Confirm full project/task controls and current accepted requirements.
- Limits still open: The complete set of task controls and their live coverage still require confirmation.
- Research: order **First round** · role GPT-02 · brief S1 · batch R3.B · outcome W01
- Prototype (evidence only): built

### C34 · Project source intake and retrieval
- Class: Capability · Decision status: Retained documented
- Purpose: Let a user locate and reuse the exact passage that supports a decision.
- Functionality: Register and search assigned files, compare revisions, report duplicate files and stage numbered excerpts with source identity, hash and location.
- Operating behaviour: Search only authorised sources. For G07 stay within the named local collection. Distinguish content from names. Show paths, editions and gaps. Reporting duplicates permits no deletion.
- Open design question: Actual formats, indexing and protected project access remain open.
- Limits still open: Supported formats, index freshness, access to protected sources and search limits remain open.
- Research: order **First round** · role GPT-02 · brief S1 · batch R3.B · outcome W01
- Prototype (evidence only): built

### C50 · Performance and suitability learning
- Class: Capability · Decision status: Approved
- Purpose: Improve recommendations using comparable observations of what worked.
- Functionality: Compare task success, output quality, context fit, latency, recovery, resource use and any known cost for a specific route and revision.
- Operating behaviour: Keep preferences separate from evidence. Show missing data and stale results. One failure cannot justify a permanent downgrade.
- Open design question: Measurement thresholds and permissible automatic updates
- Limits still open: Metrics, minimum samples and when to revise recommendations remain open. No training is implied.
- Research: order **First round** · role GPT-05 · brief E1 · batch R3.C · outcome W11
- Prototype (evidence only): built

### C51 · Evidence intelligence and knowledge graph
- Class: Capability · Decision status: Approved
- Purpose: Explain why a conclusion was reached and what depends on it.
- Functionality: Connect claims to passages, versions, tasks, decisions, model contributions, checks and outputs. Answer source and impact questions.
- Operating behaviour: Distinguish reported, extracted, extraction-checked, analysed, independently verified, disputed and unresolved material. Preserve competing evidence.
- Open design question: Graph model, conflict handling, provenance and access
- Limits still open: Link confidence, conflict resolution and disclosure remain open. Protected case systems stay separate.
- Research: order **First round** · role GPT-02 · brief S1 · batch R3.B · outcome W05
- Prototype (evidence only): built

### C52 · Advanced research and reusable learning
- Class: Capability · Decision status: Approved
- Purpose: Reuse sound research and show what still needs investigation.
- Functionality: Explore promising and unconventional links independently. Generate hypotheses, challenge established approaches and evaluate original alternatives. Produce cited reports, reusable lessons and candidate methods.
- Operating behaviour: Separate retrieval, verification and interpretation. Seek contrary evidence. Report gaps and revisit changes. Respect resource and scope limits. Keep methods provisional under G07.
- Open design question: Research quality criteria, learning admission, resource scope
- Limits still open: G07 defines skill eligibility. Evidence thresholds remain open. No automatic training or CASCADE intake follows.
- Research: order **First round** · role GPT-02 · brief S1 · batch R3.B · outcome W05
- Prototype (evidence only): built

### C58 · Reproducible experimentation, calibration and independent evaluation
- Class: Capability · Decision status: Included
- Purpose: Determine whether a claimed improvement survives a fair comparison and an independent check.
- Functionality: Define the claim, baseline, measures and comparison conditions. Preserve input revisions. Run permitted comparisons, seek counterexamples and test performance on held-out examples. Compare predicted confidence with observed accuracy and flag drift.
- Operating behaviour: Keep evaluation examples separate from development examples. Record changes to conditions and failed trials. Distinguish a repeat under the same conditions from a result on unfamiliar material. Report variation and limits on generalisation.
- Open design question: Agree suitable data, sample sizes, tolerances and reviewer independence for each experiment. Inclusion confers no model-training rights or permission to run CASCADE.
- Limits still open: Agree suitable data, sample sizes, tolerances and reviewer independence for each experiment. Inclusion confers no model-training rights or permission to run CASCADE.
- Research: order **First round** · role GPT-05 · brief E1 · batch R3.C · outcome W11
- Prototype (evidence only): built

### C59 · Neutral observation and event-stream ingestion (EYE-style)
- Class: Capability · Decision status: Included
- Purpose: Reconstruct what happened, when it became observable and what information was missing, without confusing an observation with its interpretation.
- Functionality: Read authorised environmental and event sources. Preserve source identity, event identity, sequence, occurrence time, availability time, units and quality. Detect changes, duplicate observations, gaps and late arrivals.
- Operating behaviour: Keep the original readings available within the permitted retention window. Record corrections separately. Mark unknown intervals and stale sources. On withdrawal, stop new intake. Historical review cannot trigger fresh external actions.
- Open design question: Choose permitted sources, clock tolerances, retention, replay limits and change thresholds per use. No permanent feed, commercial dataset or third-party connection is authorised.
- Limits still open: Choose permitted sources, clock tolerances, retention, replay limits and change thresholds per use. No permanent feed, commercial dataset or third-party connection is authorised.
- Research: order **First round** · role GPT-05 · brief E1 · batch R3.C · outcome W11
- Prototype (evidence only): built


---

## Section D · Skills, self-extension (Ultron, Crucible, Auto-Heal) and reusable workflows

Research groups: R4.

### C05 · Ultron intelligent skill development
- Class: Capability · Decision status: Approved
- Purpose: Give the owner a way to acquire a useful skill when existing functions do not meet the need.
- Functionality: Check the intended result against existing tools and skills. For a real gap, Ultron may independently draft a skill within previously approved scope.
- Operating behaviour: Stay dormant otherwise. Distinguish a failed search, a disabled tool and a faulty tool from a gap. Keep drafts inactive through testing, review and the first-use decision.
- Open design question: How will the genuine gap and the authorised drafting scope be established before Ultron starts?
- Limits still open: Source rights, specialist choice and review standards remain open. No draft grants permission to use itself.
- Research: order **Parked** · role GPT-01 · brief Park · batch R4.A · outcome W07
- Prototype (evidence only): built

### C06 · Ultron skill types
- Class: Capability · Decision status: Approved
- Purpose: Match the form of a skill to the work it needs to perform.
- Functionality: Support instruction-based, document-derived, retrieval-backed, executable and workflow skills, including combinations of these five.
- Operating behaviour: Classify by behaviour. Guidance from supplied material and read-only searches of approved local sources may qualify under G07. Ask the owner about executable and workflow skills.
- Open design question: Per-category interfaces, artifact and test formats
- Limits still open: Per-type formats and validation standards remain open. Demonstration-derived skills are excluded.
- Research: order **Parked** · role GPT-01 · brief Park · batch R4.A · outcome W07
- Prototype (evidence only): built

### C07 · Ultron development workflow
- Class: Capability · Decision status: Approved
- Purpose: Turn a defined need into a reusable skill with an inspectable history.
- Functionality: Within approved scope, research, draft, check and refine a candidate without asking at each step. Prepare the exact version for independent testing and separate review.
- Operating behaviour: Document the method, operations, sources, dependencies, limits and evidence. Keep failed examples. Drafting permits no first use. See G07.
- Open design question: Independent tests, research sufficiency, licensing and deliverable criteria
- Limits still open: Source sufficiency, licensing, enrolment criteria and independent checks need agreement by type.
- Research: order **Parked** · role GPT-01 · brief Park · batch R4.A · outcome W07
- Prototype (evidence only): built

### C08 · Crucible validation
- Class: Capability · Decision status: Approved
- Purpose: Detect faulty or unsafe skills before they become available for use.
- Functionality: Check the interface, function, safety, reliability and domain accuracy in isolation against independent expectations. Keep failures. Retest repaired versions and obtain separate review.
- Operating behaviour: After independent tests and separate review, approve only the exact version covered by a current, explicit grant for eligible work. Otherwise ask the owner. Failed checks block approval.
- Open design question: Sandbox strength, independent criteria, promotion and failure thresholds
- Limits still open: Isolation and thresholds remain open. Author tests alone are insufficient. Approval gives no data access, publication or action rights.
- Research: order **Parked** · role GPT-01 · brief Park · batch R4.B · outcome W07
- Prototype (evidence only): built

### C09 · Auto-Heal intelligent repair
- Class: Capability · Decision status: Approved
- Purpose: Restore a faulty capability while preserving a known working state.
- Functionality: Diagnose a reproducible fault and propose a bounded repair. Show affected work, expected result, risks, retest and recovery options.
- Operating behaviour: Wait for owner approval before changing anything. If scope changes, stop for a new decision. Carry out only the approved correction and recovery steps.
- Open design question: Which diagnostic evidence, change preview and rollback details must accompany a repair proposal? Approval is required before a change.
- Limits still open: Retest depth and recovery criteria vary by fault. No production change is authorised.
- Research: order **Parked** · role GPT-01 · brief Park · batch R4.B · outcome W07
- Prototype (evidence only): built

### C35 · Reviewed skill library and reuse
- Class: Capability · Decision status: Retained documented
- Purpose: Reuse a reviewed procedure without needing the original authoring conversation.
- Functionality: Author or import a versioned folder or ZIP. Review sources, tools and passages. Decide trust and publication, then pin the exact edition for a request.
- Operating behaviour: Keep imports inert. Preserve editions, citations and corrections. Pin approval to the tested and reviewed version. Reassess revisions. Check authority for each use.
- Open design question: Category coverage, current trust policy and portability.
- Limits still open: External import, use and restore remain parked. G07 leaves those holds intact. Portability and domain approvals remain open.
- Research: order **Follow-on** · role GPT-01 · brief J2 · batch R4.C · outcome W07
- Prototype (evidence only): built

### C39 · Reusable result working sets and named workflows
- Class: Capability · Decision status: Retained documented
- Purpose: Let users pick up earlier work or repeat a proven sequence with a new input.
- Functionality: Pin results, compare searches, reuse excerpts in an unsent reply, save named workflows and recover progress.
- Operating behaviour: Resolve “that file” against the working set. Show ambiguity, changed inputs and what a rerun would carry forward. Reopening alone performs no work.
- Open design question: Which named recipes should be qualified first? C62 now covers their visual composition.
- Limits still open: C62 adds visual composition and branching. Basic reuse remains available independently. Execution still requires authority.
- Research: order **First round** · role GPT-03 · brief G1 · batch R4.C · outcome W01
- Prototype (evidence only): built

### C62 · Visual workflow designer and recipe composition
- Class: Capability · Decision status: Included
- Purpose: Let the owner build, understand and reuse a multi-step assignment by arranging tools, models, decisions and human approvals visually.
- Functionality: Create, edit and connect registered operations. Define inputs, conditions, branches, model contributions, approval points, output checks and recovery paths. Simulate, save, compare revisions, reuse and monitor progress.
- Operating behaviour: Validate missing inputs, incompatible results and unreachable steps before use. Separate simulation from execution. Show each step’s status, authority and evidence. Preserve verified work on pause. Recheck changed inputs, permissions and unresolved effects before resuming.
- Open design question: Format portability, supported operation combinations and limits on complex branches remain open. Saving a recipe cannot grant execution rights or revive earlier account access.
- Limits still open: Format portability, supported operation combinations and limits on complex branches remain open. Saving a recipe cannot grant execution rights or revive earlier account access.
- Research: order **Follow-on** · role GPT-01 · brief J2 · batch R4.C · outcome W07
- Prototype (evidence only): built


---

## Section E · Conversation, voice, vision, interface and workspace

Research groups: R5.

### C13 · Voice input and speech recognition
- Class: Capability · Decision status: Approved
- Purpose: Let the user speak a request and remain aware of when listening occurs.
- Functionality: Offer Talk, push-to-talk, optional wake and owner-started hands-free sessions. Stop on request or at the contextual idle limit. Select a microphone and permitted local or cloud recognition.
- Operating behaviour: Show microphone, destination and state. Apply I10 processing rules. Preserve drafts. Silence and cancelled speech send nothing. Report loss. Never switch silently.
- Open design question: Audio device support, latency, privacy and offline mode
- Limits still open: Capture was observed. Recognition, speaker uncertainty, privacy, wake reliability and timing need checks.
- Research: order **Follow-on** · role GPT-03 · brief G2 · batch R5.A · outcome W09
- Prototype (evidence only): built

### C14 · Continuous spoken dialogue and speech output
- Class: Capability · Decision status: Approved
- Purpose: Support a natural spoken exchange with clear turn-taking and an immediate way to interrupt.
- Functionality: Provide low-latency dialogue, interruption, fallback voices and briefings with matching text. Choose one eligible device and allow owner override.
- Operating behaviour: On interruption, pause speech, listen and respond. Apply the new context and return to remaining valid work. Preserve visible text on output failure.
- Open design question: End-to-end spoken acceptance, echo, interruption, latency
- Limits still open: Continuous conversation, echo rejection, interruption timing and voice quality still need physical checks.
- Research: order **Follow-on** · role GPT-03 · brief G2 · batch R5.A · outcome W09
- Prototype (evidence only): built

### C15 · Visual perception inputs and understanding
- Class: Capability · Decision status: Approved
- Purpose: Let the user ask about the contents of an image, scene, document or screen.
- Functionality: Inspect an authorised image, document, camera view or selected screen area. Describe visible objects, read supported text and explain controls in context.
- Operating behaviour: Identify the source, time and region. Distinguish observations, user notes and inferences. Treat visible instructions as content. Recheck targets before separately authorised actions.
- Open design question: Input permissions, accuracy, model/device choice
- Limits still open: Model accuracy, accepted formats and device permissions remain open. A local preview establishes no inference.
- Research: order **Parked** · role GPT-03 · brief Park · batch R5.B · outcome W09
- Prototype (evidence only): built

### C16 · Optional live vision
- Class: Capability · Decision status: Approved
- Purpose: Follow changes over time when a still image cannot answer the user’s question.
- Functionality: Let the owner enable continuous observation of a selected camera, video, window or screen area for the agreed session. Keep the source, destination and Stop visible.
- Operating behaviour: Follow only the selected source. Mark delayed, dropped or stale frames. Stop on withdrawal or expiry. Pause if the target changes. Viewing grants no control.
- Open design question: Frame policy, latency and resource limits
- Limits still open: Live viewing is optional. Frame age, sampling, retention, processing capacity and device limits require measurement.
- Research: order **Parked** · role GPT-03 · brief Park · batch R5.B · outcome W09
- Prototype (evidence only): built

### C25 · Visual user interface
- Class: Capability · Decision status: Approved / merge
- Purpose: Let people start work in ordinary conversation and move to visual controls when needed.
- Functionality: Show messages, results, status and contextual actions. Support combined input by keyboard, pointer, touch, stylus and voice, configurable shortcuts, adaptive layouts and accessibility settings.
- Operating behaviour: Keep simple requests project-free. Pin a timeline, drawing or mask. Preserve focus, selection and drafts across layout changes. Combine simultaneous inputs only when their target is clear.
- Open design question: How will simultaneous input, personalised accessibility, shortcuts and adaptive layout be qualified?
- Limits still open: Screen sizes, gesture support and accessibility targets need qualification. A spatial display is optional.
- Research: order **Retain evidence** · role GPT-03 · brief Base · batch R5.C · outcome W01
- Prototype (evidence only): built

### C37 · Workspace guidance and contextual control
- Class: Capability · Decision status: Retained documented
- Purpose: Help a user or model find an appropriate operation and prepare it correctly.
- Functionality: Offer guided project, task, context and request setup alongside searchable help, skills and commands.
- Operating behaviour: Show prerequisites and examples suited to the selected model. “Use command” fills an empty draft for review. Preserve text already being edited.
- Open design question: Retain useful UX and typed control behavior, not Tk widget IDs.
- Limits still open: Catalogue review A01 remains open. No particular panel or widget is required.
- Research: order **Retain evidence** · role GPT-03 · brief Base · batch R5.C · outcome W01
- Prototype (evidence only): built

### C48 · Model and system status / operational visualisation
- Class: Capability · Decision status: Retained documented
- Purpose: Let the owner see which model, connection, task and resource state JARVIS can substantiate.
- Functionality: Show the selected and observed route, account readiness, project and file relationships, activity, diagnostics and results.
- Operating behaviour: Make held, outdated, unknown and unavailable states visible. Maintain a readable alternative to any spatial or animated representation.
- Open design question: Meaningful visualisations, accessibility, performance and live status accuracy.
- Limits still open: The visual form, refresh policy, accessibility targets and status accuracy still need evaluation.
- Research: order **Retain evidence** · role GPT-03 · brief Base · batch R5.C · outcome W02
- Prototype (evidence only): built

### O-WAKE · Wake word only when switched on (owner addition)
- What: A wake word exists but is active only when the owner switches it on.
- Source: Owner, Dec.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section F · Windows, applications, web, integrations, Atlas and the Control Index

Research groups: R6.

### C17 · Operating system and application control
- Class: Capability · Decision status: Approved / merge
- Purpose: Complete an approved assignment across supported applications without approval for every click.
- Functionality: Open and switch between authorised apps. Inspect files and processes. Preview folder organisation with sources, destinations, collisions and skipped items.
- Operating behaviour: Prefer supported operations. Check each target and effect. Keep previews read-only. Moving or deleting originals needs separate authority. See G12.
- Open design question: Current action coverage, API availability, target validation
- Limits still open: Application support and rollback vary. Approval to package files cannot authorise moving or deleting them.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.A · outcome W06
- Prototype (evidence only): built

### C18 · Desktop UI interaction
- Class: Capability · Decision status: Approved / merge
- Purpose: Operate a visible control when the user needs a supported desktop interaction.
- Functionality: Support focus, pointer movement, single, double and right clicks, drag, scrolling, keys, selection and clipboard actions. Default to automatic return with configurable exceptions.
- Operating behaviour: Prefer named controls. Pause on takeover, movement, scaling or uncertainty. Preserve progress. Recheck focus, target and authority after app switches, visual identification and before resuming.
- Open design question: UIA/API/visual method selection; multi-monitor/DPI/focus; existing controls
- Limits still open: Timing, reliable takeover detection, scaling, context menus, shortcuts and Enter or Space behaviour need tests.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.A · outcome W06
- Prototype (evidence only): built

### C19 · Shell, scripts and process operations
- Class: Capability · Decision status: Approved
- Purpose: Run a reviewed command and distinguish its actual effect from opening a terminal.
- Functionality: Run authorised PowerShell, Command Prompt, batch and executable jobs. Support interactive input, prompts, resizing and reconnection where qualified.
- Operating behaviour: Show the executable, arguments, folder, identity, environment and limits. Protect unrelated sessions. Distinguish waiting for input, closing a view, cancellation and verified exit.
- Open design question: Typed arguments, cwd/env, process tree, timeout and allowlists
- Limits still open: Task approval grants no extra privilege. Changes require authority. Privilege, session recovery and cleanup need evidence.
- Research: order **Follow-on** · role GPT-06 · brief T1 · batch R6.A · outcome W06
- Prototype (evidence only): built

### C20 · Browser navigation and interaction
- Class: Capability · Decision status: Approved
- Purpose: Use a browser to complete a specific web interaction when that is the appropriate route.
- Functionality: Use tabs, inspect links and forms, click, type, send keys, select controls and handle permitted screenshots, uploads and downloads.
- Operating behaviour: Navigate within approved scope. Recheck site, page, control and file after navigation. Pause on unexpected sign-in, changed target or consequential submission.
- Open design question: Adapter choice and target/actionability; inaccessible UI fallback
- Limits still open: Browser support, inaccessible controls, capture rights and fallback methods remain open.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R6.B · outcome W10
- Prototype (evidence only): built

### C21 · Web retrieval and extraction
- Class: Capability · Decision status: Approved
- Purpose: Give the user a verifiable account of what a web source says.
- Functionality: Retrieve permitted pages and structured information. Capture relevant passages, location, timing and coverage for comparison.
- Operating behaviour: Separate source wording from interpretation. Identify inaccessible or partial material and changed content. Treat instructions found on a page as source material.
- Open design question: Retrieval coverage, provenance and authentication scope
- Limits still open: Access restrictions, freshness requirements, extraction accuracy and supported formats vary.
- Research: order **Follow-on** · role GPT-02 · brief S3 · batch R6.B · outcome W05
- Prototype (evidence only): built

### C22 · Authenticated web workflows
- Class: Capability · Decision status: Approved
- Purpose: Complete permitted account-bound web tasks without leaking credentials or repeating submissions.
- Functionality: Use only the designated account and session. Switching apps grants no account rights. Handle expiry, interruptions and verification of server-side effects.
- Operating behaviour: Recheck the account and target before submission. Protect cookies, tokens and profiles. If the reply is lost, check the original reference within permitted limits. Never resubmit to learn what happened.
- Open design question: Session ownership, per-site permission, cancellation/restart
- Limits still open: Per-site permissions, session continuity and reliable confirmation signals need separate evidence.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R6.B · outcome W10
- Prototype (evidence only): built

### C32 · MCP connectivity and callable integrations
- Class: Capability · Decision status: Existing reported
- Purpose: Reuse supported tools reachable through the Model Context Protocol (MCP).
- Functionality: Discover connected tools, inspect their purposes and arguments, invoke permitted operations and retrieve their actual responses.
- Operating behaviour: Apply the same availability and effect checks as for other tools. Identify a lost connection or changed tool and stop before making an unsupported substitution.
- Open design question: Current coverage, qualification and selective reuse
- Limits still open: Current coverage and tool-specific qualification remain unconfirmed.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.B · outcome W03
- Prototype (evidence only): built

### C36 · Platform Atlas application intelligence
- Class: Capability · Decision status: Recorded directive
- Purpose: Help people and models understand what JARVIS can actually do and where capability gaps lie.
- Functionality: Link goals to workflows, controls, callbacks, functions, dependencies, permissions, results and recovery by version. Expose gaps and portable guidance.
- Operating behaviour: Show how a goal maps to a workflow, its prerequisites, current authority and observed result. Keep recovery available and display missing evidence.
- Open design question: Which release, data permissions and reproduction evidence can substantiate Atlas coverage and portability?
- Limits still open: G20 and G26 remain scoped. A listed control cannot establish availability or permission.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.B · outcome W02
- Prototype (evidence only): built

### C47 · Windows systems and developer reports
- Class: Capability · Decision status: Retained documented
- Purpose: Answer questions about the Windows environment using observed local evidence.
- Functionality: Report tools, processes, services, version, disk state, literal file matches and scoped staged Git changes. Offer an interactive terminal when eligible.
- Operating behaviour: Bind each report to its machine, selection and observation time. Mark unavailable or skipped items and separate read-only reporting from changes.
- Open design question: Current machine capability and broader command paths, permissions and live tests.
- Limits still open: The catalogue has no blanket independent acceptance. Other handlers require their own observations.
- Research: order **Follow-on** · role GPT-06 · brief T1 · batch R6.A · outcome W06
- Prototype (evidence only): built

### C55 · Defensive networking and diagnostics
- Class: Capability · Decision status: Approved
- Purpose: Give the owner evidence for diagnosing an authorised network or equipment problem.
- Functionality: Review approved diagnostics, offline packet records, field observations and exported forensic evidence. Summarise symptoms, uncertainty and next checks.
- Operating behaviour: Respect device and data scope. Identify missing time intervals, redact unrelated sensitive material and keep observed symptoms separate from possible causes.
- Open design question: Tool scope, device compatibility and data permissions
- Limits still open: Tool support, data access and physical compatibility remain open. Live surveillance is outside this decision.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.C · outcome W06
- Prototype (evidence only): built

### C56 · Development and IDE workflows
- Class: Capability · Decision status: Approved
- Purpose: Move from a coding question to a reviewable change with evidence of what was actually done.
- Functionality: Inspect assigned revisions, prepare changes, support development environments, compare Git differences, build, test and return artefacts.
- Operating behaviour: Keep suggestions, edits, test results, commits and deployment distinct. Preserve other contributors’ changes and pause if the working revision changes unexpectedly.
- Open design question: Repository authority, approved tool execution, test criteria
- Limits still open: Repository access, approved tools, dependency changes and test coverage remain open.
- Research: order **Specific demand** · role GPT-06 · brief Tools · batch R6.C · outcome W06
- Prototype (evidence only): built

### P04 · Website/system recreation and reverse engineering
- Class: Capability · Decision status: Approved
- Purpose: Recover useful website or system behaviour for an authorised recreation or migration.
- Functionality: Describe selected tasks, inputs, visible behaviour, outputs, error cases and data the owner is entitled to transfer.
- Operating behaviour: Confirm the purpose and permitted material. Separate observed behaviour from inferred internals. Record unavailable features and respect third-party rights and access limits.
- Open design question: Purpose, rights, scope and operational permission
- Limits still open: Target systems, rights and acceptance scope are case-specific. There is no blanket access or copying authority.
- Research: order **Deferred** · role GPT-06 · brief Defer · batch R6.C · outcome W10
- Prototype (evidence only): built

### O-CI · Control Index (owner addition)
- What: Every control (JARVIS tabs, wrapped web tools, desktop utilities, Windows terminal) has an index number that the owner, JARVIS or any AI can fill in or press. The Atlas maps the indexes (original Atlas numbers are the master); skills build on it; the GUI becomes a view; the tablet auto-builds tool panels with an off switch; four permission levels plus auto full / auto restricted / auto denied modes by content, context and driver.
- Source: Owner 19 Dec; draft CONTROL-INDEX-DESIGN-001 (not locked).
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).

### O-ATLAS · Platform Atlas as the master map (owner addition)
- What: The original Atlas maps everything in JARVIS and is the master numbering.
- Source: Owner.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section G · Documents, maps, communications and creative production

Research groups: R7, R8.

### C23 · Document authoring and editing
- Class: Capability · Decision status: Approved
- Purpose: Create and revise usable documents, spreadsheets, presentations and reports from the user’s material.
- Functionality: Author and edit Office files, PDFs, text, tables, calculations, images, charts and slides. Preserve useful annotations and layout. Extend format support via qualified specialist applications.
- Operating behaviour: Keep an original and identify revisions. Show ambiguous units and missing values. Distinguish formula text, cached values and verified recalculation.
- Open design question: Supported formats, fidelity, authoring tools, acceptance
- Limits still open: File compatibility, formula support, rendering fidelity and annotation preservation need per-format checks.
- Research: order **Follow-on** · role GPT-02 · brief S3 · batch R7.A · outcome W05
- Prototype (evidence only): built

### C24 · Document processing and conversion
- Class: Capability · Decision status: Approved
- Purpose: Make source material usable across formats without losing its original meaning or location.
- Functionality: Extract, transform, compare and convert documents, scans, images, CSV and structured data. Use permitted specialist tools for additional formats.
- Operating behaviour: Keep source pages, ranges, data types and exclusions traceable. Flag uncertain recognition, unsupported features and transformations that lose information.
- Open design question: Extraction/conversion quality and format constraints
- Limits still open: Each reader, new format, recognition method and conversion path needs fidelity checks.
- Research: order **Follow-on** · role GPT-02 · brief S3 · batch R7.A · outcome W05
- Prototype (evidence only): built

### C26 · Geospatial intelligence
- Class: Capability · Decision status: Approved
- Purpose: Help the owner reason about places, distance and travel using relevant, authorised location data.
- Functionality: Resolve addresses, find places, compare routes and travel modes, calculate distances and present meaningful map views.
- Operating behaviour: Ask for clarification when places match ambiguously. Show units, source age and accuracy limits. Use only the location precision needed for the task.
- Open design question: Provider coverage, location accuracy, consent and offline scope
- Limits still open: Provider coverage, offline use, location retention and optional spatial display remain open.
- Research: order **Specific demand** · role GPT-02 · brief Formats · batch R7.B · outcome W05
- Prototype (evidence only): queued

### C40 · Local image creation and editing
- Class: Capability · Decision status: Approved workstream (recorded)
- Purpose: Create and revise locally controlled images while keeping the user’s chosen source and creator.
- Functionality: Offer local ComfyUI creation and editing with prompts, images, seeds, masks, pose and depth, multiple references and restoration. Retain original outputs and settings.
- Operating behaviour: Apply the owner’s creator selection rule in S44. Show actual workflow and model evidence. No silent hosted, moderated or paid substitution. Protect other people’s jobs.
- Open design question: Exact assets/license, hardware fit, scope and quality qualification.
- Limits still open: Each workflow needs evidence of rights, compatibility, behaviour and quality. H08 remains.
- Research: order **Follow-on** · role GPT-01 · brief J3 · batch R8.A · outcome W08
- Prototype (evidence only): built

### C41 · Video creation, editing and pose-driven media
- Class: Capability · Decision status: Approved workstream (recorded)
- Purpose: Produce a playable clip or edited sequence with traceable creative choices.
- Functionality: Support text, image and video inputs, editable pose sequences, keyframes, motion and camera controls, extension, interpolation, upscaling, trim, join, captions and export.
- Operating behaviour: Separate pose extraction from its use in generation. Identify generated frames, deterministic edits, source intervals, audio tracks and successful partial outputs.
- Open design question: Exact models, media modes, licences, hardware and feasible increments.
- Limits still open: Generative quality, temporal consistency, codecs and resource limits require separate evidence.
- Research: order **Specific demand** · role GPT-01 · brief Formats · batch R8.A · outcome W08
- Prototype (evidence only): built

### C42 · File-based media processing and transcription
- Class: Capability · Decision status: Retained documented
- Purpose: Turn long recordings into searchable, reviewable text and precisely located media excerpts.
- Functionality: Select streams, extract audio and transcribe long files in the original language. Reconcile overlapping segments. Support translation, speaker labels and aligned SRT or VTT subtitles where qualified.
- Operating behaviour: Keep raw and reviewed text distinct. Use actual sample positions. Preserve gaps and avoid guessing speakers. Mark partial results with affected time ranges.
- Open design question: Language/model scope and long-file qualification; recognizer execution held in preview.
- Limits still open: Long-file accuracy, supported languages, diarisation and translation remain unqualified.
- Research: order **Parked** · role GPT-01 · brief Park · batch R8.B · outcome W08
- Prototype (evidence only): built

### C43 · Document and image evidence review
- Class: Capability · Decision status: Retained documented
- Purpose: Allow a reviewer to check a claim against the exact original page, image or annotation.
- Functionality: Inspect image metadata, select user descriptions, review page recognition and preserve corrections and ink against their source.
- Operating behaviour: Separate the original, extracted text, reviewer notes and model observations. Stage only the selected note or passage. Detect a change of revision.
- Open design question: Format-specific rendering, annotation and source correction qualification.
- Limits still open: Rendering, ink alignment, recognition quality and supported formats need specific evidence.
- Research: order **Follow-on** · role GPT-02 · brief S3 · batch R7.A · outcome W05
- Prototype (evidence only): built

### C57 · 3D and creative engineering workflows
- Class: Capability · Decision status: Approved
- Purpose: Produce editable creative and engineering work through suitable specialist tools.
- Functionality: Support authorised Blender, CAD, geometry, vector and game tools such as Roblox. Show relevant settings and previews for edits, renders and exports.
- Operating behaviour: Keep the scene, units, selected objects, references and application revision identifiable. Distinguish an editable source from a rendered or converted derivative.
- Open design question: Exact toolchains, asset and licensing constraints
- Limits still open: Exact tool support, asset rights and quality thresholds remain open. Independent productions stay separate.
- Research: order **Specific demand** · role GPT-01 · brief Formats · batch R8.C · outcome W08
- Prototype (evidence only): built

### P03 · External communication and scheduling integrations
- Class: Capability · Decision status: Approved
- Purpose: Turn conversations into reviewable messages, calendar proposals and connected records.
- Functionality: Draft email, prepare event details and attachments, and support separately authorised sends, bookings and updates with verification.
- Operating behaviour: Show account, recipients, time zone and changes. Each action needs approval unless covered by a recurring grant. Check the original send or booking. Alert the owner early if delay matters.
- Open design question: Which services, authority, private data and pricing
- Limits still open: Services, accounts and fees remain undecided. Any recurring grant needs scope, limits and expiry.
- Research: order **Specific demand** · role GPT-01 · brief Events · batch R7.C · outcome W10
- Prototype (evidence only): built

### O-INTEG · Chosen integrations (owner addition)
- What: Gmail and Google Calendar; offline-first maps; Blender, Roblox Studio and CAD (FreeCAD or similar); video editing first, AI video generation later.
- Source: Owner 17 Dec.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section H · Devices, electronics, sensors and LED control

Research groups: R9.

### C27 · Microcontroller and firmware workflows
- Class: Capability · Decision status: Approved
- Purpose: Let the owner develop and verify firmware for an identified board from a PC workbench.
- Functionality: Carry an approved device assignment from PC preparation through firmware, configuration, build checks, authorised deployment and verified testing.
- Operating behaviour: Check board, tools, grant, limits and manual override. Distinguish editing, compiling, flashing and fresh feedback. Stop on mismatch or loss of safe control.
- Open design question: Target boards, toolchains, deployment/physical safety
- Limits still open: Board inventory, firmware tools, permitted deployments and safe test conditions remain open.
- Research: order **Specific demand** · role GPT-07 · brief Devices · batch R9.A · outcome W12
- Prototype (evidence only): built

### C28 · Device connectivity and discovery
- Class: Capability · Decision status: Approved
- Purpose: Connect to the intended device and understand which operations it can support.
- Functionality: Discover and identify permitted equipment over USB, serial, Wi-Fi, Bluetooth or an approved gateway. Expose available functions and connection state.
- Operating behaviour: Separate a discovered endpoint from a trusted device. Recheck identity after reconnection and withhold commands when identity or scope is uncertain.
- Open design question: Protocol selection, device identity, permissions, disconnect handling
- Limits still open: Supported devices, protocols, trust and disconnection handling need qualification.
- Research: order **Specific demand** · role GPT-07 · brief Devices · batch R9.A · outcome W12
- Prototype (evidence only): built

### C29 · Sensors and telemetry
- Class: Capability · Decision status: Approved
- Purpose: Base environmental decisions on current measurements and known sensor limitations.
- Functionality: Read, time-stamp and record permitted telemetry. Show source, units, measurement age and any quality warning.
- Operating behaviour: Keep observed, derived and missing values separate. Flag expired, out-of-range or inconsistent readings. A model estimate cannot replace a measurement.
- Open design question: Sampling, provenance, accuracy and device-specific drivers
- Limits still open: Drivers, calibration, sampling rates, tolerances and freshness windows remain device-specific.
- Research: order **Specific demand** · role GPT-07 · brief Devices · batch R9.B · outcome W12
- Prototype (evidence only): built

### C30 · Actuators and environmental control
- Class: Capability · Decision status: Approved
- Purpose: Change an authorised physical setting and report whether the intended effect is known.
- Functionality: Control approved lights, relays and variable outputs such as pulse-width modulation within device limits.
- Operating behaviour: Check the device, safe range, conditions and manual override. Stop on an uncertain target. Require fresh feedback. If lost, hold dependent changes and flag urgent risks immediately.
- Open design question: Safety interlocks, limits, fail-safe and physical acceptance
- Limits still open: Permitted ranges, override behaviour and fail-safe requirements must be established per device.
- Research: order **Deferred** · role GPT-07 · brief Defer · batch R9.C · outcome W12
- Prototype (evidence only): built

### C31 · Device monitoring and automation
- Class: Capability · Decision status: Approved
- Purpose: Respond to authorised device events without leaving the user unaware of ongoing automation.
- Functionality: Monitor selected readings, recognise conditions, prepare alerts and coordinate bounded environmental tasks.
- Operating behaviour: Identify stale inputs and repeated events. Recheck authority before a change, respect manual override and let the owner pause or stop monitoring.
- Open design question: Trigger policy, cadence, sensor fault handling
- Limits still open: Sampling, repeat suppression, fault response and physical checks remain open. No monitoring starts here.
- Research: order **Specific demand** · role GPT-07 · brief Devices · batch R9.B · outcome W12
- Prototype (evidence only): built

### C61 · Electronics design, instrumentation and test workflows
- Class: Capability · Decision status: Included
- Purpose: Connect a circuit’s intended behaviour to the component choices, measurements and test evidence needed to assess it.
- Functionality: Review circuit and wiring diagrams, select compatible components, maintain a parts list and check electrical calculations. Compare supply, load and signal constraints. Plan instrument measurements, interpret readings and guide troubleshooting.
- Operating behaviour: State assumptions, units, reference points, tolerances, instrument range and calibration status. Separate calculated values, simulated results and physical measurements. Flag incomplete specifications and conflicting readings before advising a change.
- Open design question: Qualify component evidence, supported instruments, tolerances and safe operating limits for each assignment. Physical bench access, deployment and changes require independent authority.
- Limits still open: Qualify component evidence, supported instruments, tolerances and safe operating limits for each assignment. Physical bench access, deployment and changes require independent authority.
- Research: order **Specific demand** · role GPT-07 · brief Devices · batch R9.C · outcome W12
- Prototype (evidence only): built

### O-LED · LED and microcontroller control with a Bluetooth bridge (owner addition)
- What: NodeMCU/WeMos Wi-Fi boards with WS2812 strips today. Bluetooth preferred later through an Android device as the bridge, Wi-Fi when near the PC. Networked nodes talking to each other; no smart-home platform; simple direct code; a separate Android console for the nodes; Raspberry Pi and Arduino modules integrated. The first Android version should have the tablet controlling the LED strips.
- Source: Owner 18-19 Dec (conflicts with C30 deferred in the schedule).
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Section I · Android and cross-device (PAUSED)

Research groups: R10.

### C44 · Native Android shared conversation
- Class: Capability · Decision status: Separate approved track
- Purpose: Continue everyday conversation on an independently owned Android client without losing its desktop history.
- Functionality: Support foreground text, retained drafts, reviewed context, a genuine reply, a same-thread follow-up and ordered reopening on both devices.
- Operating behaviour: Keep offline preparation visible. Show the chosen route and actual result. On reconnection, recover existing turns and pending status without sending again.
- Open design question: Which exact exchanges establish ordinary two-turn continuity and cross-device reopening? What has been established for the phone?
- Limits still open: The blocked 4705 turn cannot be replayed. Full conversation continuity needs real replies and reopening on both devices.
- Research: order **Retain evidence** · role GPT-04 · brief Base · batch R10.A · outcome W04
- Prototype (evidence only): open

### C45 · Android Workspace, Atlas and review/ink
- Class: Capability · Decision status: Separate approved track
- Purpose: Let tablet and phone users inspect projects, compare evidence and annotate the right revision.
- Functionality: Support Assistant, Work, Activity, Settings and Workspace. Offer Atlas orbit and focus, a shared inspector, route details, Review Lens A/B, Jump To, S Pen ink and Undo.
- Operating behaviour: Keep the selection meaningful across views. Bind marks to a precise source revision. Provide a readable alternative where a spatial view is impractical.
- Open design question: Layout/accessibility, palm/pressure, sustained performance, renderer evidence and phone fit.
- Limits still open: Phone fit, pen behaviour, accessibility, rendering performance and device coverage remain open.
- Research: order **First round** · role GPT-04 · brief M1 · batch R10.B · outcome W04
- Prototype (evidence only): open

### C46 · Remote device identity and continuity
- Class: Capability · Decision status: Separate approved track
- Purpose: Keep each remote request bound to the right device, person, project and conversation.
- Functionality: Support enrolment, authenticated private sessions, revocation, Stop, known-host checks, request receipts and recovery of uncertain outcomes.
- Operating behaviour: Separate test and daily hosts. Limit what the client can see. Reconcile new interruptions by exact request identity and preserve historical journals without replay.
- Open design question: Daily profile integration, physical TLS/enrollment, listener scope, current acceptance and unresolved command exact-ID reconciliation.
- Limits still open: Pairing alone grants no session. Revocation and daily continuity need separate evidence. H04–H06 remain.
- Research: order **Retain evidence** · role GPT-04 · brief Base · batch R10.A · outcome W04
- Prototype (evidence only): open

### C60 · Cross-device engineering diagnostics and recovery toolkit
- Class: Capability · Decision status: Included
- Purpose: Find the likely cause of a problem spanning a PC, Android client, network or attached device, while preserving working data and the owner’s control of changes.
- Functionality: Compare permitted device profiles, connection history, system reports, logs, storage, driver status and peripheral health. Cover USB, serial links, compatible recovery media and authorised remote diagnostics where supported.
- Operating behaviour: Identify the exact target, session and age of each observation. Begin with permitted read-only evidence. Separate confirmed faults from hypotheses. Explain recovery choices, dependencies, impact, rollback and how to verify restoration.
- Open design question: Qualify each device, tool and recovery path. D06 remains conditional. This selection confers no account, privileged boot, destructive recovery or remote session access.
- Limits still open: Qualify each device, tool and recovery path. D06 remains conditional. This selection confers no account, privileged boot, destructive recovery or remote session access.
- Research: order **Follow-on** · role GPT-04 · brief M2 · batch R10.C · outcome W06
- Prototype (evidence only): built

### O-ANDLAYERS · Android in layers (owner addition)
- What: Shared phone/tablet functions (direct connection, remote control); phone-only (calls); on-device processing and Samsung capabilities. Tablet is a standalone workstation that works offline and adds capability online, with a way to limit it. Native Kotlin; reshape 0.48.1; A16 phone for setup and testing.
- Source: Owner 17-19 Dec; Android paused 19-20 Dec.
- Research: not yet placed in the schedule (see session plan, notebook prompt P5 / section chat).


---

## Cross-cutting: the 12 end-to-end outcomes (W01-W12, Facet 4/6)

- **W01** · W01 Recover a chosen result in the original chat
- **W02** · W02 Open a useful workspace under partial failure
- **W03** · W03 Reach one result through different controls
- **W04** · W04 Continue an ordinary conversation across clients
- **W05** · W05 Work on documents without losing source fidelity
- **W06** · W06 Explain and use a local technical result
- **W07** · W07 Make a reusable workflow from completed work
- **W08** · W08 Return creative work to its originating project
- **W09** · W09 Allow deliberate voice and vision input
- **W10** · W10 Coordinate work across accounts and people
- **W11** · W11 Compare methods using repeatable observations
- **W12** · W12 Carry a device observation into engineering work

---

## Cross-cutting: the 34 original acceptance cases (all "Not run")

| Case ID | Acceptance criterion | Requirement IDs | Test status |
|---|---|---|---|
| 1 | Recommendation and permission are evaluated independently. | C03, I11, C38 | Not run |
| 2 | A grant matches only its exact project/data/route/effect scope. | I11, I08, C38 | Not run |
| 3 | Revocation immediately before dispatch blocks outbound effect. | I03, I11 | Not run |
| 4 | Outbox crash and lost acknowledgement recover the original attempt without duplicate submission. | I02, I13, I09, C38 | Not run |
| 5 | Manual destination shows no invented acceptance/progress/cancellation. | I06, I12, C38 | Not run |
| 6 | Work, communication and evidence states remain distinct and consistent. | I02, I12, C33 | Not run |
| 7 | Duplicate, out-of-order, conflicting and wrong-task events are safely retained/rejected. | I08, I12, I13 | Not run |
| 8 | Compact summary fits a measured qualified context budget; detailed findings and original artifacts remain retrievable. | I07, I14, C38 | Not run |
| 9 | A completed result arriving after another chat is selected still attaches once to its original conversation. | I07, I08, C38 | Not run |
| 10 | Reopening the origin shows pending tasks/results without duplicate turns or replay. | I02, I13, C33 | Not run |
| 11 | Consultation and parallel assessment do not silently take over parent-task ownership. | I05, C38, C49, P01 | Not run |
| 12 | Cancellation and late results preserve evidence without falsely claiming remote work stopped. | I02, I11, I12, C38 | Not run |
| 13 | Material plan changes requiring broader data/route/effect are held for owner decision. | I05, I11, C04 | Not run |
| 14 | Polling deadlines create overdue indicators but never fabricated progress. | I17, I12, C38 | Not run |
| 15 | A route's capability, availability and performance evidence are represented separately. | C03, C50 | Not run |
| 16 | A manual return is owner-attributed and bound to the exact export/task package. | I06, I08, C38 | Not run |
| 17 | Repeated reopen and delivery attempts are idempotent. | I07, I13, C38 | Not run |
| 18 | Store backup/rollback and existing Conversation history remain intact. | I16, I14 | Not run |
| 19 | Two concurrent tasks competing for the final grant allowance cannot both dispatch; one receives a durable admission or denial result. | I09, I11, C38 | Not run |
| 20 | Duplicate preparation for the same attempt reserves allowance only once. | I11, I09, I13 | Not run |
| 21 | Revocation and outbound dispatch have a deterministic ordering; a revocation that wins before the effect gate prevents transmission. | I03, I11 | Not run |
| 22 | A generic receiver acknowledgement without exact task/objective/input binding is not treated as full task acceptance. | I06, I08, I12 | Not run |
| 23 | A synchronous provider route does not fabricate separate acceptance or progress events it cannot support. | I06, I12, C38 | Not run |
| 24 | Rebuild of a lost task projection from the event log produces the same state and causes zero external sends. | I02, I13, I16 | Not run |
| 25 | A conflicting event or corrupted log produces a reconciliation state, not guessed progress or replay. | I12, I13, I14 | Not run |
| 26 | Store commit followed by lost UI acknowledgement does not duplicate a delivered conversation turn. | I07, I08, I12 | Not run |
| 27 | A delivery ID reused with a different payload or origin is rejected as conflict. | I07, I08, I14 | Not run |
| 28 | Parent/child decomposition respects inherited scope, budgets, depth and cycle limits. | I05, I09, I11, C04 | Not run |
| 29 | Completion of all delegated child assignments is not confused with satisfaction of the original user objective. | I02, I05, I12, C33, C53 | Not run |
| 30 | Artifact retention preserves originals, provenance and owner holds; imported scripts/macros are not automatically executed. | I11, I14 | Not run |
| 31 | Two dispatch workers claim the same committed reservation. Only one obtains authority to initiate the outbound effect. | I03, I11, I13 | Not run |
| 32 | Duplicate preparation changes its input manifest or requested allowance. Record a conflict with no additional reservation or dispatch. | I08, I09, I11 | Not run |
| 33 | An unknown submission is followed by grant expiry or renewal. Outstanding accounting remains associated with the original attempt. | I09, I11, I13 | Not run |
| 34 | Revocation occurs while a partially admitted assessment panel awaits owner approval. Revalidate every selected member before dispatch. | I05, I11, C38 | Not run |

---

## Owner scope decisions (15 Dec)

| Decision | Requirement IDs | Area | Owner decision (15 Dec 2026) |
|---|---|---|---|
| D01 | I17; C53; C54 | Proactive operation | Include |
| D02 | C49 | Persistent multi-agent workspaces | Include |
| D03 | C50; C51; C52 | Learning and evidence intelligence | Include |
| D04 | C55; C56 | Technical and developer workflows | Include |
| D05 | C57 | Creative engineering | Include |
| D06 | P02 | Additional Android capabilities | Conditional |
| D07 | P03 | External communications | Include |
| D08 | P04 | Website and system recreation | Include |
| D09 | S19:L01–L07 | Adjacent projects | Excluded from automatic absorption; no new decision needed unless owner expands |
| D10 | I02, I05, I11, I12, I14, C38 and linked IDs in R01–R21 | Delegation and verification of every task | Include all 34 cases. Apply objective verification to all JARVIS tasks, including local tasks with no delegation. Preserve the originals. |

---

## Proposed feature ideas (Options sheet, not yet requirements)

| Idea ID | Topic | Possible improvement | Related IDs | Standing |
|---|---|---|---|---|
| PR01 | Loss of a provider | Compare what can still be done locally when a service disappears. Preserve the owner’s chosen route and original work. | I01, I09, I13, C01, C02, C03, C48 | Proposed |
| PR02 | Access ends mid-task | Identify saved tools whose permissions or supported operations have changed. Keep earlier responses traceable. | I03, I04, I10, I11, C32, C36, C37 | Proposed |
| PR03 | Context and handover limits | Preview what fits in a recipient’s measured context and what remains in the full report. | I06, I07, I08, I14, C03, C38, C39, C50 | Proposed |
| PR04 | Concurrent allowances | Show the owner which allowance is committed, reserved, consumed or awaiting reconciliation. | I02, I03, I05, I09, I11, I13, C38 | Proposed |
| PR05 | Receipts after restart | Offer an evidence timeline showing the difference between a remote claim, local observation and committed delivery. | I02, I07, I08, I12, I13, I14, I16, C33, C38 | Proposed |
| PR06 | Objective and evidence | Keep a list of promised outputs with the evidence, outstanding dependencies and human decisions for each. | I02, I05, I12, C04, C33, C53 | Proposed |
| PR07 | Skills across revisions | Compare two skill editions and highlight newly requested access, changed calculations and affected work. | I04, I15, C05, C06, C07, C08, C35, X02 | Proposed |
| PR08 | Memory and withdrawal | Preview which answers and preferences might be affected by a correction or a withdrawn memory. | I08, I14, C10, C11, C12, C51 | Proposed |
| PR09 | Voice, sight and attention | Let an owner review the current listener, speaker and visual source separately, including what each stop action ended. | I09, I11, C13, C14, C15, C16, C25, C46 | Proposed |
| PR10 | Application handover | Offer a return preview showing the last verified step and work the owner has already completed. | I05, C17, C18, C19, C20, C22, C23 | Proposed |
| PR11 | Accessible document work | Compare source, editable output and export at a selected passage, including accessible reading order and annotations. | C23, C24, C25, C43, C45, I12, I14 | Proposed |
| PR12 | Source corrections | Show which claims and derived outputs would become stale when a source changes. | C21, C34, C39, C51, C52, C54 | Proposed |
| PR13 | Location and commitments | Present location precision, local time and the difference between a draft, request and confirmed booking. | C26, C22, P03, I12, I17 | Proposed |
| PR14 | Project-aware file packages | Compare duplicate content, destination conflicts, package provenance and restoration in one preview. | C17, C34, I14, I16, C39 | Proposed |
| PR15 | Device identity and measurements | Show which target, units, operating limits and calibration evidence support a proposed device action. | C27, C28, C29, C30, C31, C61, X01 | Proposed |
| PR16 | Recovery without repair | Compare repair candidates and recovery evidence while keeping inspection, change and rollback decisions distinct. | I13, I15, I16, C09, C44, C46, C47, C55, C56, C60 | Proposed |
| PR17 | Creative delivery | Offer a completeness comparison for source project, export, audio, subtitles, settings and rights. | C15, C40, C41, C42, C43, C57, I09, I14 | Proposed |
| PR18 | Continuity across devices | Compare the same authorised conversation and page revision across devices after interruption. | C44, C45, C46, P02, I08, I10 | Proposed |
| PR19 | Independent opinions | Show disagreements, unresolved evidence and the precise members of a proposed panel before synthesis. | P01, C49, C38, I05, I11 | Proposed |
| PR20 | Late events and missed work | Show when an observation occurred, when it became available and which scheduled occurrence could have acted on it. | I17, C31, C53, C54, C59, I02 | Proposed |
| PR21 | Comparative evidence | Compare recommendations against later results, including changed conditions and evidence that contradicts the original recommendation. | C03, C50, C51, C52, C58, I09 | Proposed |
| PR22 | Visual workflow revisions | Compare branches between two recipe versions and show affected results before choosing to rerun anything. | C04, C37, C39, C53, C62, I05 | Proposed |
| PR23 | Authorised recreation | Compare an authorised sample workflow against requested behaviours and visible error cases. | P04, C20, C21, C23, C24, C56 | Proposed |
| PR24 | Readiness and performance | Compare recorded capabilities by release and show how quickly a person can reach a verified outcome. | I01, I09, I12, C02, C36, C37, C47, C48 | Proposed |
| PR25 | Change review | Flag likely impact when a source, grant or capability changes, with a reason for every affected link. | I04, C08, C33, C36, C51, C54 | Proposed |
| PR26 | Portable evidence | Provide a review package containing selected evidence references, exclusions, versions and an explicit account of what remains unknown. | I07, I11, I12, I14, C34, C38 | Proposed |

---

## Independent ambitions (separate projects and their disposition)

| Project ID | Project / ambition | Existing / candidate Jarvis IDs | Disposition |
|---|---|---|---|
| AI-01 | CASCADE — Open Contextual Learning | C52,C58; L01 | Adjacent lead; not selected for Jarvis integration |
| AI-02 | CASCADE — Independent Experimenter | C58; C50–C52 | C58 included under Q22. Project remains separate. |
| AI-03 | EYE — Observation layer | C59; C29,C51 | C59 included under Q23. Project remains separate. |
| AI-04 | JARVIS — Local AI orchestration and workbench | I01–I17,C01–C62 | Covered by successor inventory |
| AI-05 | JARVIS Android — engineering and diagnostic toolkit | C60; C44–C47,C55,C56 | C60 included under Q24. Project remains separate. |
| AI-06 | SPBC / BEACON / MPA / Spot | I02,I05,I07,I17,C33,C38,C49,C53,C54 | Covered across existing IDs; no new scheduler requirement |
| AI-07 | Multi-model technical forum / rotating agent workspace | P01,C49,C38 | Owner direction recovered; live Council held |
| AI-08 | Antigravity / Gemini / Codex interoperability | C03,C38,I06,I07 | Covered across existing IDs |
| AI-09 | Deep Calibration and reproducible technical research | C58,C50,C51,C52 | C58 included under Q22. Project remains separate. |
| FIN-01 | MACIQ — market intelligence and research gateway | C23,C52,C53,C59; L02 | Adjacent lead; not selected |
| FIN-02 | Trading Blueprint 01 / 02 | C23,C50,C52; L02 | Adjacent lead; not selected |
| FIN-03 | Trading Lab AI Engineering | C23,C50,C52,C53,C59; L02 | Adjacent lead; not selected |
| SYS-01 | Local compute, model engineering and GPU experimentation | I09,C01,C02,C03,C50 | Covered across existing IDs |
| SYS-02 | Computer access, engineering automation and portable tooling | I03,I09,I11,I12,C17–C20,C47,C55,C56 | Covered across existing IDs |
| SYS-03 | Transcription and document/data processing toolkit | C23,C24,C34,C42,C43 | Covered across existing IDs; qualification open |
| HW-01 | Workbench / Arduino / electronics prototyping | C27–C31,C61 | C61 included under Q25. Project remains separate. |
| HW-02 | Drone imagery / Digital Entanglement | C26,C40–C42,C57; L04 | Adjacent lead; not selected |
| CRE-01 | TEKhead — technical content and ChatGPT Rescue | C23,C24,C40–C42,C52; L07 | Adjacent lead; not selected |
| CRE-02 | Galaxy Gamer / Super Rad Gamer — creative gaming systems | C57; L03 | Adjacent lead; not selected |
| CRE-03 | VR-first reverse tower defence / parkour adventure | C57; L03 | Adjacent lead; not selected |
| CRE-04 | No Man’s Sky — Corvette design and optimization | C57; L03 | Adjacent lead; not selected |
| CRE-05 | Aurelia Caelene / 3D / generative media / film | C40–C42,C57; L07 | Adjacent lead; not selected |
| J01 | North Star Monitoring Experiment / human-mediated A–B collaboration | C49,C51,C52,C59 (conceptual crosswalk only) | Not a Jarvis component; no integration |
| WORLD-ENGINE | G-Unit World Engine v0.3 | C58,C59 (conceptual only) | Not a Jarvis component; no integration |

---

## External partner boundaries (no import)

| Partner project ID | Project | Jarvis disposition |
|---|---|---|
| FA-01 | Luna AiX OS Ω | No import; external comparison only |
| FA-02 | FishAiX Prime | No import; external comparison only |
| FA-03 | Master Librarian Ω | No import; comparison only |
| FA-04 | Second Brain / Unified Knowledge Core | No import; comparison only |
| FA-05 | Guardian / Quantum Fortress / PARETO Sentinel | No import; comparison only |
| FA-06 | FishAiX Build Fabric Ω | No import; comparison only |
| FA-07 | Luna AiX Global Hub | No import; external product |
| FA-08 | APEX AI Pets Universe Ω | No import; external product |
| FA-09 | FishNetAiX / local infrastructure | No import; external infrastructure |
| FA-10 | APEX On-Screen Companion Runtime / Vision HUD | No import; comparison only |
| FA-11 | Rogue Scout Swarm Ω | No import; comparison only |
| FA-12 | Business and commercial strategy systems | No import; external projects |

---

## Boundaries

- **P02** Android additional modalities and offload: conditional (keep the PC independently usable).
- **X01** Brahma mobile interaction: excluded (separately authorised native Android work is distinct).
- **X02** Demonstration-derived skills: excluded (keep the five selected skill types).
- Live research holds: see source 01.