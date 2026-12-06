"""Operational JARVIS console: explicit local commands return real results in the conversation.
Existing provider, native integration, permission and receipt code is retained.
"""
from __future__ import annotations
import hashlib,os,pathlib,queue,threading,tkinter as tk
from tkinter import ttk,messagebox
from .systems import Interoperability
from .commands import CommandEngine,parse_command,format_command
from .interop import OPERATIONS
from .app import safe_root,single_instance
from .state import Store,GateError,require
from .multi import Router,CLOUD
from .multi_local import DirectQwen,PublicLlama
class OperationalConsole(Interoperability):
    def __init__(self,root,store,router,release,*,approve_batch=None,**kw):
        self.commands=None;self.command_queue=queue.Queue();self.command_id=None
        self.approve_batch=approve_batch or self.review_batch
        super().__init__(root,store,router,release,**kw)
        self.commands=CommandEngine(store,self.broker)
        # Native system controls share the existing scrollable inspector. Keep
        # the actual composer and conversation available at the minimum size.
        row=ttk.Frame(self.command_inspector);row.pack(fill="x",pady=(5,0))
        self.system_check=ttk.Button(row,text="Check systems",style="Primary.TButton",command=self.check_systems)
        self.last_system=ttk.Button(row,text="Last system result",command=self.last_result)
        self.stop_system=ttk.Button(row,text="Stop after current",command=self.stop_batch,state="disabled")
        self.extra_controls.extend((self.system_check,self.last_system))
        native_note=ttk.Label(row,text="Native reads - no model required",style="Muted.TLabel",wraplength=200)
        self._arrange_command_actions(row,(self.system_check,self.last_system,self.stop_system),native_note)
        self.chat.tag_config("local_title",foreground="#78d7ee",font=("Segoe UI",11,"bold"),spacing1=10,spacing3=3)
        self.chat.tag_config("local_body",foreground="#d5e6ef",font=("Segoe UI",10),spacing3=7)
        self.render()
        root.after(100,self.poll_commands)
    def render(self):
        super().render()
        if self.commands is None:return
        try:records=self.commands.recent(self.session)
        except Exception as e:
            self.status.set("Local command receipt review required: "+type(e).__name__);return
        self.chat.configure(state="normal")
        if records:
            self.chat.insert("end","\nLOCAL SYSTEM ACTIVITY\n","local_title")
            self.chat.insert("end","These results are in this session's local activity, not in model context. Latest eight commands.\n","meta")
            for d in reversed(records):
                self.chat.insert("end","\n"+d["started"][:19].replace("T"," ")+" UTC\n","local_title")
                self.chat.insert("end",format_command(d)+"\n","local_body")
        self.chat.configure(state="disabled");self.chat.see("end")
    def set_busy(self,flag,cancel=False):
        super().set_busy(flag,cancel)
        if hasattr(self,"stop_system"):
            self.stop_system.configure(state="normal" if flag and self.commands is not None and self.commands.current is not None else "disabled")
    def review_batch(self,p):
        steps="\n\n".join(str(i+1)+". "+OPERATIONS[x.operation].title+"\n"+x.scope+("\nFilter: "+x.query if x.query else "") for i,x in enumerate(p.steps))
        return messagebox.askyesno("Approve exact system operations",p.title+"\n\n"+steps+"\n\nThese are read-only operations against existing eligible systems. No private database, new task, new AI session, inference or paid call. Results stay in this local session. Approve this one group?",parent=self.root)
    def check_systems(self):
        return self.start_command(parse_command("check my systems"),clear=False)
    def last_result(self,clear=False):
        if self.busy:return False
        records=self.commands.recent(self.session,1)
        if clear:self.prompt.delete("1.0","end")
        self.show_page("Command");self.render()
        if not records:self.status.set("No system command recorded in this conversation. Select Check systems.")
        else:self.status.set("Showing last stored system command "+records[0]["id"]+". No native operation rerun.")
        return bool(records)
    def send(self):
        if self.busy:return
        if self.commands is not None:
            text=self.prompt.get("1.0","end-1c")
            try:cmd=parse_command(text)
            except GateError as e:self.status.set(str(e));return
            if cmd is not None:
                if cmd.cached:self.last_result(clear=True)
                else:self.start_command(cmd,clear=True)
                return
        super().send()
    def start_command(self,cmd,*,clear=False):
        if self.busy or self.commands is None:return False
        try:
            p=self.commands.prepare(self.session,cmd)
            self.phase_set("REVIEW");self.set_busy(True)
            try:approved=self.approve_batch(p)
            finally:self.set_busy(False);self.phase_set("READY")
            if not approved:self.commands.abandon();self.status.set("System command not approved; no operation issued.");return False
            self.commands.start(p,True);self.command_id=p.id
            if clear:self.prompt.delete("1.0","end")
            self.show_page("Command");self.phase_set("CHECKING");self.set_busy(True);self.render()
            self.advance_command();return True
        except Exception as e:
            self.commands.abandon();self.hold_command(e);return False
    def hold_command(self,e):
        # A durable running group/child is left intact if a result commitment was uncertain.
        # Restart recovery never replays it. No other command is admitted while current remains set.
        self.phase_set("HELD");self.set_busy(False)
        self.status.set((str(e)[:220] if isinstance(e,GateError) else "System command stopped: "+type(e).__name__)+". No automatic retry. Review receipts; restart to reconcile an unfinished command.")
        try:self.render();self.refresh_receipts()
        except Exception:pass
    def advance_command(self):
        try:
            t=self.commands.next_ticket()
            d=self.commands.view(self.command_id)
            self.render()
            if t is None:
                self.command_id=None
                self.phase_set("HELD" if d["state"]=="interrupted" else "READY");self.set_busy(False)
                self.status.set("System command "+d["state"]+". "+str(sum(x["state"]=="returned" for x in d["links"]))+"/"+str(len(d["links"]))+" returned. Linked receipts retained locally.")
                self.local_notice.set("Group "+d["id"]+" "+d["state"].upper()+". See conversation and Returned receipts.")
                return
            i=next(i for i,x in enumerate(d["links"],1) if x["id"]==t.id)
            self.status.set(f"System read {i}/{len(d['links'])}: {OPERATIONS[t.plan.operation].title}.")
            def run():
                try:result=self.broker.run(t)
                except Exception as e:result={"state":"unknown","reason":"Native read outcome unavailable: "+type(e).__name__,"result":None,"result_sha256":None}
                self.command_queue.put((t,result))
            threading.Thread(target=run,daemon=True).start()
        except Exception as e:self.hold_command(e)
    def stop_batch(self):
        if self.commands is not None and self.commands.stop():
            self.stop_system.configure(state="disabled");self.status.set("Stop requested. The current bounded read may finish; no remaining operations will be issued.")
    def poll_commands(self):
        if self.closing:return
        try:
            t,result=self.command_queue.get_nowait()
            try:
                r=self.commands.finish(t,result)
                self._output(self.native_display,r);self.refresh_receipts()
                self.render()
                self.root.after(1,self.advance_command)
            except Exception as e:self.hold_command(e)
        except queue.Empty:pass
        self.root.after(100,self.poll_commands)
def main():
    """All candidate entrypoints use isolated review state."""
    from .candidate import main as candidate_main
    return candidate_main()
if __name__=="__main__":raise SystemExit(main())
