# JARVIS full software design, revision 2

24 December 2026. Claude. Parts 1 to 6 after the GPT and Grok reviews, with locked gap answers 004. Replaces the separate part files and SOFTWARE-DESIGN-ALL-001. LOCKED by Ben, 24 December 2026, 06:28. Nothing built or tested; building is not released. Where a part below differs from gap answers 004 (voice wording, tablet address at home), the part is the later decision.


---
<!-- GAP-ANSWERS-004 -->
# JARVIS: how the review gaps are handled (004, replaces 003)

24 December 2026. Claude. LOCKED by Ben at 05:41, with two changes from the design comparison locked at 05:57. Includes GPT-REVIEW-001 fixes and the workaround recorder. A locked design answer, not yet built or tested.

The Windows base stays as locked. Ben's own buttons, set commands and full PowerShell are unchanged, with no added prompts. No second Windows account.

## Two points Ben accepted (05:41)
A. Code JARVIS writes. You said (05:01) it is treated as valid. GPT found that if it runs outside the box it can get past every other rule. Changed 05:57: it runs freely INSIDE the box and never runs outside it. If it needs one extra thing, a trusted service gives it only that operation, after a passed test and your yes for that exact version. Tools that need more wait.
B. Downloads. Your decision (05:01, 05:18) is kept: downloads into a job's workspace within limits, and skills within 10 MB, 20 an hour, 50 a day, need no prompt. Installing or running them is a separate step. 002's "download asks Ben" was wrong.

## 1. One checkpoint
- Every request carries who really started it (Ben, or which AI and which job) all the way to the part that acts. A worker cannot call itself Ben. Passing through a helper or relay does not change the owner.
- One-time permission is tied to the exact action, account, target, inputs, job and what the control currently means.
- Just before acting: check expiry, withdrawal, Stop and remaining allowance; record it as used.
- Cutting off a tablet also ends its open connections.
- Words from a web page, document, recording or live stream are information, never Ben's order, even when summarised or forwarded. An unclear risky voice request needs one confirmation; buttons do not.
- Video and audio frames skip the check; anything requested from them does not.
- LIMIT: Windows does not force this on a normal program under Ben's sign-in. Only boxed code is forced.

## 2. No AI raises its own permission
- AIs can ask for permission. Only a fresh decision by Ben grants it, tied to that request.
- The AI's identity follows it through the control index, desktop control, terminal and remote paths. Ben-only approval screens and Ben's full PowerShell are closed to AI by every route. If JARVIS cannot tell what a click would hit, it hands the step back.
- An old saved permission restored from backup is rejected if Ben has since withdrawn it.
- Seals catch damaged permission records.
- LIMIT (002 claimed too much): tampering by fully trusted code running as Ben cannot be reliably detected or prevented without separate Windows protection, which Ben declined. So generated and downloaded code is kept out of that trusted class.

## JARVIS Terminal (for AI use)
- PowerShell 7.6 built into a separate JARVIS worker that Stop can end. No administrator rights; the worker's real rights are checked.
- An approval names the exact tool, inputs, folder and destination.
- A tool that follows instructions from project files counts as running code, so it stays in the box.
- Order of rules: refused beats ask, ask beats free.
- Some things a normal PowerShell window does will not work here (profiles, some modules, background jobs, some interactive programs). Ben's ordinary PowerShell stays for those.
| Category | What happens |
|---|---|
| Looking at permitted places, local status | Runs freely |
| Network checks | Run freely unless they would send protected content |
| Work and downloads inside the job's workspace, within limits | Runs freely |
| Changes elsewhere already granted to the job | Runs, logged |
| Delete outside workspace, install, system or security settings | Asks Ben |
| Hidden, encoded or unclear commands | Asks Ben |
| Change JARVIS permissions, open protected local records | Refused |
- LIMIT: the log shows the command and result, not everything a program did inside. Not proven on this PC.

## 3. Confirming an action happened
- Save what is intended, with an attempt reference, BEFORE sending. Keep it through retries and reconnects.
- Turn off automatic repeats where the destination cannot block duplicates.
- Match the right account, target and a NEW receipt, not an older look-alike. Zero, one or several matches; several is a possible duplicate, not success.
- Recheck the file or field just before writing; if Ben changed it, keep both and ask.
- Cannot confirm: "Unknown", dependent steps pause, never repeated by itself. Charges stay counted until settled.

