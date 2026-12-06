"""App-owned controls for every retained workspace page and notebook tab.

Uses the actual widgets and their existing callbacks, never OS input, a second
data store, eval, a shell, or a shortcut around the owner's admission checks.
"""
import json,re
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from .state import require,GateError,fingerprint,canon
from .image_actions import IMAGE_TAB,image_intent

# These are existing local preparation/navigation callbacks, reviewed by label.
# An unknown/new button is visible in the inventory but is never auto-invoked.
LOCAL_BUTTONS=set('''1. Use project in this conversation|2. Refresh available choices|3. Preview exact context|4. Stage reviewed context in new conversation|Discard preview / returned result|Save note + selected search excerpts|Check source files|Preview resume|Stage exact preview|Use staged resume in conversation draft|New standalone draft|Use staged resume|Open prepared draft|Prepare exact draft|Copy eligible prompt|3. Preview exact description and reference|4. Save unreviewed image note|5. Open note review|6. Select reviewed image note for context|Discard image / pending result|1. Preview current staged draft|2. Retain exact prepared request|3. Inspect retained request / outcome|Continue to task link review|4. Reuse selected completed answer|Review operation plan after linking task|Back to workflow|1. Refresh tasks|2. Preview exact operation plan|3. Save reviewed handoff|4. Inspect saved outcome|5. Inspect matching local receipt|Discard preview / pending result|1. Preview proposal|2. Save proposal|Refresh saved rules|Inspect known copies|Prepare review envelope|Search registered files|Stage selected result in conversation|Discard search result|Review snapshots and recovery|Snapshot this isolated review store|1. Inspect current workspace and copies|2. Voice review|3. Public image review|4. Data and verified recovery|5. Simulated remote review|6. Exact native / remote contracts and receipts|Discard pending report|Project staged export|Preview test grant|List project exports|Inspect saved export / grant / attempts|Configure 27B resources (no load)|1. Load selected completed answer|Select whole answer|2. Preview selected excerpt|3. Save unreviewed note|Preview one listening plan|Preview reviewed reply speech plan|Preview selected task remote metadata plan|Inspect current Store operation receipts|Discard preview|Optional media, recovery and remote readiness|Preview selected task metadata|Discard fixture / output|Discard image preview|Create named snapshot|Inspect selected snapshot / destination|New project|Open project rules|Save task and open workbench|Open project tasks|Open conversation context|Open intelligence request|Open task coordination|Review operation plan and outcome|Open answer reuse|Inspect this store (read only)|Discard verification preview|Save details|Link selected resume notes|Link selected exchange|Link latest command receipt|Review unified conversation context|Search tasks|Record status + reason|Preview selected native operation|Prepare selected typed connection|1. Preview dictation input|4. Preview edited draft|1. Load selected eligible answer|1 Refresh prepared requests|2 Review exact link|3 Save reviewed link|4 Inspect authoritative outcomes|Choose a project|Open selected saved preparation|Copy current scope details|Public sources|Local image review|Reviewed notes|Local data & privacy|Last system result'''.split('|'))
MANUAL_BUTTONS=set('''3. Review exact saved proposal|Review selected|Review exact export|Approve test grant|Revoke grant|Restore reviewed new copy|Withdraw selected|Remove reference|5. Accept exact draft|2. Review selected speech text|3. Request reviewed speech once|3. Dispatch approved simulation|2. Run one synthetic attempt|Approve one simulated return|Check GPT account|Check Gemini account|Check systems|Set account attempt cap|Check microphone and recognizer metadata|Use synthetic input fixture|2. Receive synthetic transcript|Run one MCP-framed synthetic resource read (no external call)|Add public source|1. Select and approve public PNG|Export review envelope|Attach public receipt|Record status + reason'''.split('|'))
KINDS={'TButton':'button','Button':'button','TEntry':'text','Entry':'text','Text':'text',
       'TCombobox':'choice','Listbox':'list','Treeview':'tree','TCheckbutton':'toggle',
       'Checkbutton':'toggle','TRadiobutton':'radio','Radiobutton':'radio','TSpinbox':'text','Spinbox':'text'}
LOCAL_BUTTONS.update({'New task','Refresh','Use in this conversation','Import pasted return','Save return as unreviewed finding','1. Preview settings','2. Save preferences','3. Compare last resource observation','Copy resource report','Choose or create a task','Refresh recorded activity','Refresh local receipts','Open existing handoff workbench','Stage selected excerpt in chat','Clear preview','Clear current unsent draft','Open containing folder','View separate Gemini connection'})

