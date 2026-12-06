"""Local PDF page review for the existing Skills authoring and source panels."""
from __future__ import annotations

from base64 import b64decode
import hashlib
from math import ceil
from pathlib import Path
import struct
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from . import pdf_evidence, pdf_worker, skill_exchange


MAX_PDF = 64 << 20
OCR_LANGUAGE = 'en-GB'


def preview_page(path, page):
    source = skill_exchange._absolute(path)
    skill_exchange._source_boundary(source)
    size = skill_exchange._plain(source, directory=False).st_size
    if source.suffix.lower() != '.pdf' or not 0 < size <= MAX_PDF:
        raise ValueError('Page OCR requires a local PDF of 1 byte to 64 MiB. The original can still be attached.')
    with skill_exchange._open_checked(source) as stream:
        raw = stream.read(size + 1)
    if len(raw) != size:
        raise ValueError('The PDF changed while it was being read.')
    return pdf_worker.recognize(raw, page, language=OCR_LANGUAGE)


def _readonly(widget, text):
    widget.configure(state='normal')
    widget.delete('1.0','end')
    widget.insert('1.0',text)
    widget.configure(state='disabled')


def _restore_grab(window):
    if window is not None and window.winfo_exists():
        window.grab_set()


def _line_span(text, lines, index):
    """Find the selected line in order, including repeated OCR sentences."""
    pos = 0
    for i, line in enumerate(lines[:index+1]):
        start = text.find(line, pos)
        if start < 0:
            return None
        pos = start + len(line)
        if i == index and line.strip():
            return start, pos
    return None