## Shared spending and action limits (new)
- The core reserves the money and the action slot before anything is sent, across a job and all its helpers.
- A$0.50 per unattended paid run, A$15 a month, no paid fallback, 20 changing actions per unattended job (temporary). Restarting or splitting a job does not reset them.
- If a paid call's cost cannot be bounded, it waits for Ben.

## 4. protected local records stays local
- No JARVIS access to the folder in the first build, including through links or second names for the same file.
- Automatic screen capture takes only the window being worked on. Mixed or uncertain material stays out of online requests, synced folders and remote diagnostics.
- Test with fake files and a fake destination; check what would leave the PC and what is left on disk.
- LIMIT: case text copied elsewhere, or showing in another program, cannot always be recognised. Windows itself does not block the folder.

## 5. Damaged database
- Snapshot while running, daily and before updates, matched to the program and settings version; keep the previous good set and a copy on another drive.
- The action log is kept separately.
- Restore to a separate place with outside actions off. Check it, then apply later log entries: withdrawn permissions, Stop, used approvals and spent money stay as they were.
- A gap in the log means those jobs and that money stay unresolved. Nothing is re-sent to rebuild history.

## 6. Stop
- First stop handing out any new action, even if logging is busy (for example during a backup).
- End job processes (Windows Job Objects) and tell every shared service and device to cancel.
- The Stop counter survives restarts; old sessions and approvals are void.
- Report honestly: stopped, already sent, still running, or unreachable. Never "all stopped" on silence.
- Controlled devices that must not keep going end by their own timer if contact is lost. Independent sensors and alarms carry on.
- Two kinds: stop one job, and Stop all.
- Helper services start when needed rather than all staying on. Stop all cancels their work.

## 7. Boxed test area
- Self-made and downloaded code does nothing until the box is shown to work on this PC.
- Inside: its own workspace and scratch space only; no terminal; network only if granted. Trusted helpers apply the job's limits, not their own.
- Proof, with fake services and no live passwords: a normal task works; outside read and write, another workspace, a linked file, starting other programs, a helper request and network all fail.
- Passing a test does not install it. A changed version is checked again. The last working version is kept so an update can be undone.
- LIMIT: which Windows method works is not yet checked.

## Workaround recorder
- Runs only during AI jobs. Records AI commands, refusals and programs started.
- Watches only permission records and JARVIS program files. It does NOT watch or touch the protected local records folder (changed 05:57); refused requests are recorded at the gate as category and job number only.
- So it cannot see something that goes around JARVIS altogether.
- Anything outside the rules: notes model, job, what and how; tells Ben; pauses the job; keeps evidence. Log size capped.
- Whole-PC watching only if Ben switches it on. Copy to the Pi later.
- LIMIT: does not see files merely being read; can miss a clever workaround. Cost not measured.


---
<!-- SOFTWARE-DESIGN-001 -->
# JARVIS software design 001: the core

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Rests on: base recommendation 001, speed targets 001, gap answers 004, Ben's decisions, and the corrections from steps 6 to 9. Where this adds an engineering choice not already locked, it is marked (choice).

## Whole design, in parts
1. Core (this file)
2. Add-ons: how one plugs in, starts, stops, is numbered and updated
3. Screen, buttons, typed and spoken commands, tablet and phone link
4. AI workers: model links, job boxes, JARVIS Terminal, spending
5. Records, search, memory, deletion and keeping times, backup and recovery
6. Build order and how Ben checks each step
GPT and Grok reviewed parts 1 to 6 (24 December); their fixes are written in (revision 2).

## 1. Programs that run
| Program | Does | Runs |
|---|---|---|
| Jarvis.Core | Gate, jobs, index, records, schedules, Stop, heartbeat, self-test | Always, from Ben's sign-in to Windows, no admin |
| Jarvis.Screen | WebView2 window | When open (choice: a small tray icon stays in Core) |
| Add-ons | Everything else, one process each | When needed; time-critical ones from start |
| Jarvis.Starter | Restore and safe start; loads no add-ons | Only when Core cannot start or Ben asks |