class WorkbenchControls:
    def __init__(self,app):
        self.app=app;self.view='Start here';self.registry={};self.observed={}
    def views(self):
        out={str(name):host for name,host in self.app.pages.items() if name!='Command'}
        self.locations={}
        def scan(parent,page):
            for child in parent.winfo_children():
                if isinstance(child,ttk.Notebook):
                    for item in child.tabs():
                        title=child.tab(item,'text');name=title if title not in out else page+' / '+title
                        host=self.app.root.nametowidget(item);out[name]=host;self.locations[name]=(page,child,host)
                        scan(host,page)
                else:scan(child,page)
        for page,host in self.app.pages.items():
            if page!='Command':scan(host,page)
        return out
    def resolve(self,name):
        hits=[v for v in self.views() if v.casefold()==name.strip().casefold()]
        require(len(hits)==1,'Choose an exact workspace tab from “List workspace tabs”.');return hits[0]
    def open(self,name):
        name=self.resolve(name)
        if name in self.app.pages:self.app.show_page(name)
        else:
            page,book,host=self.locations[name]
            if book is self.app.work_book:self.app.open_work_tab(host)
            else:self.app.show_page(page);book.select(host)
        self.view=name
        return {'text':'Opened '+name+'.','view':name}
    def active_view(self):
        page=getattr(self.app,'page','Command');self.views()
        if page=='Command':return self.view
        found=[name for name,(owner,book,host) in self.locations.items() if owner==page and book.select()==str(host)]
        return found[-1] if found else page
    def names(self):
        names={}
        for key,value in vars(self.app).items():
            if isinstance(value,(tk.Widget,tk.Variable)):names[str(value)]=key
            elif isinstance(value,dict):
                for k,v in value.items():
                    if isinstance(v,(tk.Widget,tk.Variable)):names[str(v)]=key+'.'+str(k)
        return names
    def _value(self,w,kind):
        if kind=='text':return w.get('1.0','end-1c') if isinstance(w,tk.Text) else w.get()
        if kind=='choice':return w.get()
        if kind=='list':return [int(i) for i in w.curselection()]
        if kind=='tree':return list(w.selection())
        if kind in ('toggle','radio'):
            var=str(w.cget('variable'));return str(w.getvar(var)) if var else ''
        return None
    def controls(self,view=None):
        view=self.resolve(view or self.view);root=self.views()[view];names=self.names();rows=[]
        creation=getattr(self.app,'creation',None)
        if view==IMAGE_TAB and creation:
            creation.sync()
            names.update({str(creation.prompt):'image_prompt',str(creation.strength):'edit_strength'})
        def walk(parent):
            for w in parent.winfo_children():
                # Each notebook tab is inventoried separately, not duplicated in Knowledge.
                if isinstance(w,ttk.Notebook):continue
                kind=KINDS.get(w.winfo_class())
                if kind:
                    attrs=w.keys();label=str(w.cget('text')) if 'text' in attrs else ''
                    alias=names.get(str(w))
                    if not alias and 'textvariable' in attrs:alias=names.get(str(w.cget('textvariable')))
                    if not label:
                        siblings=parent.winfo_children();prior=siblings[:siblings.index(w)]
                        for sibling in reversed(prior):
                            if isinstance(sibling,(ttk.Label,tk.Label)):
                                label=str(sibling.cget('text'));break
                    label=(label or alias or kind).strip()[:180]
                    disabled=('state' in attrs and str(w.cget('state'))=='disabled') or (hasattr(w,'instate') and w.instate(['disabled']))
                    private=bool((kind=='text' and 'show' in attrs and w.cget('show')) or re.search(r'password|secret|api.?key|credential|token',alias or '',re.I))
                    skills_root = getattr(self.app, 'skills_tab', None)
                    skill_form = skills_root is not None and (str(w) == str(skills_root) or str(w).startswith(str(skills_root) + '.'))
                    operator_form = any(
                        panel is not None and (w == panel or str(w).startswith(str(panel)+'.'))
                        for panel in (getattr(self.app,'terminal_tab',None),getattr(self.app,'network_tab',None)))
                    search_form = getattr(self.app, 'file_search', None)
                    if search_form and str(w).startswith(str(search_form)+'.'):
                        if w == search_form.literal_entry:
                            alias = 'search_literal'
                        else:
                            operator_form = True
                    private = private or skill_form or operator_form
                    policy='manual' if private else 'local'
                    if kind=='button' and (label in MANUAL_BUTTONS or (label not in LOCAL_BUTTONS and not label.startswith('Copy '))):policy='manual'
                    if kind in ('toggle','radio') and re.search(r'approve|accept|consent|exception|grant',label,re.I):policy='manual'
                    ident=fingerprint({'view':view,'path':str(w),'kind':kind})[:12]
                    row={'id':ident,'view':view,'kind':kind,'label':label,'alias':alias,'enabled':not disabled,'policy':policy}
                    if not private:
                        row['value']=self._value(w,kind)
                        if kind=='choice':row['choices']=list(w.cget('values'))
                        elif kind=='list':row['choices']=list(w.get(0,'end'))
                        elif kind=='tree':row['choices']=[{'id':i,'text':str(w.item(i,'text')),'values':list(w.item(i,'values'))} for i in w.get_children()]
                    self.registry[ident]=(w,row);rows.append(row)
                walk(w)
        walk(root);return rows
    def observe(self,view=None):
        rows=self.controls(view)
        for row in rows:self.observed[row['id']]=fingerprint(row)
        return rows
    def manifest(self):
        return [{'view':v,'controls':self.controls(v)} for v in self.views()]
    def write_inventory(self,path):
        inventory=[]
        for view in self.manifest():
            inventory.append({'view':view['view'],'controls':[{k:r[k] for k in ('id','kind','label','alias','enabled','policy')} for r in view['controls']]})
        data={'schema':'jarvis.workspace-controls/1','coverage':'All retained application pages except the conversation composer, and every Knowledge notebook tab',
              'data_values_included':False,'meaning':'local = existing callback available to assistant; manual = explicit user control or retained hold; enabled is current workflow availability',
              'views':inventory}
        path=Path(path);temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');temp.replace(path)
        return data
    def describe(self,name=None):
        view=self.resolve(name or self.view);self.view=view;rows=self.observe(view)
        lines=[view+' — actual application controls:']
        for r in rows:
            line=r['id']+' · '+(r['alias'] or r['label'])+' · '+r['kind']+' · '+('disabled' if not r['enabled'] else r['policy'])
            if r['policy']=='local' and r['kind']!='button':line+=' · '+canon(r.get('value'))[:240]
            if r.get('choices'):line+=' · choices '+canon(r['choices'])[:650]
            lines.append(line)
        if view==IMAGE_TAB:
            lines.append(self.app.creation.describe())
        return {'text':'\n'.join(lines)+'\nManual controls retain their existing permission, external-effect or source-selection boundary.','view':view,'controls':len(rows)}
    def model_view(self,question):
        # Inspect controls only; reading a model packet never navigates or clicks.
        named=[v for v in self.views() if v.lower() in question.lower()]
        current=self.active_view()
        view=IMAGE_TAB if image_intent(question) and hasattr(self.app,'creation') else max(named,key=len) if named else current
        self.view=view
        rows=self.observe(view);terms=set(re.findall(r'\w+',question.lower()))
        def rank(r):return len(terms & set(re.findall(r'\w+',(r['label']+' '+(r['alias'] or '')).lower())))
        selected=sorted(rows,key=rank,reverse=True)[:14]
        return {'view':view,'controls':[[r['id'],r['alias'] or r['label'],r['kind'],'disabled' if not r['enabled'] else r['policy']] for r in selected]}
    def guide_view(self,question):
        from .workspace_guide import book
        # Choose trusted release instructions by topic; quoted UI/source text is
        # never promoted to instructions and no raw page contents are injected.
        q=question.casefold()
        if image_intent(question):
            return IMAGE_TAB
        named=[v for v in book()['tabs'] if v.casefold() in q]
        if named:return max(named,key=len)
        topics=(('Project rules',('permission','project rules','context rules')),
                ('Project tasks',('task','next step','dependency')),
                ('Project resume',('note','resume','remember')),
                ('Projects & retrieval',('search','source','retrieval')),
                ('Conversation',('model','gemini','qwen','gpt','voice','microphone','talk','send','reply','conversation')),
                ('Start here',('project','workspace','workbench')))
        for view,words in topics:
            if any(re.search(r'\b'+re.escape(word)+r'\b',q) for word in words):return view
        return self.active_view() if getattr(self.app,'page','Command')!='Command' else 'Conversation'
    def scope(self):
        # Editable target state only. Unrelated output/status refreshes and the
        # new provider receipt must not invalidate this exact input form.
        rows=self.controls(self.view)
        fields=[r for r in rows if r['kind'] not in ('button','text') or (r['kind']=='text' and r['enabled'] and r['policy']=='local')]
        if self.view==IMAGE_TAB:
            source=self.app.creation.source.reviewed()
            fields.append(source.sha256 if source else None)
        return fingerprint(fields)
    def _target(self,ref,selection=False):
        self.registry={}
        for v in self.views():self.controls(v)
        matches=[pair for key,pair in self.registry.items() if key==ref or pair[1].get('alias')==ref or (pair[1]['view']==self.view and pair[1]['label'].casefold()==ref.casefold())]
        require(len(matches)==1,'Control is ambiguous or absent. Inspect the tab and use its exact control ID or field name.')
        w,r=matches[0];require(w.winfo_exists(),'Control was replaced; inspect again')
        require(r['policy']=='local','This control requires your direct review or retains an existing operational hold: '+r['label'])
        require(r['enabled'] or (selection and isinstance(w,tk.Text)),'This control is disabled by the existing workflow: '+r['label'])
        require(self.observed.get(r['id'])==fingerprint(r),'Control changed or has not been inspected; inspect the tab again')
        return w,r
    def apply(self,op,ref,text):
        w,r=self._target(ref,selection=op=='choose');kind=r['kind'];self.open(r['view'])
        # Refresh after navigation callbacks; never use a stale dropdown or button.
        self.controls(r['view']);w,fresh=self.registry[r['id']]
        require(fingerprint(fresh)==fingerprint(r),'Navigation changed the control; inspect it again before editing')
        if op=='fill':
            require(kind=='text' and len(text.encode('utf-8'))<=8000,'Choose an editable text field; limit 8000 UTF-8 bytes')
            require(not ('state' in w.keys() and str(w.cget('state'))=='readonly'),'Read-only field')
            if isinstance(w,tk.Text):w.delete('1.0','end');w.insert('1.0',text)
            else:w.delete(0,'end');w.insert(0,text)
            self.observe(r['view']);return {'text':'Filled '+(r['alias'] or r['label'])+' in '+r['view']+'. Draft only; its save/preview action is separate.'}
        if op=='choose':
            require(kind in ('choice','list','tree','toggle','radio') or isinstance(w,tk.Text),'Choose a dropdown, list, text passage, checkbox or radio control')
            if isinstance(w,tk.Text):
                value=w.get('1.0','end-1c');require(bool(text) and value.count(text)==1,'Select an exact unique passage from this text')
                start=value.index(text);w.tag_remove('sel','1.0','end');w.tag_add('sel','1.0 + '+str(start)+' chars','1.0 + '+str(start+len(text))+' chars')
            elif kind=='choice':
                choices=list(w.cget('values'));require(text in choices,'Choose an exact available dropdown value')
                w.current(choices.index(text));w.event_generate('<<ComboboxSelected>>',when='now')
            elif kind=='list':
                choices=list(w.get(0,'end'));requested=text.split('\n');require(all(x in choices for x in requested),'Choose exact list values, one per line')
                require(len(requested)==1 or str(w.cget('selectmode')) in ('multiple','extended'),'This list supports one selection')
                w.selection_clear(0,'end')
                for x in requested:w.selection_set(choices.index(x))
                w.event_generate('<<ListboxSelect>>',when='now')
            elif kind=='tree':
                children=w.get_children();require(text in children,'Choose an exact row ID')
                w.selection_set(text);w.focus(text);w.event_generate('<<TreeviewSelect>>',when='now')
            else:
                require(text in ('on','off'),'Use on or off for checkbox/radio selection')
                require(kind!='radio' or text=='on','Select the desired radio option instead')
                if kind=='radio':w.invoke()
                else:
                    selected=w.instate(['selected']) if hasattr(w,'instate') else str(w.getvar(w.cget('variable')))==str(w.cget('onvalue'))
                    if selected!=(text=='on'):w.invoke()
            self.observe(r['view']);return {'text':'Selected '+text+' in '+(r['alias'] or r['label'])+'. The existing selection callback handled the change.'}
        require(op=='click' and kind=='button','Choose an existing button')
        if r['label']=='4. Save unreviewed image note':
            require(self.app.image_proposal is not None,
                    'Preview exact image description first. To generate a picture, open Image creation.')
        before=self.app.status.get()
        reported=w.invoke()
        after=self.app.status.get()
        require(str(reported)!='0',after or 'The control reported that the action did not finish.')
        if r['label']=='Refresh' and not self.app.busy and self.app.store.lane.current is None and self.active_view()==r['view']:
            self.observe(r['view'])
            return {'text':'Refreshed '+r['view']+' and read its current controls.','refreshed':True,'stop_batch':True}
        return {'text':'Invoked “'+r['label']+'” in '+r['view']+'. '+(after if after!=before else 'Open the tab to inspect the result.'),
                'awaiting':True,'stop_batch':True}