class PageDialog:
    """Inspect immutable image/recognition; author edits are held until explicit inclusion."""
    def __init__(self, parent, data, *, name='', include=None, choose=None):
        self.data = data
        self.include = include
        self.choose = choose
        self.lines = list(data['lines'])
        self.original = [line['text'] for line in self.lines]
        self.line_index = 0
        self.edits = {}
        self.updating = False
        self.factor = None
        self.fit_image = None
        self.redraw_id = None
        # Validate dimensions from confirmed bytes before handing a raster to Tk.
        image_bytes = b64decode(data['png_base64'], validate=True)
        if (image_bytes[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
                or len(image_bytes) < 24 or hashlib.sha256(image_bytes).hexdigest() != data['render_sha256']):
            raise ValueError('The retained page image failed its identity check.')
        width, height = struct.unpack('>II', image_bytes[16:24])
        if (width,height) != (data['width_px'],data['height_px']) or not 0 < width <= 2400 or not 0 < height <= 2400:
            raise ValueError('Unexpected PDF page raster dimensions.')
        self.width, self.height = width, height
        self.prior = parent.grab_current()
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        try:
            self.photo = tk.PhotoImage(master=self.window, data=image_bytes, format='png')
            self._build(parent,name)
        except Exception:
            self.window.destroy()
            raise

    def _build(self, parent, name):
        win = self.window
        win.title('Review PDF source page')
        win.transient(parent.winfo_toplevel())
        win.geometry(f'{min(1020, max(460,win.winfo_screenwidth()-70))}x'
                     f'{min(675, max(390,win.winfo_screenheight()-120))}')
        shell = ttk.Frame(win, padding=8)
        shell.pack(fill='both',expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(2, weight=1)
        page = self.data['page']
        ttk.Label(shell,text=f"{name} · physical page {page} of {self.data['page_count']}",
                  wraplength=750).grid(row=0,sticky='w')
        ttk.Label(shell,text=f"{self.width} × {self.height} pixels · local Windows OCR ({self.data['language']})"
                  ' · word confidence unavailable').grid(row=1,sticky='w',pady=(1,5))
        panes = ttk.Panedwindow(shell,orient='horizontal')
        panes.grid(row=2,sticky='nsew')
        image_pane = ttk.Frame(panes)
        panes.add(image_pane,weight=3)
        image_pane.columnconfigure(0,weight=1)
        image_pane.rowconfigure(1,weight=1)
        toolbar = ttk.Frame(image_pane)
        toolbar.grid(row=0,column=0,columnspan=2,sticky='w')
        self.zoom = tk.BooleanVar(win,False)
        self.boxes = tk.BooleanVar(win,True)
        ttk.Checkbutton(toolbar,text='Actual pixels',variable=self.zoom,command=self.draw).pack(side='left')
        ttk.Checkbutton(toolbar,text='Word boxes',variable=self.boxes,command=self.draw).pack(side='left')
        self.canvas = tk.Canvas(image_pane,width=240,height=175,background='#363b40',highlightthickness=0)
        self.canvas.grid(row=1,column=0,sticky='nsew')
        sy = ttk.Scrollbar(image_pane,orient='vertical',command=self.canvas.yview)
        sx = ttk.Scrollbar(image_pane,orient='horizontal',command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
        sy.grid(row=1,column=1,sticky='ns')
        sx.grid(row=2,column=0,sticky='ew')
        self.canvas.bind('<Configure>', self.schedule_draw)
        self.canvas.bind('<Button-1>',self.select_box)
        right = ttk.Frame(panes,padding=(6,2))
        panes.add(right,weight=2)
        right.columnconfigure(0,weight=1)
        right.rowconfigure(3,weight=1)
        ttk.Label(right,text='Recognized line').grid(row=0,sticky='w')
        self.line = ttk.Combobox(right,state='readonly',width=19,
            values=[f"{r['line']}  {r['text'][:65]}" for r in self.lines])
        self.line.grid(row=1,sticky='ew')
        self.line.bind('<<ComboboxSelected>>',lambda _:self.select_line(self.line.current()))
        ttk.Label(right,text='Raw OCR').grid(row=2,sticky='w',pady=(6,1))
        self.raw = ScrolledText(right,height=3,width=20,wrap='word',state='disabled')
        self.raw.grid(row=3,sticky='nsew')
        if self.include:
            ttk.Label(right,text='Owner correction for this line').grid(row=4,sticky='w',pady=(6,1))
            self.edit = tk.StringVar(win)
            self.editor = ttk.Entry(right,textvariable=self.edit,width=20)
            self.editor.grid(row=5,sticky='ew')
            self.edit.trace_add('write',self.edited)
            ttk.Button(right,text='Restore raw line',command=self.restore_line).grid(row=6,sticky='w',pady=(4,0))
        else:
            ttk.Label(right,text='Retained owner correction').grid(row=4,sticky='w',pady=(6,1))
            self.corrected = ScrolledText(right,height=3,width=20,wrap='word',state='disabled')
            self.corrected.grid(row=5,sticky='nsew')
            right.rowconfigure(5,weight=1)
        self.status = tk.StringVar(win)
        ttk.Label(shell,textvariable=self.status,wraplength=730).grid(row=3,sticky='w',pady=4)
        footer = ttk.Frame(shell)
        footer.grid(row=4,sticky='ew')
        ttk.Button(footer,text='Page text and details',command=self.details).pack(side='left')
        if self.include:
            ttk.Button(footer,text='Include this reviewed page',command=self.commit).pack(side='left',padx=4)
        else:
            self.raw_button = ttk.Button(footer,text='Use raw OCR line',command=lambda:self.commit('raw_ocr'))
            self.raw_button.pack(side='left',padx=3)
            self.correction_button = ttk.Button(footer,text='Use owner correction',command=lambda:self.commit('owner_corrected'))
            self.correction_button.pack(side='left')
        ttk.Button(footer,text='Close',command=self.close).pack(side='right')
        win.bind('<Destroy>',self.destroyed,add='+')
        win.protocol('WM_DELETE_WINDOW',self.close)
        win.deiconify()
        win.grab_set()
        self.select_line(0)

    def select_line(self, index):
        if not self.lines:
            self.line.configure(state='disabled')
            _readonly(self.raw, 'No text recognized on this page.')
            if self.include:
                self.editor.configure(state='disabled')
            else:
                _readonly(self.corrected,self.data.get('corrected_text') or 'No owner correction retained.')
                self.raw_button.configure(state='disabled')
                self.correction_button.configure(state='disabled')
            self.status.set('You can inspect the retained image. OCR supplied no line to cite.')
            self.draw()
            return
        self.line_index = index
        self.line.current(index)
        _readonly(self.raw,self.original[index])
        if self.include:
            self.updating = True
            try:
                self.edit.set(self.edits.get(index,self.original[index]))
            finally:
                self.updating = False
            self.edit_status()
        else:
            owner = self.data.get('corrected_text')
            owner_lines = owner.split('\n') if owner is not None else []
            value = owner_lines[index] if len(owner_lines) == len(self.lines) else None
            _readonly(self.corrected, ('No owner correction retained.' if owner is None else
                      value if value is not None else 'See the complete owner transcription in Page text and details.'))
            self.correction_button.configure(state='normal' if owner and owner.strip() else 'disabled')
            self.status.set('Compare the image and both readings before choosing an evidence passage.')
        self.draw()

    def edited(self,*_):
        if self.updating or not self.lines:
            return
        value = self.edit.get()
        if value == self.original[self.line_index]:
            self.edits.pop(self.line_index,None)
        else:
            self.edits[self.line_index] = value
        self.edit_status()

    def edit_status(self):
        count = len(self.edits)
        self.status.set(f'{count} corrected line{"s" if count != 1 else ""}. '
                       'Inclusion keeps the image and raw OCR alongside any owner correction.')

    def restore_line(self):
        if self.lines:
            self.edit.set(self.original[self.line_index])

    def owner_text(self):
        if not self.include:
            return self.data.get('corrected_text')
        return '\n'.join(self.edits.get(i,line) for i,line in enumerate(self.original)) if self.edits else None

    def schedule_draw(self,_=None):
        if self.redraw_id is None:
            self.redraw_id = self.window.after_idle(self.redraw)

    def redraw(self):
        self.redraw_id = None
        self.draw()

    def draw(self):
        canvas = self.canvas
        width,height = max(1,canvas.winfo_width()), max(1,canvas.winfo_height())
        if width<=1 or height<=1:
            return
        factor = 1 if self.zoom.get() else max(1,ceil(self.width/width),ceil(self.height/height))
        if factor != self.factor:
            self.factor = factor
            self.fit_image = self.photo if factor==1 else self.photo.subsample(factor)
        canvas.delete('all')
        canvas.create_image(0,0,anchor='nw',image=self.fit_image)
        canvas.configure(scrollregion=(0,0,self.fit_image.width(),self.fit_image.height()))
        selected = self.lines[self.line_index]['line'] if self.lines else None
        if self.boxes.get():
            for w in self.data['words']:
                x,y = w['x']/factor,w['y']/factor
                canvas.create_rectangle(x,y,x+w['width']/factor,y+w['height']/factor,
                         width=2 if w['line']==selected else 1,
                         outline='#d64101' if w['line']==selected else '#4377a7')

    def select_box(self,event):
        if not self.boxes.get() or not self.factor:
            return
        x = self.canvas.canvasx(event.x)*self.factor
        y = self.canvas.canvasy(event.y)*self.factor
        word = next((w for w in self.data['words'] if w['x']<=x<=w['x']+w['width']
                     and w['y']<=y<=w['y']+w['height']), None)
        if word:
            index = next((i for i,r in enumerate(self.lines) if r['line']==word['line']),None)
            if index is not None:
                self.select_line(index)

    def details(self):
        win = tk.Toplevel(self.window)
        win.title('PDF page text and source identity')
        win.transient(self.window)
        win.geometry(f'{min(720,self.window.winfo_screenwidth()-80)}x{min(440,self.window.winfo_screenheight()-120)}')
        text = ScrolledText(win,width=44,height=12,wrap='word')
        text.pack(fill='both',expand=True,padx=6,pady=4)
        info = self.data
        values = [f"Physical page {info['page']} of {info['page_count']} · {self.width} × {self.height} pixels",
                  f"Source SHA-256  {info['source_sha256']}",f"Render SHA-256  {info['render_sha256']}",
                  f"{info['renderer']} · {info['ocr_engine']} · {info['language']}",
                  'Word boxes use top-left raster pixels. OCR supplies no confidence score.',
                  'Raw page OCR',info['raw_text'],'Owner transcription',self.owner_text() or 'No owner transcription.']
        _readonly(text,'\n\n'.join(values))
        def close():
            win.destroy()
            _restore_grab(self.window)
        ttk.Button(win,text='Close',command=close).pack(anchor='e',padx=6,pady=4)
        win.protocol('WM_DELETE_WINDOW',close)
        win.grab_set()

    def commit(self, kind=None):
        try:
            if self.include:
                owner = self.owner_text()
                if owner is not None and (not owner.strip() or any('\r' in v or '\n' in v for v in self.edits.values())):
                    raise ValueError('Enter a single-line correction per row and keep at least one nonempty line.')
                self.include(owner)
            else:
                body = self.data['raw_text'] if kind=='raw_ocr' else self.owner_text()
                lines = self.original if kind=='raw_ocr' else body.split('\n')
                span = _line_span(body,lines,self.line_index) if len(lines)==len(self.lines) else None
                self.choose(kind,span)
            self.close()
        except Exception as exc:
            self.status.set(str(exc))

    def close(self):
        self.window.destroy()
        _restore_grab(self.prior)

    def destroyed(self, event):
        if event.widget is self.window and self.redraw_id is not None:
            self.window.after_cancel(self.redraw_id)
            self.redraw_id = None


def author_label(source):
    if source.get('pdf_evidence'):
        return 'Reviewed PDF page + original · '
    return 'Passages + original · ' if source.get('extract_passages') else ''


class PdfAuthor:
    def pdf_session(self, expected=None):
        from .skills import owner_guard
        owner_guard(self.app.store)
        session = self.app.session
        if getattr(self.app,'selected_project',None) or expected is not None and session != expected:
            raise ValueError('Review this page in its originating standalone public conversation.')
        if self.need_session and self.need_session != session:
            raise ValueError('Return to the originating research brief.')
        self.trust._session(session)
        return session

    def preview_pdf(self):
        if not self._guard():
            return
        try:
            session = self.pdf_session()
            selected = self.source_list.curselection()
            location = self._source_location(self.sources[selected[0]]) if len(selected)==1 else ''
            if not location or location.lower().startswith(('http://','https://')) or Path(location).suffix.lower()!='.pdf':
                location = filedialog.askopenfilename(parent=self.host,title='Choose a local PDF',
                                                      filetypes=[('PDF documents','*.pdf')])
                if not location:
                    return
                self._add([location])
            i = next(i for i,item in enumerate(self.sources) if self._source_location(item)==location)
            self.source_list.selection_clear(0,'end')
            self.source_list.selection_set(i)
            self.source_list.see(i)
            page = simpledialog.askinteger('Review one PDF page',
                      'Physical page number (first page = 1)\n'
                      'Local English (UK) OCR · one page · up to 64 MiB per PDF',
                      initialvalue=1,minvalue=1,parent=self.host)
            if page is None:
                return
            self._start('pdf_page',preview_page,(location,page),{},subject=(session,i,location))
        except Exception as exc:
            self.status.set(str(exc))

    def pdf_result(self,subject,preview):
        session,i,path = subject
        try:
            self.pdf_session(session)
            if i>=len(self.sources) or self._source_location(self.sources[i]) != path:
                raise ValueError('The selected source changed. Its page was left out of the brief.')
            def include(owner):
                self.pdf_session(session)
                if not self._guard() or i>=len(self.sources) or self._source_location(self.sources[i])!=path:
                    raise ValueError('The source selection changed. Review its current page again.')
                current = self.sources[i]
                details = dict(current) if isinstance(current,dict) else {'path':path}
                descriptor = pdf_evidence.selection(preview, corrected_text=owner)
                for key in ('extract_passages','preview_digest'):
                    details.pop(key,None)
                details['pdf_evidence'] = descriptor
                self.sources[i] = details
                self.source_list.delete(i)
                self.source_list.insert(i, f"Reviewed PDF page {preview['page']} + original · {details.get('label') or path}")
                self.source_list.selection_set(i)
                self.status.set(f"Physical page {preview['page']} selected. The packet will carry its render, raw OCR "
                                + ('and separate owner correction.' if owner is not None else 'and original PDF.'))
            PageDialog(self.host,preview,name=Path(path).name,include=include)
            self.status.set('Review the page against its image before including it in the authoring packet.')
        except Exception as exc:
            self.status.set(str(exc))

    def clear_pdf(self):
        selected = self.source_list.curselection()
        if len(selected)!=1:
            return False
        i = selected[0]
        current = self.sources[i]
        if not isinstance(current,dict) or 'pdf_evidence' not in current:
            return False
        if not self._guard():
            return True
        details = dict(current)
        details.pop('pdf_evidence')
        self.sources[i] = details
        self.source_list.delete(i)
        self.source_list.insert(i,' · '.join(v for v in (details.get('label'),details.get('locator'),details['path']) if v))
        self.source_list.selection_set(i)
        self.status.set('The original PDF is selected. Its reviewed page has been removed from this brief.')
        return True


class PdfReview:
    def pdf_bundle(self):
        return pdf_evidence.is_pdf(self.sources[self._source_id()])

    def pick_pdf_row(self,row):
        self.derived = row
        self.raw = row['text']
        self._page(1)
        kind = 'Raw machine OCR' if row['kind']=='raw_ocr' else 'Owner-corrected transcription'
        self.location.set(f"{kind} · physical page {row['page']}\n{row['passage_id']}")

    def browse_pdf(self):
        try:
            self._owner()
            key = self._source_id()
            result = self.pdf_page_data
            if result is None:
                raise ValueError('The stored page has not finished verification.')
            def choose(kind,span):
                self._owner()
                if self._source_id()!=key or not self.bundle:
                    raise ValueError('The selected source changed. Reopen its PDF page.')
                row = next((r for r in self.bundle[1] if r['kind']==kind),None)
                if row is None:
                    raise ValueError('This page has no retained text of the chosen kind.')
                body = result['raw_text'] if kind=='raw_ocr' else result['corrected_text']
                if row['text']!=body:
                    raise ValueError('The displayed text differs from the evidence passage.')
                self.pick_pdf_row(row)
                if span is None:
                    self.status.set('The line layout differs from the page text. Highlight an exact quotation '
                                    'and choose Record highlighted source quote.')
                    return
                start,end = span
                quote = body[start:end]
                anchor = self.trust.anchor(self.revision,self.skill_id,key,start,end,quote=quote,
                                          passage_id=row['passage_id'])
                if anchor['status']!='resolved':
                    raise ValueError('The selected line could not be resolved against the admitted source.')
                self.anchors[key] = anchor
                self._state()
                self.status.set('The selected PDF line is recorded for this review. Compare the source '
                                'and proposed guidance before choosing a publication decision.')
            PageDialog(self.window,result,name=self.sources[key]['label'],choose=choose)
        except Exception as exc:
            self.status.set(str(exc))