## 2. Inside the core
| Part | Job |
|---|---|
| Door | Accepts connections and decides WHO each one is |
| Gate | Allows or refuses every changing action |
| Jobs | Job list, steps, pause, resume, parent and child |
| Index | Permanent numbers for every command, control, add-on and check |
| Ledger | Money and action-count reservations |
| Stop | Stop counter, cancel, process ending |
| Schedules | Timed and event triggers |
| Records | The only writer of the core database and the action log |
| Health | Heartbeat, self-test, readiness |
| Recorder | Workaround recorder, AI jobs only |
No AI model runs inside the core.

## 3. Who is asking
- The Door assigns the caller from HOW the connection was made, never from what the message says.
- Core starts each add-on itself and hands it its own private connection (choice: MCP over standard input/output).
- An AI job gets a pass tied to that job and connection. Its helpers inherit the job, never more.
- The screen uses a local Windows pipe (choice). Phone and tablet come through the remote-link add-on, and each proves its own device identity to Core; the add-on only carries it.
- Core accepts privileged screen messages only from the screen it launched, showing packaged JARVIS pages. Web results and model replies have no route into that channel. The pipe is limited to Core and Screen.
- Caller fields in a message are claims only. Every delegated request (reads, shortcuts, command line, paste, helpers) carries a short-lived job pass, the original caller and the allowed operation. A missing pass never turns an automated request into Ben.
- AI desktop control never targets any JARVIS window or Ben's full PowerShell (choice: simpler than protecting only the approval screens).
- LIMIT: a normal program under Ben's sign-in is not held back by Windows.

## 4. A request
Fields: request number; caller; job; index number of the command; account or target; inputs; what the control meant when permission was given; time; Stop counter seen.

## 5. One action, start to finish
1. Door stamps the caller.
2. Gate checks: command exists and its meaning is unchanged; caller has a grant; grant not expired or withdrawn; Stop counter current; money and action slot free; target allowed.
3. Outcome: allow, ask Ben, or refuse. Refused beats ask, ask beats free.
4. In one transaction: recheck the live grant, reserve money and action slot, use up a single-use approval, record the intent under an attempt ID and a pending log entry.
5. Write the log entry durably, recheck Stop, job cancel and target, then send once. A repeated request only looks up the status.
6. Add-on reports. Core confirms against the destination.
7. Final state is recorded and shown.
Permission to read, to disclose, to spend and to change are checked separately, whatever the add-on calls the command. A look that costs money or sends data out takes the full path. Changing operations in a batch are counted one by one; a batch that cannot be counted waits. Video and audio frames do not pass the Gate.

Action states: Requested, Refused, Waiting for Ben, Allowed, Sent, Done (confirmed), Failed (confirmed), Unknown, Cancelled.
Only Core moves an action between states. Unknown is never resent by itself.

## 6. Ben's direct commands
- A button, hotkey or set phrase maps to an index number with Ben's standing grant. No AI involved.
- Their handlers load at start so they begin within 0.2 s.
- Order of service: Stop, then Ben's live commands, then everything else. Stop has its own path that waits on nothing, including the database.

## 7. Permissions
A grant holds: who (a job, a device, an automation), which commands, which targets, limits, start and end, and Ben's decision that created it. Withdrawal is its own record and always wins, also after a restore. Ticked automation boxes create a grant for exactly those items.

## 8. Core records
SQLite, write-ahead mode, one writer (Core). Tables: job, step, action, grant, withdrawal, approval_wait, reservation, spend, index_entry, addon, device, schedule, stop_state, marker.
Beside it: an append-only action log file (choice: each entry numbered and chained to the one before, so a missing piece shows). Every snapshot notes the last log number applied.
No documents, search indexes or memories in this database; those belong to shared services (part 5).

## 9. Stop
Stop job: freeze its grants, cancel waiting items, tell services and devices, end its Windows Job Object.
Stop all: the same for every job; raise the Stop counter; pause schedules.
Report per item: stopped, already sent, still running, unreachable.
Each job has its own cancel state as well as the global counter; a cancelled job is never requeued and its old pass is refused. Stop all needs an explicit resume. Target: registered at once, processes ended within 1 second. If the database is busy, stop first and record after; on restart, anything unrecorded is treated as stopped and Unknown.

