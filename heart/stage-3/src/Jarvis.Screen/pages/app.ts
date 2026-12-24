// The page shows what Core says and sends presses. It decides nothing and stores nothing.

interface Waiting { action: number; who: string; command: string; number: number; account: string; target: string; inputs: string; longer: boolean; cost: string | null; needsMost: boolean; why: string; at: string; paused: boolean }
interface Unknown { action: number; who: string; command: string; target: string; reason: string; at: string; reserved: string }
interface Grant { id: number; who: string; command: string; target: string; held: boolean; until: string | null; decision: string }
interface Device { id: number; name: string; cut: boolean; held: boolean; paired: string }
interface Job { id: number; name: string; state: string; reason: string; created: string; live: boolean }
interface Control { number: number; title: string; category: string; needs: string | null; box: boolean }
interface Copy { at: string; kb: number }
interface State {
  stop: { stopped: boolean; jobsPaused: boolean; counter: number };
  records: { waiting: Waiting[]; waitingCount: number; unknown: Unknown[]; unknownCount: number; grants: Grant[]; devices: Device[]; jobs: Job[]; gap: boolean; money: { spent: string; reserved: string; left: string; limit: string; run: string } };
  moneyNote: string;
  health: { number: number; check: string; ok: boolean; detail: string }[];
  controls: Control[];
  backup: { hasKey: boolean; busy: boolean; latest: Copy | null; earlier: Copy | null; fault: string; note: string; second: string | null; secondLatest: Copy | null; secondFault: string; ready: string | null };
  messages: { at: string; text: string }[];
}
interface Answer { type: "answer"; id: number; ok: boolean; text: string; data: unknown }
interface HistoryLine { at: string; what: string; who: string; result: string; detail: string }
interface Item { id: number; text: string; created: string }
type FromCore = { type: "welcome" } | { type: "gone" } | { type: "state"; state: State } | Answer;
interface Host { postMessage(message: unknown): void; addEventListener(type: "message", listener: (e: { data: FromCore }) => void): void }

const host = (window as unknown as { chrome: { webview: Host } }).chrome.webview;
const byId = (id: string) => document.getElementById(id)!;

// ---- small helpers ----

type Child = Node | string | null | false;
type Props = { class?: string; key?: string; title?: string; type?: string; placeholder?: string; value?: string; disabled?: boolean; label?: string; press?: () => void; submit?: () => void };

/** Everything shown goes in as text, never as HTML, so nothing an AI or a web page wrote can become part of the page. */
function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Props = {}, ...children: Child[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (props.class) e.className = props.class;
  if (props.title) e.title = props.title;
  if (props.label) e.setAttribute("aria-label", props.label);
  if (props.key) e.dataset.key = props.key;
  if (e instanceof HTMLInputElement) {
    e.type = props.type ?? "text"; e.placeholder = props.placeholder ?? ""; e.autocomplete = "off"; e.spellcheck = false;
    e.value = drafts.get(props.key ?? "") ?? props.value ?? "";
    // What is being typed survives a refresh. A passphrase is not kept here.
    if (props.key && props.type !== "password") e.addEventListener("input", () => drafts.set(props.key!, e.value));
  }
  if (e instanceof HTMLButtonElement) { e.type = props.submit || props.type === "submit" ? "submit" : "button"; e.disabled = props.disabled ?? false; }
  if (props.press) e.addEventListener("click", props.press);
  if (props.submit) e.addEventListener("submit", x => { x.preventDefault(); props.submit!(); });
  for (const c of children) if (c !== null && c !== false) e.append(c);
  return e;
}
const drafts = new Map<string, string>();
const field = (key: string) => document.querySelector<HTMLInputElement>(`input[data-key="${key}"]`)!;
const p = (text: string, cls = "") => h("p", { class: cls }, text);
const button = (text: string, press: () => void, cls = "", disabled = false) => h("button", { class: cls, press, disabled }, text);

