"""Selected public PNG -> human note -> existing reviewed context workflow."""
import base64,json,tkinter as tk
from tkinter import ttk,filedialog
from tkinter.scrolledtext import ScrolledText
from .state import require,canon
from .media import read_image
from .image_notes import ImageNotes,reference,same_image,context_text
from .voice_review import scope
from .project_policy import Policies
from .ui_actions import actions,scrolled_body,copy_button

class ImageWorkbench:
    def build_image_review(self,book):
        self.image_notes=ImageNotes(self.store);self.image_source=None;self.image_object=None;self.image_proposal=None;self.image_scope=None;self.image_job=None;self.image_generation=0;self.image_saved_note=None
        host=ttk.Frame(book,padding=8);book.add(host,text='Local image review');page=scrolled_body(host)
        ttk.Label(page,text='Selected public PNG only: up to 1 MiB and 1024 x 1024. Local preview is not model vision. Describe it yourself; only explicitly reviewed text and an image reference can enter context. No capture, image upload or model load.',wraplength=1000).pack(fill='x')
        actions(page,self,[('1. Select and approve public PNG',self.open_image)])
        self.image_info=tk.StringVar(value='No image selected. Image bytes remain in memory only.');ttk.Label(page,textvariable=self.image_info,wraplength=1000).pack(fill='x')
        self.image_preview=ttk.Label(page);self.image_preview.pack()
        ttk.Label(page,text='2. Write your description/observations (human-authored; not verified image understanding).').pack(anchor='w')
        self.image_description=ScrolledText(page,height=4,wrap='word');self.image_description.pack(fill='x')
        actions(page,self,[('3. Preview exact description and reference',self.preview_image_note)])
        self.image_note_view=ScrolledText(page,height=6,wrap='word',state='disabled');self.image_note_view.pack(fill='x')
        actions(page,self,[('4. Save unreviewed image note',self.save_image_note),('5. Open note review',self.open_image_note_review),('6. Select reviewed image note for context',self.select_image_context)])
        ttk.Button(page,text='Discard image / pending result',command=self.clear_image).pack(anchor='w')
        copy_button(page,self,'Copy image reference metadata',self.image_metadata)
    def _image_scope(self):
        s=scope(self.store,self.selected_project,self.session,self.slot(),self.prompt.get('1.0','end-1c'))
        Policies(self.store).admit(self.selected_project,'reviewed_notes',s['policy_binding']);return s
    def clear_image(self):
        if self.project_job and self.project_job[0]==self.image_job:self.discard_project_result()
        self.image_generation+=1;self.image_source=None;self.image_object=None;self.image_proposal=None;self.image_notes.pending=None;self.image_scope=None;self.image_saved_note=None
        self.image_preview.configure(image='');self.image_description.delete('1.0','end');self._show(self.image_note_view,'')
        self.image_info.set('Image discarded. Original file and saved notes unchanged. Pending bounded reads may finish; results will be ignored.')
    def open_image(self):
        self.clear_image();self._image_scope()
        path=filedialog.askopenfilename(parent=self.root,title='Public PNG for local review',filetypes=[('PNG','*.png')])
        if not path or not self.approve_source('read',path):return
        self.load_approved_image(path)
    def load_approved_image(self,path):
        """Called only after the existing explicit file-read approval."""
        self.clear_image();captured=self._image_scope();generation=self.image_generation
        def done(source):
            require(generation==self.image_generation and captured==self._image_scope(),'Image selection/scope/draft changed; select again')
            self.show_image(source);self.image_scope=captured
        self.start_project_job(lambda:read_image(path),done,discardable=True);self.image_job=self.project_job[0]
    def show_image(self,source):
        # Clear eligibility before decode: a corrupt replacement must not retain old pixels.
        self.image_source=None;self.image_object=None;self.image_proposal=None;self.image_notes.pending=None;self.image_preview.configure(image='')
        try:
            photo=tk.PhotoImage(master=self.root,data=base64.b64encode(source.data),format='png')
            require((photo.width(),photo.height())==(source.width,source.height),'Decoded PNG dimensions changed')
            scale=max(1,(max(source.width,source.height)+399)//400);self.image_object=photo.subsample(scale,scale)
            self.image_preview.configure(image=self.image_object);self.image_source=source
        except Exception:
            self.image_info.set('PNG decode failed; no image is eligible. Select another public PNG.');raise
        self.image_info.set(source.path+'\n'+str(source.width)+' x '+str(source.height)+' | SHA256 '+source.sha256+'\nDecoded locally; no model saw this image. Bytes not saved.')
        self.status.set('Image ready for your description. No note saved or context selected.')
    def _current_image(self,source,generation,captured,description):
        require(source is self.image_source and generation==self.image_generation and captured==self.image_scope==self._image_scope(),'Image/scope/draft changed; select and review again')
        require(description==self.image_description.get('1.0','end-1c'),'Description changed; preview again')
    def preview_image_note(self):
        self.image_proposal=None;self.image_notes.pending=None;self._show(self.image_note_view,'')
        source=self.image_source;require(source is not None and self.image_object is not None,'Select and successfully decode a public PNG first')
        captured=self._image_scope();description=self.image_description.get('1.0','end-1c');generation=self.image_generation
        self._current_image(source,generation,captured,description)
        def done(fresh):
            self._current_image(source,generation,captured,description);require(same_image(reference(source),reference(fresh)),'Image replaced/changed; reopen it')
            self.image_proposal=self.image_notes.preview(self.selected_project,self.session,source,description,source.sha256)
            self._show(self.image_note_view,context_text(self.image_proposal.data)+'\n\nSave creates an UNREVIEWED note. Review it separately before context selection.')
        self.start_project_job(lambda:read_image(source.path),done,discardable=True);self.image_job=self.project_job[0]
    def save_image_note(self):
        proposal=self.image_proposal;require(proposal is not None,'Preview exact image description first')
        source=self.image_source;generation=self.image_generation;captured=self._image_scope();description=self.image_description.get('1.0','end-1c')
        self._current_image(source,generation,captured,description);require(proposal.data['text']==description,'Description changed; preview again')
        self.image_proposal=None
        def done(fresh):
            self._current_image(source,generation,captured,description)
            n=self.image_notes.save(proposal,reference(fresh));self.image_saved_note=n['id'];self.refresh_resume();self.resume_records.selection_set(n['id']);self.show_resume();self.open_work_tab('Project resume')
            self.status.set('Image description saved as UNREVIEWED. Use Review selected, then explicitly select it in Conversation context. No draft overwritten or request sent.')
        self.start_project_job(lambda:read_image(source.path),done,discardable=True);self.image_job=self.project_job[0]
    def _saved_image_note(self):
        require(self.image_saved_note is not None,'Save an image note first, or select an existing note in Project resume')
        n=self.resume.get(self.image_saved_note)
        require(n['project_id']==self.selected_project and 'image_origin' in n,'Saved image note belongs to another project')
        return n
    def open_image_note_review(self):
        n=self._saved_image_note();self.refresh_resume();self.resume_records.selection_set(n['id']);self.show_resume();self.open_work_tab('Project resume')
    def select_image_context(self):
        n=self._saved_image_note()
        require(self.resume.status(n)=='reviewed_snapshot','Review the saved image note first; withdrawn or superseded notes cannot be selected')
        require(self.projects.bound(self.session)==self.selected_project,'Use this project in the current conversation first')
        # Explicit selection only; normal context compilation still observes the image
        # afresh and rechecks policy/revision before preview, staging and preparation.
        self.refresh_context_choices();self.context_notes.selection_set(n['id']);self.context_model.set(self.slot())
        self.open_work_tab('Conversation context')
        self.status.set('Reviewed image note explicitly selected. Check all context choices, then Preview exact context. No image bytes or request sent.')
    def image_metadata(self):
        require(self.image_source is not None and self.image_scope==self._image_scope(),'No current eligible image selection')
        return canon(dict(**reference(self.image_source),notice='Point-in-time local preview; no image bytes, description, model vision or delivery'))
    def close(self):
        if hasattr(self,'image_notes'):
            self.clear_image()
        super().close()