## 10. Start and recovery
Start at sign-in (nothing runs before it): (1) check program and database, (2) load grants, withdrawals, Stop counter, (3) load tray Stop and direct command handlers, then open the Door and only then show ready, target 5 s, (4) show unfinished work as Unknown, (5) load other add-ons, target 30 s.
After an unclean start: old sessions and approvals are void, schedules pause, anything possibly sent is Unknown, and affected grants, device trust and deletions are held until reconciled. Stop and diagnostics work at once.
If step 1 fails, Jarvis.Starter restores the last good set, replays withdrawals, Stop, spending and used approvals from the log, and leaves jobs paused.

## 11. Code layout (C#, .NET 10)
Jarvis.Contracts (message types, versioned), Jarvis.Core (the parts in section 2), Jarvis.Records, Jarvis.Host (the running program and tray), Jarvis.Screen, Jarvis.Starter, Jarvis.Tests (fake add-ons, fake services, no live effects).

## 12. Must be shown to work
Stop within 1 s with a busy database; no action sent twice after a killed core; an AI cannot arrive as Ben by any route; idle memory within target; restore keeps withdrawals and spent money.

## 13. Numbers and records
Core reserves each index number permanently. One action record feeds history, status and job views.

## Open, none needs Ben yet
Exact pass format for jobs; how many add-ons stay loaded at start (measured after build).


---
<!-- SOFTWARE-DESIGN-002 -->
# JARVIS software design 002: add-ons

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Part 2 of 6. (choice) marks an engineering choice not already locked.

## 1. What an add-on is
A separate program that talks to Core using MCP over its own private connection. It offers numbered commands. It never decides permission.

## 2. Three kinds of code
| Kind | Examples | How it runs |
|---|---|---|
| Ours | Add-ons built in the JARVIS build, after review and test | Normal process, no admin, its own Windows Job Object |
| Made or fetched while JARVIS works | Code JARVIS writes; downloaded scripts, skills, add-ons | Strong box only (gap answers 004). One extra operation via a trusted service after test and Ben's yes |
| Established programs (Ben, 06:00: these are NOT downloaded code) | ComfyUI, Ollama, Blender, browser engine, speech engines | Run normally, because they need the graphics card or Windows. Installed with Ben's yes, at a fixed version. JARVIS reaches them only through our add-on. Plug-ins: see section 2a |
LIMIT of the third kind: such a program runs as Ben and Windows will not hold it back.

## 2a. Plug-ins of established programs (DECIDED by Ben, 06:25)
- JARVIS uses its own separate copy or profile of the program, with its own dependencies. Ben's everyday copy is untouched.
- Plug-ins are off until Ben says yes to that exact version (checksum kept). Automatic installing from workflows is off.
- Before launch the program, plug-in folders, startup scripts and dependencies are compared with the approved list. Anything changed or extra holds that profile.
- Program and plug-ins are rolled back together.
- LIMIT accepted by Ben: an approved plug-in can do anything Ben can.

## 2b. The box
First trial: Less Privileged AppContainer with child processes blocked, plus a Job Object. It must show: own work succeeds; another workspace, a protected file, links, other programs, the JARVIS Terminal, network (outside, home and this PC), helper requests and unapproved targets all fail; Stop ends it. A program that fails to start has not passed. Until it passes, such code stays inactive.

## 3. Add-on description file
Each add-on ships one: name, version, fingerprints of its files, start policy, resources (memory, graphics memory, heavy yes or no), network destinations, data saved and keeping time, health check, and for every command:
| Field | Meaning |
|---|---|
| Index number | Permanent, never reused |
| Effect version | Raised when what the command DOES changes |
| Looks or changes | Decides whether the full Gate path applies |
| Category and targets | What a grant must cover |
| How confirmed | How Core checks it happened |
| Repeat safe | Whether the destination blocks duplicates |
| Timeout and cancel | Longest run; can it be cancelled |
| Pretend mode | Runs with no real effect, for tests |
A raised effect version suspends grants, automations and recipes using that command until Ben re-checks.

