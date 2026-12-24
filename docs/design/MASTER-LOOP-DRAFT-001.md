# JARVIS master loop: draft 001

24 December 2026. Claude. DRAFT for the design stage. To be checked against the needs tally (step 6). Nothing built.

## The idea
Everything that asks JARVIS to do something (button, typed or spoken words, phone, tablet, Pi, schedule, event, AI worker, MCP caller) becomes the same kind of job and goes through one sequence. JARVIS sits idle until something arrives.

## One sequence
1. **Receive.** Record who asked and from where.
2. **Resolve.** Turn it into one or more numbered actions. A button or set command already has its number, so no AI is used. Free words go to a model only to choose numbers and fill in details.
3. **Check.** Is it allowed for this caller? Within limits? Does it change something? Done already?
4. **Queue.** Order: Stop, then Ben's live commands, then everything else. One heavy graphics job at a time.
5. **Start** the add-on that owns the number, if it is not already running.
6. **Write "about to do"** (changing actions only).
7. **Run**, with progress and a Stop handle.
8. **Confirm** the result separately where possible.
9. **Record** the outcome.
10. **Reply** to the caller, then close idle add-ons.

## Lanes
- **Stop** does not wait in the queue.
- **Read-only** actions skip steps 6 and 8 and may run alongside others.
- **Fast lane** (video, camera, audio, augmented reality) is opened by one job through this sequence, then streams directly. Stop closes it.

## Outcomes
Waiting, Running, Needs you, Blocked, Stopped, Missed, Failed, Partly done, Unknown. Success: Confirmed; Nothing to do; Done another way; Sent, not confirmed; Ran but missed the point. Unknown is never retried by itself.

## Jobs made of steps
A larger job is a list of numbered actions; each step goes through steps 3 to 9. An AI worker may propose the next step but cannot skip the check. After a restart, finished steps are not run again.

## What the core holds
The loop, job list, index, permissions, records, schedules, Stop, heartbeat and self-test. Everything else is an add-on.

## Open (the tally and the full design must answer)
- How add-ons register their numbers and checks, and how a number stays the same across versions.
- How a changing action is recognised as a repeat.
- How events from devices and the Pi enter at step 1 without flooding the queue.
- How two jobs wanting the same window, file or device are kept apart.
- What an AI model is shown at step 2 when the index is large.