"""JARVIS account intelligence: existing authenticated GPT and Google alongside APIs and local brains."""
from __future__ import annotations
import hashlib,os,pathlib,tkinter as tk
from tkinter import ttk,simpledialog
from .command_console import OperationalConsole
from .experience import MUTED
from .app import safe_root,single_instance
from .state import Store,GateError,require
from .multi import Router,CLOUD,ACCOUNT,ALL_LABELS
from .multi_local import DirectQwen,PublicLlama
from .account_runtime import AccountRuntime
class AccountConsole(OperationalConsole):
    display_labels=ALL_LABELS
    brain_order=("public-qwen4","public-codex","public-gemini","public-venice","public-gpt","public-llama7")
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        p=self.pages["Connections"]
        frame=ttk.Frame(p,padding=(0,4,0,6));frame.pack(fill="x",before=self.connection_tree.master)
        ttk.Label(frame,text="EXISTING AUTHENTICATED ACCOUNTS / NO API KEY REQUIRED",style="Section.TLabel").pack(anchor="w")
        row=ttk.Frame(frame);row.pack(fill="x",pady=(3,0))
        self.check_gpt_account=ttk.Button(row,text="Check GPT account",command=lambda:self.check_account_route("public-codex"));self.check_gpt_account.pack(side="left")
        self.check_google_account=ttk.Button(row,text="Check Gemini account",command=lambda:self.check_account_route("public-gemini"));self.check_google_account.pack(side="left",padx=6)
        self.account_limit_btn=ttk.Button(row,text="Set account attempt cap",command=self.account_limit);self.account_limit_btn.pack(side="right")
        self.extra_controls.extend((self.check_gpt_account,self.check_google_account,self.account_limit_btn))
        self.account_allowance=tk.StringVar()
        ttk.Label(frame,textvariable=self.account_allowance,style="Muted.TLabel",wraplength=1000,justify="left").pack(anchor="w",pady=(5,0))
        self.refresh_status()
        from .ui_actions import copy_button
        self.google_routes_notice='Google account / Antigravity uses existing included-account checks. Direct Gemini SDK is a separate Developer API route; a subscription does not establish API entitlement. Both are integrated but live-unqualified. The held app accepts no key and performs no live check. Later SDK use requires exact user, Architecture and API-usage/cost approval; one request, no retry or fallback.'
        if getattr(self,'spoken_mode',False):
            self.check_gpt_account.configure(text='Check GPT-6 Astra account')
            self.check_google_account.configure(text='Check Antigravity account')
            self.google_routes_notice='GPT-6 Astra and GPT-6.2 Sol use your GPT account. Gemini account opens the normal Gemini website for your own sign-in and chat. Antigravity is a separate account route. Gemini Developer is the retained API/SDK integration and remains disabled. No paid APIs or automatic transfer of JARVIS conversation to the website.'
            def show_direct_gemini():
                if not self.busy:self.choose_brain('public-gemini-api');self.show_page('Command')
            direct=ttk.Button(row,text='View separate Gemini connection',command=show_direct_gemini)
            direct.pack(side='left',padx=6);self.extra_controls.append(direct)
        ttk.Label(frame,text=self.google_routes_notice,wraplength=1000,justify='left').pack(anchor='w',pady=5)
        copy_button(frame,self,'Copy Google route status',lambda:self.google_routes_notice)
    def account_limit(self):
        if self.busy:return
        n=simpledialog.askinteger("Included-account attempt limit","Limit additional GPT/Codex and Gemini/Antigravity attempts during this launch. Each still requires public-text approval. This count is not a quota or billing guarantee. No paid fallback.",minvalue=0,maxvalue=100,initialvalue=self.router.account_remaining,parent=self.root)
        if n is not None:self.router.set_account_limit(n);self.refresh_status()
    def check_account_route(self,slot):
        if self.busy:return
        self.choose_brain(slot);self.check()
    def refresh_status(self):
        super().refresh_status()
        if hasattr(self,"account_allowance"):
            self.account_allowance.set(f"Account attempts left: {self.router.account_remaining} | attempts this launch: {self.router.account_attempts}. Separate from API attempt cap. GPT checks live ordinary-use permission and zero purchased credits; Gemini disables credit overages per session. No automatic paid fallback.")
        if hasattr(self,"usage_status"):
            self.usage_status.set(self.usage_status.get()+f"\nAccount attempts left: {self.router.account_remaining}")
    def send(self):
        if self.busy:return
        text=" ".join(self.prompt.get("1.0","end-1c").strip().casefold().replace(","," ").split()).rstrip(".!?")
        if text.startswith("jarvis "):text=text[7:]
        aliases={"switch to gpt":"public-codex","switch to gpt brain":"public-codex","switch to your gpt brain":"public-codex","switch to codex":"public-codex","switch to gpt account":"public-codex","switch to gemini":"public-gemini","switch to your gemini brain":"public-gemini","switch to gemini brain":"public-gemini","switch to google":"public-gemini","switch to gpt api":"public-gpt"}
        if text in aliases:
            self.prompt.delete("1.0","end");self.choose_brain(aliases[text]);return
        super().send()
def create_router(release,folder):
    return Router({"public-llama7":PublicLlama(release,folder/"managed-llama-runs"),"public-qwen4":DirectQwen(release,folder/"managed-qwen-runs")},account={slot:AccountRuntime(slot,folder/"account-runs") for slot in ACCOUNT})
def main():
    """All candidate entrypoints use isolated review state."""
    from .candidate import main as candidate_main
    return candidate_main()
if __name__=="__main__":raise SystemExit(main())