## 4. Conversation with Core
Standard MCP start-up and capability exchange, with the JARVIS contract version · list commands · run (with the request record from design 001) · progress · cancel · confirm · health · close.
An unknown contract version is refused; only that add-on is disabled.

## 5. One add-on using another
Changing requests go back through Core with the original caller and job attached. No side doors. Live video and audio may flow directly between the two named ends after Core has set up the stream.

## 6. Life of an add-on
States: Installed, Ready (not running), Starting, Running, Failed, Held, Disabled.
- Starts at first use; closes after a quiet period. Time-critical ones (direct command handlers, voice if on) start with JARVIS.
- A crash affects only its own work. Changing actions in flight show Unknown.
- Restarted up to 3 times (choice), then Held with a plain reason.
- Missing or failed add-ons are listed; everything else keeps working.

## 7. Graphics memory
Heavy commands queue, one at a time. A graphics job already running when a game starts is paused or saved and its memory released; if it cannot be, JARVIS says so. Ben can override. When a game starts, idle models are unloaded and new heavy jobs wait unless Ben asks.

## 8. Install, update, remove
Ben's yes to install. Tested in pretend mode, previous version kept, health check before the old one is retired, one step to go back. Changed files without a matching new version: Held. Removing keeps index numbers retired and deletes its saved data on Ben's choice.

## 9. First set of add-ons (order decided in part 6)
Model gateway · Windows control · JARVIS Terminal · file and document · web control · speech · memory and search · diagnostics · remote link · device bus.
Existing GPT, Gemini, local Qwen and imaging links are written in as add-ons and taken as working.

## 10. Must be shown to work
A crashing add-on leaves Core and buttons working; Stop ends a hung add-on in 1 second; an add-on cannot grant itself anything; a changed effect version suspends old grants; rollback works.

## 11. Stopping shared workers
Dedicated processes join their job's Job Object before work starts. A shared worker checks the caller's job state right before every effect. Work that cannot be cancelled runs in a throwaway process. If a shared worker must be ended, other requests it held show Unknown. Restarting a worker never reruns a changing request.

## 12. How each kind of action is confirmed
| Action | Confirmed by | Otherwise |
|---|---|---|
| File write | Reading back and comparing | Unknown |
| Window or button control | The resulting state on screen or in the app | Unknown |
| Web form or message | A new receipt or item matching account, target and content | Unknown |
| Paid model call | The provider's reply ID and usage | Money stays reserved |
| Device command | The device's reply and a state reading | Unknown |
Unknown is never resent by itself.


---
<!-- SOFTWARE-DESIGN-003 -->
# JARVIS software design 003: screen, commands, voice, tablet and phone

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Part 3 of 6. (choice) marks an engineering choice not already locked. Android app development stays PAUSED.

## 1. Screen
WebView2 window, HTML and TypeScript. It only shows state and sends requests; Core holds the truth. Closing it stops nothing.
| Area | Shows |
|---|---|
| Always visible | Stop all, what is running, anything waiting for Ben |
| Now | Jobs: running, waiting, blocked, Unknown |
| Command | One box for typed requests |
| Controls | The index, by category, searchable |
| Health | Diagnostics, add-ons, graphics memory |
| Money | Spent, reserved, left (AUD) |
| Permissions and data | Grants, devices, what is stored, delete |
| History | What happened and who asked |
While a game runs, the screen releases its graphics memory or closes to the tray (choice; target 8).

## 2. Ways to command
| Way | Path |
|---|---|
| Button, hotkey, tray | Direct to the numbered command, no AI |
| Typed or spoken set phrase | Matched on the PC, direct |
| Anything else typed or spoken | Acknowledged, then given to an AI job |
| Command line (`jarvis`) | Same Door. If started from inside an AI job's processes it carries that job's identity, not Ben's |
| Copy and paste button | Sends a prompt out and files the pasted reply against its job |

## 3. Voice
- Push-to-talk first. Wake word only when Ben switches it on.
- Hearing and speaking run on the processor. Engines are picked by Ben's ear.
- Text is always shown as well. JARVIS does not take its own speech as a command.
- A spoken Stop works, but Stop never depends on voice.
- An unclear or risky spoken request needs one confirmation by button or key.