/** Characters that are invisible or turn text around are shown by name, so a request cannot look like something else. */
const plain = (s: string) => s.replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f\u00ad\u061c\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]/g, c => `⟨U+${c.charCodeAt(0).toString(16).toUpperCase().padStart(4, "0")}⟩`);
const when = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? iso : d.toLocaleString("en-AU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }); };

function table(heads: string[], rows: Child[][], empty: string): Node {
  if (rows.length === 0) return p(empty, "soft");
  const cls = (i: number) => heads[i] === "No." ? "number" : heads[i] === "Time" ? "time" : heads[i] === "" ? "act" : "";
  return h("table", {}, h("thead", {}, h("tr", {}, ...heads.map((t, i) => h("th", { class: cls(i) }, t)))),
    h("tbody", {}, ...rows.map(r => h("tr", {}, ...r.map((c, i) => h("td", { class: cls(i) }, c))))));
}

// ---- talking to Core ----

let nextId = 1;
const open = new Map<number, (a: Answer) => void>();
let gone = false;

function ask(op: string, args: Record<string, string | number> = {}): Promise<Answer> {
  return new Promise(done => {
    if (gone) { say("JARVIS is closed. Nothing was sent.", false); return; }
    const id = nextId++;
    open.set(id, done);
    host.postMessage({ id, op, args });
  });
}
/** Sends and shows the answer at the bottom. */
async function act(op: string, args: Record<string, string | number> = {}): Promise<Answer> {
  const a = await ask(op, args);
  if (a.text) say(a.text, a.ok);
  return a;
}
function say(text: string, ok = true): void { const f = byId("said"); f.textContent = plain(text); f.className = ok ? "" : "bad"; }

host.addEventListener("message", e => {
  const m = e.data;
  if (m.type === "state") { state = m.state; draw(); }
  else if (m.type === "answer") { open.get(m.id)?.(m); open.delete(m.id); }
  else if (m.type === "gone") {
    gone = true;
    byId("dot").className = "dot bad"; byId("state").textContent = "JARVIS has closed. What you see is old. Open the screen again from its icon near the clock.";
    document.querySelectorAll("button").forEach(b => { b.disabled = true; });
  }
});

// ---- drawing ----

let state: State | null = null;
let area = "jobs";
const drawn = new Map<string, string>();

/** Draws a part again only when what it shows has changed, and keeps the cursor where it was. */
function part(place: HTMLElement, shown: unknown, build: (s: State) => Child[]): boolean {
  const now = JSON.stringify(shown);
  if (drawn.get(place.id) === now) return false;
  drawn.set(place.id, now);
  const at = document.activeElement instanceof HTMLInputElement && place.contains(document.activeElement) ? document.activeElement : null;
  const [key, from, to] = [at?.dataset.key, at?.selectionStart ?? null, at?.selectionEnd ?? null];
  const typed = [...place.querySelectorAll<HTMLInputElement>("input[type=password]")].map(i => [i.dataset.key, i.value] as const);
  place.replaceChildren(...build(state!).filter((c): c is Node | string => c !== null && c !== false));
  for (const [k, value] of typed) { const again = place.querySelector<HTMLInputElement>(`input[data-key="${k}"]`); if (again) again.value = value; }
  if (key) { const again = place.querySelector<HTMLInputElement>(`input[data-key="${key}"]`); if (again) { again.focus(); if (from !== null) again.setSelectionRange(from, to); } }
  return true;
}

const areas: { id: string; name: string; shows: (s: State) => unknown; build: (s: State) => Child[]; mark?: (s: State) => number }[] = [
  { id: "jobs", name: "Jobs", shows: s => [s.records.jobs, s.records.unknown, s.records.unknownCount], build: jobs, mark: s => s.records.unknownCount },
  { id: "command", name: "Command", shows: s => s.controls, build: command },
  { id: "controls", name: "Controls", shows: s => s.controls, build: controls },
  { id: "health", name: "Health", shows: s => [s.health, s.messages], build: health, mark: s => s.health.filter(x => !x.ok).length },
  { id: "money", name: "Money", shows: s => [s.records.money, s.moneyNote], build: money },
  { id: "permissions", name: "Permissions and devices", shows: s => [s.records.grants, s.records.devices], build: permissions, mark: s => held(s) },
  { id: "history", name: "History", shows: () => historyLines, build: history },
  { id: "backup", name: "Backup", shows: s => s.backup, build: backup, mark: s => s.backup.ready ? 1 : 0 },
  { id: "try", name: "Try it out", shows: () => items, build: tryOut },
];
const held = (s: State) => s.records.grants.filter(g => g.held).length + s.records.devices.filter(d => d.held && !d.cut).length;

let waitingChanged = 0;
/** While the mouse button is down nothing is drawn again: the press would be lost, or land on something else. */
let pressing = false;
const released = () => { if (pressing) { pressing = false; draw(); } };
window.addEventListener("pointerdown", () => { pressing = true; }, true);
window.addEventListener("click", () => { pressing = false; }, true);
window.addEventListener("pointerup", () => setTimeout(released), true);
window.addEventListener("pointercancel", released); window.addEventListener("blur", released);

function draw(): void {
  const s = state; if (!s || pressing) return;
  const { stopped, jobsPaused } = s.stop;
  byId("dot").className = `dot ${stopped ? "bad" : jobsPaused ? "wait" : "good"}`;
  const running = s.records.jobs.filter(j => j.state === "Running" && j.live);
  byId("state").textContent = stopped ? "Stopped. Nothing new starts until you press Resume." : jobsPaused ? "Ready. Jobs wait until you press Resume." : `Running, ${running.length} job${running.length === 1 ? "" : "s"}.`;
  byId("resume").hidden = !stopped && !jobsPaused;

  const alert = byId("alert"); alert.hidden = !s.records.gap;
  part(alert, s.records.gap, () => ["Part of the history is missing, so only you can act and nothing paid runs. ", h("button", { press: () => void act("core.accept-gap") }, "I have looked, go on")]);
  part(byId("nav"), [area, areas.map(a => a.mark?.(s) ?? 0)], () => areas.map(a => {
    const n = a.mark?.(s) ?? 0;
    const b = h("button", { press: () => show(a.id) }, a.name, n > 0 && h("span", { class: "count" }, String(n)));
    if (a.id === area) b.setAttribute("aria-current", "page");
    return b;
  }));
  part(byId("running"), running.map(j => [j.id, j.name]), () => running.length === 0 ? [p("Nothing is running.", "soft")] : running.map(j =>
    h("div", { class: "card" }, h("strong", {}, plain(j.name)), p(`Job ${j.id}`, "soft"), h("div", { class: "row" }, button("Stop", () => void act("core.stop-job", { job: j.id })), button("Pause", () => void act("core.pause-job", { job: j.id }))))));
  const rows = s.records.waiting.length + s.records.unknownCount + held(s);
  byId("count").textContent = s.records.waitingCount + s.records.unknownCount + held(s) > 0 ? String(s.records.waitingCount + s.records.unknownCount + held(s)) : "";
  if (part(byId("waiting"), [s.records.waiting, s.records.unknownCount, held(s)], () => rows === 0 ? [p("Nothing is waiting.", "soft")] : [
    ...s.records.waiting.map(waiting),
    s.records.unknownCount > 0 && h("div", { class: "card" }, p(`${s.records.unknownCount} action${s.records.unknownCount === 1 ? " has" : "s have"} an unknown end.`), h("div", { class: "row" }, button("Look", () => show("jobs")))),
    held(s) > 0 && h("div", { class: "card" }, p(`${held(s)} held permission${held(s) === 1 ? "" : "s"} or devices.`), h("div", { class: "row" }, button("Look", () => show("permissions")))),
  ])) waitingChanged = performance.now();

  const a = areas.find(x => x.id === area)!;
  part(byId("main"), [area, a.shows(s)], a.build);
}
function show(id: string): void { area = id; draw(); byId("main").scrollTop = 0; if (id === "history") void loadHistory(""); if (id === "try") void findItems(); }

/** A list that moved under the mouse must not turn a press for one item into a yes for another. */
function steady(press: () => void): void {
  if (performance.now() - waitingChanged < 600) { say("The list had just changed, so nothing was done. Look again and press once more.", false); return; }
  press();
}

function waiting(w: Waiting): Node {
  const key = `most-${w.action}`;
  return h("div", { class: "card" },
    h("strong", {}, plain(w.command)), p(`Asked by ${w.who}, ${when(w.at)}. Action ${w.action}.`, "soft"),
    w.account !== "" && h("p", { class: "text" }, `Account: ${plain(w.account)}`),
    h("p", { class: "text" }, `Target: ${plain(w.target)}`),
    w.inputs !== "" && h("div", { class: "text quote" }, plain(w.inputs)),
    w.longer && h("div", {}, p("This is only the first part.", "wait"), button("Show all of it", () => void showAll(w.action))),
    w.cost !== null && p(`Costs at most ${w.cost}.`),
    p(w.paused ? "Its job is paused. This keeps waiting; resume the job before you say yes." : `Why it waits: ${w.why}.`, w.paused ? "wait" : "soft"),
    w.needsMost && h("label", {}, "The most it may cost, in A$", h("input", { key, class: "short", placeholder: "0.20" })),
    h("div", { class: "row" },
      button("Yes", () => steady(() => void act("core.approve", { action: w.action, ...(w.needsMost ? { most: field(key).value } : {}) })), "main", w.paused),
      button("No", () => steady(() => void act("core.refuse", { action: w.action })))));
}
async function showAll(action: number): Promise<void> {
  const a = await ask("core.show-inputs", { action });
  if (!a.ok) { say(a.text, false); return; }
  const d = a.data as { target: string; inputs: string };
  const box = h("dialog", {}, h("h2", {}, `Action ${action}, all of it`), h("p", { class: "text" }, plain(d.target)), h("div", { class: "text quote" }, plain(d.inputs)), button("Close", () => box.remove()));
  document.body.append(box); box.showModal();
}

const tone = (s: string) => s === "Running" || s === "Done" ? "good" : s === "Paused" || s === "Waiting for Ben" ? "wait" : s === "Unknown" || s === "Refused" || s === "Failed" ? "bad" : "soft";

function jobs(s: State): Child[] {
  const r = s.records;
  return [
    ...(r.unknownCount === 0 ? [] : [h("h2", {}, "Unknown end: did it happen?"),
      p("JARVIS cannot tell, and never sends these again by itself. Its money stays counted until you decide.", "soft"),
      ...r.unknown.map(u => { const key = `cost-${u.action}`; return h("div", { class: "card" }, h("strong", {}, plain(u.command)), p(`Action ${u.action}, asked by ${u.who}, ${when(u.at)}. ${plain(u.reason)}`, "soft"), h("p", { class: "text" }, `Target: ${plain(u.target)}`),
        h("div", { class: "row" }, h("label", {}, "Cost to count, A$ ", h("input", { key, class: "short", value: u.reserved })),
          button("It happened", () => void act("core.settle", { action: u.action, happened: "yes", cost: field(key).value })),
          button("It did not happen", () => void act("core.settle", { action: u.action, happened: "no", cost: field(key).value })))); }),
      r.unknownCount > r.unknown.length && p(`Only the newest ${r.unknown.length} of ${r.unknownCount} are shown.`, "soft")]),
    h("h2", {}, "Jobs"),
    table(["No.", "Job", "State", ""], r.jobs.map(j => [String(j.id), h("div", {}, plain(j.name), p(`Made ${when(j.created)}`, "soft")), h("div", {}, h("span", { class: tone(j.state) }, j.state), j.reason !== "" && p(plain(j.reason), "soft")),
      h("div", {}, j.state === "Paused" && button("Resume", () => void act("core.resume-job", { job: j.id })), j.state === "Running" && button("Pause", () => void act("core.pause-job", { job: j.id })),
        (j.state === "Running" || j.state === "Paused") && button("Stop", () => void act("core.stop-job", { job: j.id })))]), "No jobs yet."),
  ];
}

const words: Record<string, string> = { job: "job number", action: "action number", permission: "permission number", device: "device number", item: "item number", happened: "yes or no", cost: "cost in A$", "[most]": "if asked, the most it may cost in A$", "[seen]": "",
  "[words]": "words to search for, if you like", "[passphrase]": "", source: "latest, earlier, second-latest, second-earlier or a file", kind: "works, asks or unclear" };
/** What a command needs, in plain words. Empty when it needs nothing. */
const needs = (c: Control) => (c.needs ?? "").split(" ").filter(w => w).map(w => words[w] ?? w).filter(w => w).join(", then ");

function command(): Child[] {
  const send = async () => { const box = field("box"); const a = await act("box", { text: box.value }); if (a.ok) { drafts.delete("box"); field("box").value = ""; } };
  return [h("h2", {}, "Command"), p("Type the number of a command, then what it needs. No AI reads this.", "soft"),
    h("form", { class: "row", submit: () => void send() }, h("input", { key: "box", label: "Command", placeholder: "Number, then what it needs" }), h("button", { class: "main", type: "submit" }, "Do it")),
    h("h3", {}, "What you can type"),
    table(["No.", "Command", "Then type"], state!.controls.filter(c => c.box).map(c => [String(c.number), c.title, needs(c) || "nothing more"]), "")];
}

function controls(s: State): Child[] {
  const list = h("div");
  const fill = () => {
    const words = (drafts.get("find-control") ?? "").toLowerCase().split(" ").filter(w => w);
    const found = s.controls.filter(c => words.every(w => `${c.number} ${c.title} ${c.category}`.toLowerCase().includes(w)));
    const groups = [...new Set(found.map(c => c.category))];
    list.replaceChildren(...groups.flatMap(g => [h("h3", {}, g), table(["No.", "Name", ""], found.filter(c => c.category === g).map(c => [String(c.number), c.title,
      c.box && button(needs(c) ? "Type it" : "Do it", () => { if (!needs(c)) { void act("box", { text: String(c.number) }); return; } drafts.set("box", `${c.number} `); show("command"); field("box").focus(); })]), "")]));
    if (found.length === 0) list.replaceChildren(p("Nothing fits those words.", "soft"));
  };
  const box = h("input", { key: "find-control", label: "Search controls", placeholder: "Search by name, number or category" });
  box.addEventListener("input", fill); fill();
  return [h("h2", {}, "Controls"), p("Every number is permanent and never used for something else.", "soft"), h("div", { class: "row" }, box), list];
}

function health(s: State): Child[] {
  return [h("div", { class: "row" }, h("h2", {}, "Health"), button("Check now", () => void act("core.health"))),
    table(["No.", "Check", "State", "Detail"], s.health.map(x => [String(x.number), x.check, h("span", { class: x.ok ? "good" : "wait" }, x.ok ? "Fine" : "Look"), plain(x.detail)]), "The first check is running."),
    h("h3", {}, "Messages since the start"), table(["Time", "Message"], s.messages.map(m => [when(m.at), plain(m.text)]), "None.")];
}

function money(s: State): Child[] {
  const m = s.records.money; const box = (name: string, v: string) => h("div", {}, h("span", { class: "soft" }, name), h("strong", {}, v));
  return [h("h2", {}, "Money this month"), p("Pretend money in this stage.", "soft"), h("div", { class: "sum" }, box("Spent", m.spent), box("Reserved", m.reserved), box("Left", m.left)),
    p(`Limits: ${m.limit} a month, ${m.run} for a job that runs without you.`), s.moneyNote !== "" && p(s.moneyNote, "wait")];
}

function permissions(s: State): Child[] {
  return [h("h2", {}, "Permissions"),
    table(["No.", "Who", "May do", "State", ""], s.records.grants.map(g => [String(g.id), g.who, h("div", {}, plain(g.command), p(`Target: ${g.target === "*" ? "any" : plain(g.target)}`, "soft")),
      h("div", {}, h("span", { class: g.held ? "wait" : "good" }, g.held ? "Held until you look" : "In use"), g.until !== null && p(`Until ${when(g.until)}`, "soft")),
      h("div", {}, g.held && button("Release", () => void act("core.release-permission", { permission: g.id })), button("Withdraw", () => void act("core.withdraw", { permission: g.id })))]), "No permissions."),
    h("h2", {}, "Devices"),
    table(["No.", "Device", "State", ""], s.records.devices.map(d => [String(d.id), h("div", {}, plain(d.name), p(`Paired ${when(d.paired)}`, "soft")), h("span", { class: d.cut ? "bad" : d.held ? "wait" : "good" }, d.cut ? "Cut off" : d.held ? "Held until you look" : "Trusted"),
      h("div", {}, d.held && !d.cut && button("Release", () => void act("core.release-device", { device: d.id })), !d.cut && button("Cut off", () => void act("core.cut-off", { device: d.id })))]), "No devices. Pairing a tablet comes in a later stage.")];
}

let historyLines: HistoryLine[] | null = null;
async function loadHistory(words: string): Promise<void> { const a = await ask("core.history", { words }); if (a.ok) { historyLines = a.data as HistoryLine[]; draw(); } else say(a.text, false); }
function history(): Child[] {
  return [h("h2", {}, "History"), p("What happened and who asked, newest first.", "soft"),
    h("form", { class: "row", submit: () => void loadHistory(field("find-history").value) }, h("input", { key: "find-history", label: "Search history", placeholder: "Search" }), h("button", { type: "submit" }, "Show")),
    historyLines === null ? p("Loading…", "soft") : table(["Time", "What", "Who", "Result", "Detail"], historyLines.map(l => [when(l.at), plain(l.what), plain(l.who), h("span", { class: tone(l.result) }, l.result), h("div", { class: "text" }, plain(l.detail))]), "Nothing found."),
    historyLines !== null && historyLines.length >= 300 && p("Only the newest 300 are shown. Search to find older ones.", "soft")];
}

let needPassphrase = "";
async function check(source: string): Promise<void> {
  const box = document.querySelector<HTMLInputElement>('input[data-key="open-pass"]');
  const passphrase = box?.value ?? "";
  if (box) box.value = "";
  say("Opening and checking the backup…");
  const a = await act("core.check-backup", { source, ...(passphrase ? { passphrase } : {}) });
  const need = !a.ok && (a.data as { needPassphrase?: boolean } | null)?.needPassphrase === true;
  needPassphrase = need || (!a.ok && passphrase !== "") ? source : "";
  drawn.delete("main"); draw();
}
async function setPassphrase(): Promise<void> {
  const [one, two] = [field("pass-1"), field("pass-2")];
  if (one.value !== two.value) { say("The two are not the same. Type them again.", false); return; }
  const passphrase = one.value; one.value = two.value = "";
  say("Making a backup and testing it…");
  await act("core.set-passphrase", { passphrase });
}
function backup(s: State): Child[] {
  const b = s.backup;
  const line = (name: string, c: Copy | null, source: string): Child[] => [name, c ? `${when(c.at)}, ${c.kb.toLocaleString("en-AU")} KB` : "none", c !== null && button("Check, to go back to it", () => void check(source))];
  return [
    h("div", { class: "row" }, h("h2", {}, "Backup"), button("Back up now", () => { say("Making a backup and testing it…"); void act("core.backup"); }, "main", !b.hasKey || b.busy)),
    b.busy && p("Working on it…", "wait"), b.fault !== "" && p(plain(b.fault), "bad"), b.note !== "" && p(plain(b.note), "soft"),
    b.ready !== null && h("div", { class: "card" }, h("strong", {}, "Go back to this backup?"), p(b.ready),
      h("div", { class: "row" }, button("Yes, put it in place", () => void act("core.restore"), "main"), button("Leave it", () => void act("core.cancel-restore")))),
    needPassphrase !== "" && h("form", { class: "card", submit: () => void check(needPassphrase) }, h("label", {}, "Passphrase of this backup", h("input", { key: "open-pass", type: "password" })), h("div", { class: "row" }, h("button", { class: "main", type: "submit" }, "Open it"))),
    table(["Copy", "Made", ""], [line("Latest", b.latest, "latest"), line("The one before", b.earlier, "earlier"), ...(b.second === null ? [] : [line("Second copy", b.secondLatest, "second-latest")])], ""),
    h("h3", {}, "Second copy on another drive"),
    p(b.second === null ? "Not chosen yet." : `Folder: ${b.second}`, "soft"), b.secondFault !== "" && p(plain(b.secondFault), "bad"),
    h("form", { class: "row", submit: () => void act("core.second-copy", { folder: field("folder").value }) }, h("input", { key: "folder", label: "Folder", value: b.second ?? "O:\\JARVIS-backup\\" }), h("button", { type: "submit" }, "Use this folder")),
    h("h3", {}, b.hasKey ? "New passphrase" : "Set a passphrase first"),
    p("You need it only to open a backup on another PC. It is stored nowhere: if you lose it, nobody can open the backups there. At least 12 characters.", "soft"),
    h("form", { submit: () => void setPassphrase() }, h("label", {}, "Passphrase", h("input", { key: "pass-1", type: "password" })), h("label", {}, "The same again", h("input", { key: "pass-2", type: "password" })), h("div", { class: "row" }, h("button", { type: "submit" }, "Set passphrase"))),
    h("h3", {}, "A backup from somewhere else"),
    h("form", { class: "row", submit: () => void check(field("other").value) }, h("input", { key: "other", label: "Backup file", placeholder: "O:\\JARVIS-backup\\latest.jbk" }), h("button", { type: "submit" }, "Check it")),
  ];
}

let items: Item[] | null = null;
async function findItems(): Promise<void> { const a = await ask("core.find-items", { words: drafts.get("find-item") ?? "" }); if (a.ok) { items = a.data as Item[]; draw(); } else say(a.text, false); }
function tryOut(): Child[] {
  const add = async () => { const a = await act("core.add-item", { text: field("new-item").value }); if (a.ok) { drafts.delete("new-item"); field("new-item").value = ""; await findItems(); } };
  return [h("h2", {}, "Try it out"), p("Pretend jobs and test items only. Nothing real happens.", "soft"),
    h("div", { class: "row" }, button("Start a job that works", () => void act("core.test-job", { kind: "works" })), button("Start a job that asks you", () => void act("core.test-job", { kind: "asks" })),
      button("Start a job with an unclear end", () => { say("Its end shows as Unknown after half a minute."); void act("core.test-job", { kind: "unclear" }); }), button("Test button", () => void act("core.test-button"))),
    h("h3", {}, "Test items"),
    h("form", { class: "row", submit: () => void add() }, h("input", { key: "new-item", label: "New test item", placeholder: "Text of a new test item" }), h("button", { class: "main", type: "submit" }, "Store it")),
    h("form", { class: "row", submit: () => void findItems() }, h("input", { key: "find-item", label: "Search test items", placeholder: "Search test items" }), h("button", { type: "submit" }, "Search")),
    items === null ? p("Loading…", "soft") : table(["No.", "Text", ""], items.map(i => [String(i.id), h("div", { class: "text" }, plain(i.text)), button("Delete for good", () => void act("core.delete-item", { item: i.id }).then(findItems))]), "No test items found.")];
}

byId("stop").addEventListener("click", () => void act("core.stop-all"));
byId("resume").addEventListener("click", () => { if (state) void act("core.resume", { seen: state.stop.counter }); });
host.postMessage({ op: "state" });
