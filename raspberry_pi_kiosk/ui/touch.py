"""Single, in-window touch editor. No OS keyboard, suggestions or persistent input history."""
import re
import tkinter as tk
import customtkinter as ctk

from ui.theme import (ACCENT_BLUE, BG_CARD, BG_CARD_HOVER, BG_DARK, BG_SURFACE,
                      TEXT_CYAN, TEXT_PRIMARY, WARNING)


def mobile_digits(value):
    if not re.fullmatch(r"(?:\+?91[ -]?)?[0-9]{10}", value.strip()):
        return ""
    return value.strip()[-10:]


def valid_code(value):
    return bool(re.fullmatch(r"[0-9]{6}", value))


def attach_keyboard(entry, title, *, kind="text", limit=100, changed=None, sensitive=False):
    """Open on touch. Tab navigation and physical keyboards continue to work."""
    def open_editor(_event):
        if entry.cget("state") == "normal":
            entry.winfo_toplevel().keyboard.open(entry, title, kind, limit, changed, sensitive)

    entry.configure(exportselection=False)
    entry.bind("<ButtonRelease-1>", open_editor)
    if sensitive:
        entry.configure(show="*")
        entry.bind("<<Copy>>", lambda _: "break")
        entry.bind("<<Cut>>", lambda _: "break")


class TouchKeyboard(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG_DARK, corner_radius=0)
        self.target = None
        self.changed = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self.title = ctk.CTkLabel(self, text="", text_color=TEXT_CYAN, font=ctk.CTkFont(size=18, weight="bold"))
        self.title.grid(row=0, column=0, pady=(10, 4))
        self.input = tk.Entry(self, font=("Arial", -22), bg=BG_SURFACE, fg=TEXT_PRIMARY,
                              insertbackground=TEXT_PRIMARY, relief="flat", exportselection=False,
                              validate="key", validatecommand=(self.register(self._allowed), "%P"))
        self.input.grid(row=1, column=0, sticky="ew", padx=24, pady=4, ipady=10)
        self.input.bind("<Return>", lambda _: self.finish())
        self.input.bind("<<Copy>>", lambda _: "break")
        self.input.bind("<<Cut>>", lambda _: "break")
        self.input.bind("<Escape>", self._cancel)
        self.pad = tk.Frame(self, background=BG_DARK)
        self.pad.grid(row=2, column=0, sticky="nsew", padx=20, pady=6)
        self.actions = tk.Frame(self, background=BG_DARK, height=56)
        self.actions.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 12))
        self.actions.grid_propagate(False)
        self.actions.grid_rowconfigure(0, weight=1)
        for i, (label, action) in enumerate([("Cancel", self.dismiss), ("Clear", self.clear),
                                               ("Backspace", self.backspace), ("Done", self.finish)]):
            self._button(self.actions, label, action, i, accent=i == 3)

    def _button(self, parent, label, action, column, accent=False):
        parent.grid_columnconfigure(column, weight=1, uniform="key")
        btn = tk.Button(parent, text=label, command=action, width=1, font=("Arial", -18, "bold"),
                        relief="flat", bg=ACCENT_BLUE if accent else BG_CARD,
                        fg=TEXT_PRIMARY, activebackground=BG_CARD_HOVER, activeforeground=TEXT_CYAN,
                        borderwidth=0, highlightthickness=0, takefocus=False)
        btn.grid(row=0, column=column, sticky="nsew", padx=3, pady=3)

    def open(self, target, title, kind, limit, changed, sensitive):
        self.dismiss()
        self.target, self.changed = target, changed
        self.kind, self.limit, self.upper = kind, limit, kind == "roll" or not target.get()
        self.title.configure(text=title, text_color=TEXT_CYAN)
        self.input.configure(show="*" if sensitive else "")
        self.input.insert(0, target.get())
        self._layout()
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.input.focus_set()
        self.input.icursor("end")
        self.input.xview_moveto(1)

    def _layout(self):
        for child in self.pad.winfo_children():
            child.destroy()
        if self.kind in ("phone", "code"):
            rows = ["123", "456", "789", "0"]
        else:
            rows = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm", ["Shift", "'", "-", "Space", ".", ",", "?", "/"]]
        for i, keys in enumerate(rows):
            self.pad.grid_rowconfigure(i, weight=1, uniform="row")
            row = tk.Frame(self.pad, background=BG_DARK)
            row.grid(row=i, column=0, sticky="nsew")
            row.grid_rowconfigure(0, weight=1)
            for j, key in enumerate(keys):
                key = key.upper() if self.upper and len(key) == 1 else key
                self._button(row, key, lambda k=key: self.press(k), j)
        self.pad.grid_columnconfigure(0, weight=1)
        self.pad.grid_rowconfigure(len(rows), weight=0, uniform="")

    def _allowed(self, value):
        if not self.target or not value:
            return True
        valid = len(value) <= self.limit and (self.kind not in ("phone", "code") or
                                              (value.isascii() and value.isdigit()))
        if not valid:
            self.title.configure(text=f"Enter up to {self.limit} " +
                                 ("digits" if self.kind in ("phone", "code") else "characters"),
                                 text_color=WARNING)
        return valid

    def press(self, key):
        if key == "Shift":
            self.upper = not self.upper
            self._layout()
            return
        if self.input.selection_present():
            self.input.delete("sel.first", "sel.last")
        self.input.insert("insert", " " if key == "Space" else key)
        self.input.xview("insert")
        if self.kind == "text" and self.upper and len(key) == 1 and key.isalpha():
            self.upper = False
            self._layout()

    def backspace(self):
        if self.input.selection_present():
            self.input.delete("sel.first", "sel.last")
        elif self.input.index("insert"):
            self.input.delete(self.input.index("insert") - 1)

    def clear(self):
        self.input.delete(0, "end")

    def finish(self):
        target, value, changed = self.target, self.input.get(), self.changed
        self.dismiss()
        if target and target.winfo_exists() and target.cget("state") == "normal" and target.get() != value:
            target.delete(0, "end")
            target.insert(0, value)
            if changed:
                changed()

    def _cancel(self, _event):
        self.dismiss()
        return "break"

    def dismiss(self):
        self.target = self.changed = None
        self.clear()
        self.place_forget()
        self.master.focus_set()
