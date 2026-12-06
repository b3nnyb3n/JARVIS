"""Offline transcript segment planning; no media, provider or Store operations."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json
import tkinter as tk
from tkinter import ttk, filedialog

FORMATS = ("TXT", "JSON", "SRT", "VTT")
STATES = ("unconfirmed", "confirmed", "failed", "uncertain")
MAX_SEGMENTS = 10000
MAX_SECONDS = 31 * 86400

def millis(value, label):
    try:
        n = Decimal(str(value).strip())
        if not n.is_finite() or n < 0 or n > MAX_SECONDS:
            raise ValueError
        scaled = n * 1000
        if scaled != scaled.to_integral_value():
            raise ValueError
        return int(scaled)
    except (InvalidOperation, ValueError, OverflowError):
        raise ValueError(label + " must be seconds, 0–2678400, at most 3 decimals.") from None

def seconds(ms):
    return ms // 1000 if ms % 1000 == 0 else ms / 1000

def plan_segments(duration, maximum, overlap, source_language, mode,
                  destination_language, formats, statuses=None):
    """Pure planner; statuses are supplied assertions, never execution evidence."""
    d, b, o = (millis(v, n) for v,n in ((duration,"Duration"),(maximum,"Maximum window"),(overlap,"Overlap")))
    if d <= 0 or b <= 0 or b <= 2*o:
        raise ValueError("Duration and maximum must be positive; maximum must exceed twice overlap.")
    src = str(source_language).strip()
    dst = str(destination_language).strip()
    if not src or src.lower() in ("unknown", "auto", "undetermined"):
        raise ValueError("Specify the known source language; identification is a separate task.")
    if mode not in ("transcription", "translation"):
        raise ValueError("Choose transcription or translation.")
    if mode == "translation":
        if not dst or dst.casefold() == src.casefold():
            raise ValueError("Translation requires a different destination language.")
    elif dst:
        raise ValueError("Same-language transcription does not take a destination language.")
    if not formats or len(set(formats)) != len(formats) or any(f not in FORMATS for f in formats):
        raise ValueError("Select one or more supported output formats.")
    length = b-2*o
    count = (d+length-1)//length
    if count > MAX_SEGMENTS:
        raise ValueError("Plan exceeds 10,000 segments; choose a larger valid core.")
    statuses = {} if statuses is None else dict(statuses)
    if any(type(i) is not int or not 1<=i<=count or v not in STATES for i,v in statuses.items()):
        raise ValueError("Invalid segment coverage state or ordinal.")
    rows=[]
    confirmed=0
    unresolved=[]
    for i in range(count):
        a=i*length
        z=min(a+length,d)
        x=max(0,a-o)
        y=min(d,z+o)
        status=statuses.get(i+1,"unconfirmed")
        if status=="confirmed":
            confirmed+=z-a
        else:
            unresolved.append({"ordinal":i+1,"core_start":seconds(a),"core_end":seconds(z),"status":status})
        rows.append({"ordinal":i+1,"core_start":seconds(a),"core_end":seconds(z),
                     "window_start":seconds(x),"window_end":seconds(y),
                     "window_seconds":seconds(y-x),"actual_bytes":None,"status":status})
    return {"schema":"jarvis.media.segment-plan/1","status":"planning_data_only",
            "timeline":"seconds from start of decoded audio","source_language":src,
            "mode":mode,"output_language":dst if mode=="translation" else src,
            "destination_language":dst or None,"requested_formats":list(formats),
            "duration_seconds":seconds(d),"max_window_seconds":seconds(b),
            "context_each_edge_seconds":seconds(o),"core_length_seconds":seconds(length),
            "segments":rows,"coverage":{"planned_unique_seconds":seconds(d),
            "confirmed_core_seconds":seconds(confirmed),"unresolved_seconds":seconds(d-confirmed),
            "confirmed_percent":round(100*confirmed/d,2),
            "status":"complete_reported" if confirmed==d else ("partial_reported" if confirmed else "unconfirmed"),
            "unresolved":unresolved,"basis":"Operator-reported segment states only; no recognition verified."}}

def export_new(path, plan):
    """Exclusive write of a reviewed snapshot. Caller owns path admission."""
    path=Path(path)
    if path.suffix.lower()!=".json":
        raise ValueError("Choose a new .json filename.")
    raw=(json.dumps(plan,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8")
    with path.open("xb") as f:
        f.write(raw)
    return path

class SegmentPlannerPanel(ttk.Frame):
    """Unplaced Tk form. Owner may inject a destination picker and export handler."""
    def __init__(self, parent, *, choose_destination=None, save_plan=export_new):
        super().__init__(parent, padding=10)
        self.choose_destination=choose_destination or self._pick
        self.save_plan=save_plan
        self.plan=None
        self.states={}
        self.signature=None
        self.columnconfigure(0,weight=1)
        self.rowconfigure(4,weight=1)
        ttk.Label(self,text="Transcript segment planner",font=("Segoe UI",13,"bold")).grid(row=0,sticky="w")
        ttk.Label(self,text="Planning only · seconds from decoded audio start · no media processing").grid(row=1,sticky="w")
        fields=ttk.Frame(self)
        fields.grid(row=2,sticky="ew")
        fields.columnconfigure(1,weight=1)
        self.vars={k:tk.StringVar(self,v) for k,v in
            (("duration",""),("maximum",""),("overlap","0"),("source",""),
             ("mode","transcription"),("destination",""))}
        for i,(key,label) in enumerate((("duration","Recording duration (s)"),("maximum","Verified max window (s)"),
                    ("overlap","Context per edge (s)"),("source","Source language"),
                    ("mode","Requested task"),("destination","Translation destination"))):
            ttk.Label(fields,text=label).grid(row=i,column=0,sticky="w",padx=(0,8),pady=2)
            if key=="mode":
                widget=ttk.Combobox(fields,textvariable=self.vars[key],values=("transcription","translation"),state="readonly")
            else:
                widget=ttk.Entry(fields,textvariable=self.vars[key])
            widget.grid(row=i,column=1,sticky="ew",pady=2)
        output=ttk.Frame(fields)
        output.grid(row=6,column=0,columnspan=2,sticky="w")
        ttk.Label(output,text="Requested files:").pack(side="left")
        self.format_vars={k:tk.BooleanVar(self,k=="TXT") for k in FORMATS}
        for k,v in self.format_vars.items():
            ttk.Checkbutton(output,text=k,variable=v).pack(side="left",padx=3)
        self.notice=tk.StringVar(self,"Enter known values and calculate.")
        self.summary=tk.StringVar(self,"No reviewed plan.")
        top=ttk.Frame(self)
        top.grid(row=3,sticky="ew",pady=5)
        self.calculate_button=ttk.Button(top,text="Calculate / review plan",command=self.calculate)
        self.calculate_button.pack(side="left")
        ttk.Label(top,textvariable=self.notice,wraplength=420).pack(side="left",padx=8)
        table=ttk.Frame(self)
        table.grid(row=4,sticky="nsew")
        table.columnconfigure(0,weight=1)
        table.rowconfigure(0,weight=1)
        columns=("ordinal","core","window","duration","state")
        self.tree=ttk.Treeview(table,columns=columns,show="headings",height=7,selectmode="extended")
        for k,label,width in zip(columns,("#","Core [s)","Window [s)","Window s","Reported state"),(40,110,110,75,120)):
            self.tree.heading(k,text=label)
            self.tree.column(k,width=width,minwidth=35,stretch=k in ("core","window","state"))
        self.tree.grid(row=0,column=0,sticky="nsew")
        scroll=ttk.Scrollbar(table,command=self.tree.yview)
        scroll.grid(row=0,column=1,sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        statebar=ttk.Frame(self)
        statebar.grid(row=5,sticky="ew",pady=4)
        self.report_state=tk.StringVar(self,"unconfirmed")
        ttk.Label(statebar,text="Selected rows: operator report").pack(side="left")
        ttk.Combobox(statebar,textvariable=self.report_state,values=STATES,state="readonly",width=12).pack(side="left",padx=5)
        self.state_button=ttk.Button(statebar,text="Apply",command=self.apply_state,state="disabled")
        self.state_button.pack(side="left")
        ttk.Label(self,textvariable=self.summary,wraplength=560,justify="left").grid(row=6,sticky="ew")
        self.export_button=ttk.Button(self,text="Export reviewed plan to new JSON…",command=self.export,state="disabled")
        self.export_button.grid(row=7,sticky="w",pady=5)
        for var in (*self.vars.values(),*self.format_vars.values()):
            var.trace_add("write",self._changed)

    def _input(self):
        return tuple(self.vars[k].get() for k in ("duration","maximum","overlap","source","mode","destination"))+(
            tuple(k for k,v in self.format_vars.items() if v.get()),)

    def _changed(self,*_):
        # Never transfer coverage assertions to an edited plan.
        self.plan=None
        self.states={}
        self.signature=None
        self._clear_rows()
        self.summary.set("Inputs changed; calculate again. Prior coverage reports cleared.")
        self.notice.set("Review the new inputs.")
        self.export_button.configure(state="disabled")
        self.state_button.configure(state="disabled")

    def _clear_rows(self):
        items=self.tree.get_children()
        if items:
            self.tree.delete(*items)

    def calculate(self):
        values=self._input()
        try:
            plan=plan_segments(*values,statuses=self.states if values==self.signature else None)
        except ValueError as exc:
            self.plan=None
            self._clear_rows()
            self.notice.set(str(exc))
            self.summary.set("No valid reviewed plan.")
            self.export_button.configure(state="disabled")
            self.state_button.configure(state="disabled")
            return None
        self.signature=values
        self.plan=plan
        self.states={row["ordinal"]:row["status"] for row in plan["segments"]}
        self._render()
        self.notice.set("Plan calculated; review before export.")
        return plan

    def _render(self):
        self._clear_rows()
        for r in self.plan["segments"]:
            self.tree.insert("","end",iid=str(r["ordinal"]),values=(r["ordinal"],
                f'{r["core_start"]}–{r["core_end"]}',f'{r["window_start"]}–{r["window_end"]}',
                r["window_seconds"],r["status"]))
        c=self.plan["coverage"]
        self.summary.set(f'Planned unique coverage: {c["planned_unique_seconds"]} s. '
            f'Operator-confirmed: {c["confirmed_core_seconds"]} s ({c["confirmed_percent"]:.2f}%). '
            f'Unresolved: {c["unresolved_seconds"]} s. No recognition verified.')
        self.state_button.configure(state="normal")
        self.export_button.configure(state="normal")

    def apply_state(self):
        if self.plan is None or self._input()!=self.signature:
            return
        selected=self.tree.selection()
        if not selected:
            self.notice.set("Select one or more segment rows.")
            return
        for item in selected:
            self.states[int(item)]=self.report_state.get()
        self.calculate()
        self.notice.set("Coverage report updated by operator; not an execution receipt.")

    def _pick(self):
        return filedialog.asksaveasfilename(parent=self,defaultextension=".json",
            filetypes=[("JSON plan","*.json")],title="Choose a new plan file")

    def export(self):
        if self.plan is None or self._input()!=self.signature:
            return
        path=self.choose_destination()
        if not path:
            return
        try:
            self.save_plan(path,self.plan)
            self.notice.set("Reviewed planning data exported.")
        except (OSError,ValueError) as exc:
            self.notice.set("Export not completed: "+str(exc))
