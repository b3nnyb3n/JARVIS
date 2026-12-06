"""Presentation helpers; no persistence, dispatch or release authorization."""
import tkinter as tk
from tkinter import ttk


def _register_page_wheel(owner):
    """Route ordinary surface wheel events to the nearest owned page only."""
    if getattr(owner, '_jarvis_scroll_wheel_bound', False):
        return
    # Exact inert widget types. Preserve native editors, lists, selectors,
    # scrollbars, custom controls and their existing wheel semantics.
    plain = (tk.Frame, tk.LabelFrame, tk.Label, tk.Button,
             ttk.Frame, ttk.Labelframe, ttk.Label, ttk.Button,
             ttk.Checkbutton, ttk.Radiobutton, ttk.Separator)

    def scroll(event):
        widget = event.widget
        try:
            if not isinstance(widget, tk.Misc) or not widget.winfo_ismapped():
                return
            # Preserve Shift/Ctrl/Alt modified gestures.
            if event.state & (0x0001 | 0x0004 | 0x0008 | 0x20000):
                return
            if type(widget) not in plain and not (
                    type(widget) is tk.Canvas and
                    getattr(widget, '_jarvis_scroll_canvas', None) is widget):
                return
            if widget.bind('<MouseWheel>') or widget.bind_class(
                    widget.winfo_class(), '<MouseWheel>'):
                return
            ancestor = widget
            while ancestor is not None:
                target = getattr(ancestor, '_jarvis_scroll_canvas', None)
                if target is not None:
                    break
                if isinstance(ancestor, tk.Canvas) or ancestor.bind('<MouseWheel>'):
                    return
                ancestor = getattr(ancestor, 'master', None)
            else:
                return
            if not target.winfo_ismapped():
                return
            delta = int(event.delta)
            if not delta:
                return
            lo, hi = target.yview()
            if (delta > 0 and lo <= 0) or (delta < 0 and hi >= 1):
                target._jarvis_wheel_remainder = 0
                return 'break'
            total = getattr(target, '_jarvis_wheel_remainder', 0) + delta
            steps = (abs(total) // 120) * (1 if total >= 0 else -1)
            target._jarvis_wheel_remainder = total - steps * 120
            if steps:
                target.yview_scroll(-steps, 'units')
            return 'break'
        except tk.TclError:
            return

    owner.bind('<MouseWheel>', scroll, add='+')
    owner._jarvis_scroll_wheel_bound = True


def register_scroll_body(canvas, body):
    """Reveal the focused descendant of an owned page, without changing focus."""
    body._jarvis_scroll_canvas = canvas
    owner = body.winfo_toplevel()
    canvas._jarvis_scroll_canvas = canvas
    _register_page_wheel(owner)
    if getattr(owner, '_jarvis_scroll_focus_bound', False):
        return

    def reveal(event):
        widget = event.widget
        try:
            if not isinstance(widget, tk.Misc) or owner.focus_get() is not widget:
                return
            ancestor = widget
            while ancestor is not None:
                target = getattr(ancestor, '_jarvis_scroll_canvas', None)
                if target is not None:
                    if not target.winfo_ismapped() or not widget.winfo_ismapped():
                        return
                    bounds = target.bbox('all')
                    height = target.winfo_height()
                    if not bounds or height <= 1 or bounds[3] - bounds[1] <= height:
                        return
                    view_top = target.canvasy(0)
                    view_bottom = view_top + height
                    top = view_top + widget.winfo_rooty() - target.winfo_rooty()
                    bottom = top + widget.winfo_height()
                    if top >= view_top and bottom <= view_bottom:
                        return
                    if widget.winfo_height() >= height:
                        # Keep a tall editor's current view if it already overlaps.
                        if top < view_bottom and bottom > view_top:
                            return
                        desired = top
                    else:
                        desired = top - 2 if top < view_top else bottom - height + 2
                    target.yview_moveto((desired - bounds[1]) / (bounds[3] - bounds[1]))
                    return
                ancestor = getattr(ancestor, 'master', None)
        except tk.TclError:
            # A destroyed widget or closed page is no longer a focus target.
            return

    # One binding on this window's normal bindtag; never bind_all or poll.
    owner.bind('<FocusIn>', reveal, add='+')
    owner._jarvis_scroll_focus_bound = True


def scrolled_body(host):
    """Keep a longer ordered workflow reachable at smaller window heights."""
    canvas = tk.Canvas(host, highlightthickness=0, background='#14273a')
    scroll = ttk.Scrollbar(host, orient='vertical', command=canvas.yview)
    scroll.pack(side='right', fill='y')
    canvas.configure(yscrollcommand=scroll.set)
    canvas.pack(fill='both', expand=True)
    body = ttk.Frame(canvas)
    window = canvas.create_window((0, 0), window=body, anchor='nw')
    body.bind('<Configure>', lambda _: canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))
    register_scroll_body(canvas, body)
    return body


def actions(parent, app, items, *, title=None):
    """Keep actions in reading/tab order, in rows of at most three."""
    row = ttk.LabelFrame(parent, text=title, padding=3) if title else ttk.Frame(parent)
    row.pack(fill='x', pady=3)
    for i, (label, callback) in enumerate(items):
        ttk.Button(row, text=label, command=lambda f=callback: app.project_action(f)).grid(
            row=i // 3, column=i % 3, sticky='ew', padx=2, pady=2)
        row.columnconfigure(i % 3, weight=1)
    return row


def copy_text(app, getter):
    """Copy only on click, using current visible text; never use for gated payloads."""
    if app.busy:
        app.status.set('Wait for the current operation before copying.')
        return False
    try:
        text = getter()
        if not isinstance(text, str) or not text.strip():
            app.status.set('Nothing to copy yet.')
            return False
        app.root.clipboard_clear()
        app.root.clipboard_append(text)
    except Exception:
        app.status.set('Clipboard copy failed. Select the text and use Ctrl+C.')
        return False
    app.status.set('Copied to clipboard. No delivery or execution recorded.')
    return True


def copy_button(parent, app, label, getter):
    button = ttk.Button(parent, text=label, command=lambda: copy_text(app, getter))
    button.pack(anchor='w', pady=3)
    return button