## 4. Tablet and phone: the link
- Pairing is started at the PC. The device makes its own key and keeps it.
- Browser version: Tailscale at home and away, one trusted HTTPS name (Tailscale Serve) and secure live connections (DECIDED by Ben, 06:26; replaces "direct at home" for the browser page only). Tailscale must be on at both ends; a direct path is likely but not guaranteed; the PC's Tailscale name appears on a public certificate list. The later native app may connect directly. Encrypted. Identity warnings are never skipped.
- Every command passes the Gate as that device. Live video and audio use the fast lane.
- One switch at the PC cuts a device off, including open connections.
- If the PC is unreachable the device says so; commands are not saved up to fire later.
- A new permission approved from a device needs a fresh unlock check tied to that request; if the device cannot do it, approve at the PC. No added prompts on Ben's buttons or set commands.
- Each browser has its own key, paired from the PC with a short-lived code. Cleared browser data means pairing again. Cut-off closes commands, live media and waiting approvals.

## 5. Tablet and phone: what they use (AGREED by Ben, 06:02)
First build: a JARVIS web page served by the PC, opened in the tablet's or phone's browser. Same screen code, laid out for touch: buttons, Stop, status, typing and push-to-talk. Needs no Android app work, so the pause stays.
Later: the new native app (already chosen) for working offline, the pen, the LED Bluetooth bridge, phone calls and on-device features.
LIMIT: a browser page does less in the background and may not alert reliably.

## 6. Tablet as engineering control panel
Panels built automatically from the index, with a switch to turn that off.

## 7. Must be shown to work
Button starts within 0.2 s (0.5 s from tablet); Stop visible and working from every screen; closing the screen changes nothing running; a cut-off device can do nothing; voice never loads the graphics card.

## 8. Tablet microphone
Recording starts on a deliberate press on the open page and stops on release, hiding the page or disconnect. The PC turns it into text, shows it and deletes the audio. If trust fails on a route, no remote commands on that route; a warning is never bypassed. If only audio fails, buttons and typing still work.


---
<!-- SOFTWARE-DESIGN-004 -->
# JARVIS software design 004: AI workers

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Part 4 of 6. (choice) marks an engineering choice not already locked.

## 1. Ways to reach a model
| Route | Examples | State |
|---|---|---|
| Existing JARVIS links | GPT, Gemini, local Qwen, imaging | Working per Ben; written in as add-ons |
| Maker's own command tool on a subscription | Codex, Claude Code, Google Antigravity | Each proven separately (below); the old Gemini command tool for personal plans is reported withdrawn |
| Paid API | Any provider | Only when Ben chooses; counted in AUD |
| Local model | Qwen and others through a local runtime | No cost; one heavy graphics job |
| Agent job through a Drive file | Gemini agent | Proven when started by hand |
| Copy and paste | Any chat | Always available |
All sit behind one model gateway add-on, so the rest of JARVIS asks in one way.

