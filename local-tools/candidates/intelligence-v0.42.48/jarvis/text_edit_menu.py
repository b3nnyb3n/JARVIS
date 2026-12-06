"""Windows mouse and keyboard context menu for the existing Tk text editors."""
from ctypes import windll
import tkinter as tk
from tkinter import ttk


class TextEditMenu:
    def __init__(self, root):
        self.menu = tk.Menu(root, tearoff=False)
        # Binding the widget classes also covers editors in dialogs opened later.
        for kind in ('Text', 'Entry', 'TEntry', 'Spinbox', 'TSpinbox', 'TCombobox'):
            root.bind_class(kind, '<Button-3>', self.open_mouse, add='+')
            root.bind_class(kind, '<Shift-F10>', self.open_keyboard, add='+')
            root.bind_class(kind, '<Menu>', self.open_keyboard, add='+')

    def open_mouse(self, event):
        return self.open(event.widget, event.x_root, event.y_root)

    def open_keyboard(self, event):
        widget = event.widget
        box = widget.bbox('insert')
        x, y, _, height = box or (3, 3, 0, 12)
        return self.open(widget, widget.winfo_rootx() + x, widget.winfo_rooty() + y + height)

    def open(self, widget, x, y):
        text = isinstance(widget, tk.Text)
        selected = bool(widget.tag_ranges('sel')) if text else widget.selection_present()
        writable = (not widget.instate(['disabled']) and not widget.instate(['readonly'])
                    if isinstance(widget, ttk.Widget) else str(widget.cget('state')) == 'normal')
        masked = not text and 'show' in widget.keys() and bool(widget.cget('show'))
        paste = writable and bool(windll.user32.IsClipboardFormatAvailable(13))
        self.menu.delete(0, 'end')
        for label, enabled in (('Cut', writable and selected and not masked),
                               ('Copy', selected and not masked), ('Paste', paste), ('Select All', True)):
            if label == 'Select All':
                self.menu.add_separator()
            virtual = '<<' + label.replace(' ', '') + '>>'
            self.menu.add_command(label=label, state='normal' if enabled else 'disabled',
                                  command=lambda v=virtual: widget.event_generate(v))
        # Posting a menu must not change the editor's selection or insertion mark.
        try:
            self.menu.tk_popup(x, y)
        finally:
            self.menu.grab_release()
        return 'break'