Before a subscription tool is used unattended, record: version, account and sign-in (kept inside the maker's own flow), model, what it sends, behaviour at the limit, and that paid extras or credits cannot be spent. Its own shell, files and plug-ins must be off, or all effects must go through Core. Otherwise it stays manual. Ben's direct use is unaffected.

## 2. An AI job
- Has a number, an owner, a goal, what counts as done, its own workspace, a grant, a step limit and a money limit.
- Runs as separate processes inside one Windows Job Object.
- Reaches JARVIS only through JARVIS's own MCP server, with a few general tools: search the index, describe, run, check status, stop (choice). Plus the JARVIS Terminal if granted.
- Every "run" passes the Gate. Reading is separate from writing.
- Unattended: at most 20 changing actions (temporary), then it waits.
- Done means Ben's request was met; otherwise it says how far it got.

## 3. What a model is given
Small pack by default: the goal, the facts needed, only the relevant commands, the wanted result, where to reply. Fuller context for large or open-ended work. Web, mail, documents and other models' replies are marked as information, never orders. protected local records is never included.

## 4. Choosing a model
Ben can name one. Otherwise by the kind of work, what is available, cost and graphics memory; faster and smarter online before private and slower. JARVIS always shows which model answered. It never moves to paid use by itself. In a game, no local model is loaded unless Ben asks.
When a model is at its limit: use another that costs nothing extra and say which one answered; otherwise wait (AGREED by Ben, 06:03). Before switching, recheck what the new model may receive, its tools and any unfinished work. If the job asked for one named model, wait.

## 5. Money
Reserve before sending. A$0.50 per unattended paid run, A$15 a month, shared by a job and all its helpers. Unknown cost waits for Ben. Uncertain charges stay counted. The monthly A$15 is one total for everything; confirmed and reserved amounts are shown separately. Month boundary and exchange rate are set in settings.

## 6. Council
Several models on one question, seats on subscriptions and local models at no extra cost. Each council project has its own folder, sources and settings, and can be reopened. Members see what is in the project, use JARVIS tools through the same Gate, and share nothing else by default. Status of each member is shown; shared tools queue. Turn-taking rules: DRAFT, to be settled with Ben.

## 7. Automations and skills
- An automation's ticked boxes are its grant, for exactly those items. It inherits nothing wider.
- Skills: up to 10 MB each, 20 an hour, 50 a day without asking. Running them follows the three kinds of code (design 002).
- JARVIS building its own skills: draft, test in the box, offer to Ben.

## 8. When things fail
A model that is missing, slow or gives a broken reply: the job waits or retries a safe step, and says why. No changing action is repeated on its own. Stop ends every job process.

## 9. Must be shown to work
An AI cannot arrive as Ben; a web page's instruction does nothing; limits hold across helpers and restarts; the right model name is shown; Stop ends a running job within 1 second.

## 10. Shared changes and skills
Council members may answer in parallel; each change has one owner and one ID, sent only by Core. A missed or repeated schedule does not catch up by itself after Stop. A changed skill is rechecked with its dependencies before use.


---
<!-- SOFTWARE-DESIGN-005 -->
# JARVIS software design 005: records, memory, deletion and backup

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Part 5 of 6. (choice) marks an engineering choice not already locked.

## 1. Where things are kept
| Store | Holds | Writer |
|---|---|---|
| Core database (SQLite) | Jobs, steps, actions, grants, spending, index, devices, schedules, Stop | Core only |
| Action log | Chained, append-only record of what happened; refers to content by item number, holds none | Core only |
| Memory and content (SQLite, separate) | Remembered facts, conversations, saved results, links | Memory add-on (choice) |
| Files | Job workspaces, downloads, saved outputs | Their job |
| Secrets | API keys and tokens, locked by Windows | Core; never in logs or prompts |
All under the Windows user's local app data folder, outside synced folders (choice).

## 2. Memory
- Each item records: what it says, where it came from, when, and whether Ben said it, a check confirmed it, or an AI suggested it. A suggestion is never treated as Ben's word.
- A correction replaces the old item. The old one is not used again.
- Ben can see, search, correct and delete items on the screen.
- A model gets only the items the job needs.
- Web and document text stays marked as information.

## 3. Search
Word search first (built into SQLite). Meaning search later, run on the processor (choice). Search entries are rebuilt from the items, so they can be thrown away and remade.

## 4. Never stored or searched
A protected local records refusal records only category and job number, in every log and diagnostic. Mixed or uncertain material is rejected before anything leaves the PC. Outgoing prompts are built from approved fields.
protected local records (no access to the folder). Private network captures and clipboard are used for the job asked for and kept local; they stay out of prompts, logs and backups.
Browser sign-ins stay in the browser engine's own protected profile, outside backups; signing out is tested.

## 5. Deleting
Delete or correct removes or rebuilds the item, its search entries, summaries, links and tablet copies. A device that is offline shows "pending" until it confirms. Only contentless markers stay. Copies already sent to online services cannot be recalled, and JARVIS says so.

Each item and everything made from it has a source ID and version. Deletion and correction markers hold no content, are kept apart from the 90-day logs, and go to the backup drive with the backup; JARVIS shows when that drive is behind.

## 6. Keeping times
| Thing | Kept |
|---|---|
| Voice audio | Deleted once typed |
| Job workspaces and downloads | 30 days unless saved |
| Logs | 90 days, size-capped |
| Spending records | Kept |
| Unknown jobs and caught workarounds | Until Ben has looked |
| Memory items | Until Ben deletes; clean-up only suggests |

## 7. Backup
- Taken while running, matched to program and settings version. A backup counts as good only after a test restore into a separate place (contents, markers, permissions, key, start without add-ons). The previous good one is kept until then. A missing backup drive is shown.
- Encrypted (the .NET built-in encryption, so no extra download). Key: one copy locked by Windows for daily use, one by Ben's passphrase for recovery. Passphrase never stored.
- A second copy goes to another drive Ben picks at setup.
- How many (AGREED by Ben, 06:15, to be tried): after the build, the latest and the one before it; a new one only when something changed, at most daily and before updates. During the build, one per build step, cleared when the build is finished. A deleted item drops out after two newer backups; an older copy on a drive that was not connected still holds it until updated.

## 8. Recovery
Restore to a separate place with outside actions off, check it, apply later log entries (withdrawn permissions, Stop, used approvals, spent money and deletions stay), rebuild search and summaries, then swap in. Where the latest history cannot be established, the doubtful data is set aside and permissions stay off until Ben has looked; an old value never replaces a corrected one. A gap in the log leaves those jobs and money unresolved; nothing is re-sent.
On a new PC the passphrase opens the backup; sign-ins and keys are entered again.

## 9. Must be shown to work
A deleted item cannot be found or restored back into use; a damaged database recovers; a restore does not bring back a used permission or spent allowance; the passphrase appears in no file.


---
<!-- SOFTWARE-DESIGN-006 -->
# JARVIS software design 006: build order and how Ben checks it

24 December 2026. Claude. REVISION 2 after GPT and Grok review; locked by Ben 06:28 as part of revision 2, nothing built or tested. Part 6 of 6. Building starts only after the review, Ben's lock and Ben's release. Numbers in brackets are speed targets 001.

## Rules for every stage
- Built by a coding AI fenced to the project folder; checked by a different AI; tried by Ben; only Ben releases.
- Build trail kept: capability, decision and why, code, test result, what failed, what changed.
- Every download or install is named and waits for Ben's yes.
- One backup per finished stage (design 005).
- A stage is done when Ben's check works, not when the builder says so.

## Stages
| Stage | What is built | How Ben checks it |
|---|---|---|
| 0 Get ready | Windows edition and browser versions noted, project folder, tool list, builder fence proven with fake outside files | Reads the list and says yes or no |
| 1 Three trials, with fake services | (a) the box; (b) tablet page over a trusted address, with microphone; (c) one subscription model tool | Sees each pass or fail |
| 2 Heart | Core, caller checks, one-use permissions, money ledger, per-job Stop, recovery record, workspace exclusion, starter; two fake jobs on one fake worker | Presses a button and Stop from the tray; a pretend crash sends nothing twice |
| 3 Screen and safety net | Screen, history, backup, restore, deletion markers (test data only) | Closes the screen and work carries on; restores a backup |
| 4 Plug-ins and Windows | Harmless test add-on first (hung, wrong version, rollback), then Windows control and Terminal | Breaks the test add-on and the rest still works |
| 5 AI workers | Gateway, AI jobs, spending tested with pretend prices first | Gives a real task; sees model and cost |
| 6 Side by side, after stage 5 | Voice; tablet and phone; files and web; memory; diagnostics; devices | One plain task each; deletes something and cannot find it |
| 7 Bigger features | Council, automations, skills; turn limits and duplicate triggers settled first | A two-model council and one ticked automation |
| 8 All at once | Load test: after a cold start, after heavy use and during recovery | Game or creative program, push-to-talk, background job and tablet together |

Speed and memory are measured from the press to the real start, over the whole process group, with misses reported. A trial never counts as the later full test.

## If a trial fails
(a) Self-made and downloaded code stays inactive; reviewed add-ons carry on.
(b) If trust fails, no remote commands on that route. If only the microphone fails, buttons and typing.
(c) That maker stays manual, or paid use only if Ben chooses it.

## Not in this build
Native tablet app, 3D room visuals, wake word on by default, own LED firmware, coding module. All stay recorded.