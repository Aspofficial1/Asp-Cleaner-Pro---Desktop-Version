"""
settings.py
-----------
Page 9 - Settings
Control app behavior, exclusions, protected paths, and preferences.
Settings are saved to data/settings.json.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from pathlib import Path

from core.scanner import get_drive_list

BG         = "#FFFFFF"
TEXT       = "#000000"
TEXT_GRAY  = "#555555"
ACCENT     = "#0066FF"
SAFE_COL   = "#008000"
CAUTION    = "#CC8800"
DANGER_COL = "#CC0000"
BORDER     = "#DDDDDD"
CARD_BG    = "#F8F8F8"

FONT_TITLE = ("Arial", 20, "bold")
FONT_HEAD  = ("Arial", 13, "bold")
FONT_BODY  = ("Arial", 11)
FONT_SMALL = ("Arial", 9)

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "data" / "settings.json"

DEFAULT_SETTINGS = {
    "default_drive":        "C:\\",
    "scan_depth":           2,
    "min_file_size_mb":     0,
    "permanent_delete":     False,
    "show_hidden_files":    True,
    "scan_system_folders":  False,
    "auto_scan_on_startup": False,
    "show_file_count":      True,
    "exclusions":           [],
    "custom_protected":     [],
}


def load_settings() -> dict:
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                merged = DEFAULT_SETTINGS.copy()
                merged.update(saved)
                return merged
        except Exception:
            pass
    return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict):
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


class SettingsPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._settings = load_settings()
        self._vars = {}
        self._build_ui()
        self._load_into_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="SETTINGS", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Save / Reset buttons
        tk.Button(
            header, text="SAVE SETTINGS", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=16, pady=6,
            cursor="hand2", command=self._save,
        ).pack(side="right", padx=4)

        tk.Button(
            header, text="RESET DEFAULTS", font=FONT_SMALL,
            bg=BG, fg=DANGER_COL, relief="solid", bd=1, padx=12, pady=6,
            cursor="hand2", command=self._reset,
        ).pack(side="right", padx=4)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Scrollable content
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=4)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._content = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=self._content, anchor="nw")
        self._content.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

        self._build_general()
        self._build_toggles()
        self._build_exclusions()
        self._build_protected()

    def _section(self, title):
        frame = tk.Frame(self._content, bg=BG)
        frame.pack(fill="x", pady=(14, 2))
        tk.Label(frame, text=title, font=FONT_HEAD, bg=BG, fg=TEXT).pack(anchor="w")
        tk.Frame(self._content, bg=BORDER, height=1).pack(fill="x", pady=2)

    def _card(self):
        card = tk.Frame(self._content, bg=CARD_BG, bd=1, relief="solid", padx=16, pady=10)
        card.pack(fill="x", pady=4)
        return card

    def _build_general(self):
        self._section("GENERAL")
        card = self._card()

        # Default drive
        row = tk.Frame(card, bg=CARD_BG)
        row.pack(fill="x", pady=4)
        tk.Label(row, text="Default Scan Drive:", font=FONT_BODY, bg=CARD_BG, fg=TEXT,
                 width=28, anchor="w").pack(side="left")
        drives = get_drive_list()
        self._vars["default_drive"] = tk.StringVar()
        ttk.Combobox(row, textvariable=self._vars["default_drive"],
                     values=drives, state="readonly", font=FONT_BODY, width=10).pack(side="left")

        # Scan depth
        row2 = tk.Frame(card, bg=CARD_BG)
        row2.pack(fill="x", pady=4)
        tk.Label(row2, text="Scan Depth (folder levels):", font=FONT_BODY, bg=CARD_BG, fg=TEXT,
                 width=28, anchor="w").pack(side="left")
        self._vars["scan_depth"] = tk.IntVar()
        tk.Spinbox(row2, from_=1, to=10, textvariable=self._vars["scan_depth"],
                   font=FONT_BODY, width=6, relief="solid", bd=1).pack(side="left")
        tk.Label(row2, text="(deeper = slower scan)", font=FONT_SMALL,
                 bg=CARD_BG, fg=TEXT_GRAY).pack(side="left", padx=8)

        # Min file size
        row3 = tk.Frame(card, bg=CARD_BG)
        row3.pack(fill="x", pady=4)
        tk.Label(row3, text="Minimum File Size to Show (MB):", font=FONT_BODY, bg=CARD_BG, fg=TEXT,
                 width=28, anchor="w").pack(side="left")
        self._vars["min_file_size_mb"] = tk.IntVar()
        tk.Spinbox(row3, from_=0, to=1000, textvariable=self._vars["min_file_size_mb"],
                   font=FONT_BODY, width=6, relief="solid", bd=1).pack(side="left")
        tk.Label(row3, text="(0 = show all)", font=FONT_SMALL,
                 bg=CARD_BG, fg=TEXT_GRAY).pack(side="left", padx=8)

    def _build_toggles(self):
        self._section("BEHAVIOR TOGGLES")
        card = self._card()

        toggles = [
            ("permanent_delete",     "Default to Permanent Delete (no Recycle Bin)",   DANGER_COL),
            ("show_hidden_files",    "Show Hidden Files in Scan",                        TEXT),
            ("scan_system_folders",  "Scan System Folders (C:\\Windows etc.)",           DANGER_COL),
            ("auto_scan_on_startup", "Auto-Scan Default Drive on Startup",               TEXT),
            ("show_file_count",      "Show File Count in Folder Explorer",               TEXT),
        ]

        for key, label, color in toggles:
            row = tk.Frame(card, bg=CARD_BG)
            row.pack(fill="x", pady=3)
            self._vars[key] = tk.BooleanVar()
            tk.Checkbutton(
                row, variable=self._vars[key],
                text=label, font=FONT_BODY, bg=CARD_BG, fg=color,
                activebackground=CARD_BG,
            ).pack(anchor="w")

    def _build_exclusions(self):
        self._section("EXCLUSION LIST")
        card = self._card()

        tk.Label(card, text="Folders added here will NEVER be scanned or deleted.",
                 font=FONT_SMALL, bg=CARD_BG, fg=TEXT_GRAY).pack(anchor="w")

        list_frame = tk.Frame(card, bg=CARD_BG)
        list_frame.pack(fill="x", pady=6)

        self._excl_listbox = tk.Listbox(
            list_frame, font=FONT_BODY, bg="#F0F0F0", fg=TEXT,
            relief="solid", bd=1, height=5,
        )
        self._excl_listbox.pack(side="left", fill="x", expand=True)

        sb = tk.Scrollbar(list_frame, command=self._excl_listbox.yview)
        sb.pack(side="right", fill="y")
        self._excl_listbox.config(yscrollcommand=sb.set)

        btn_row = tk.Frame(card, bg=CARD_BG)
        btn_row.pack(fill="x")

        self._excl_entry = tk.Entry(btn_row, font=FONT_BODY, relief="solid", bd=1, width=40)
        self._excl_entry.pack(side="left", padx=4)

        tk.Button(
            btn_row, text="ADD", font=FONT_SMALL, bg=SAFE_COL, fg="#FFFFFF",
            relief="flat", padx=10, pady=4, cursor="hand2",
            command=self._add_exclusion,
        ).pack(side="left", padx=4)

        tk.Button(
            btn_row, text="REMOVE SELECTED", font=FONT_SMALL, bg=DANGER_COL, fg="#FFFFFF",
            relief="flat", padx=10, pady=4, cursor="hand2",
            command=self._remove_exclusion,
        ).pack(side="left", padx=4)

    def _build_protected(self):
        self._section("CUSTOM PROTECTED PATHS")
        card = self._card()

        tk.Label(card, text="Custom paths that will be blocked from deletion (in addition to built-in protection).",
                 font=FONT_SMALL, bg=CARD_BG, fg=TEXT_GRAY).pack(anchor="w")

        list_frame = tk.Frame(card, bg=CARD_BG)
        list_frame.pack(fill="x", pady=6)

        self._prot_listbox = tk.Listbox(
            list_frame, font=FONT_BODY, bg="#F0F0F0", fg=TEXT,
            relief="solid", bd=1, height=4,
        )
        self._prot_listbox.pack(side="left", fill="x", expand=True)

        sb = tk.Scrollbar(list_frame, command=self._prot_listbox.yview)
        sb.pack(side="right", fill="y")
        self._prot_listbox.config(yscrollcommand=sb.set)

        btn_row = tk.Frame(card, bg=CARD_BG)
        btn_row.pack(fill="x")

        self._prot_entry = tk.Entry(btn_row, font=FONT_BODY, relief="solid", bd=1, width=40)
        self._prot_entry.pack(side="left", padx=4)

        tk.Button(
            btn_row, text="ADD", font=FONT_SMALL, bg="#333333", fg="#FFFFFF",
            relief="flat", padx=10, pady=4, cursor="hand2",
            command=self._add_protected,
        ).pack(side="left", padx=4)

        tk.Button(
            btn_row, text="REMOVE SELECTED", font=FONT_SMALL, bg=DANGER_COL, fg="#FFFFFF",
            relief="flat", padx=10, pady=4, cursor="hand2",
            command=self._remove_protected,
        ).pack(side="left", padx=4)

        # Info about built-in protected paths
        self._section("BUILT-IN PROTECTED PATHS (READ ONLY)")
        info_card = self._card()
        from core.protector import SYSTEM_PROTECTED_PATHS
        for p in SYSTEM_PROTECTED_PATHS:
            tk.Label(info_card, text=p, font=("Arial", 9), bg=CARD_BG, fg=TEXT_GRAY,
                     anchor="w").pack(anchor="w")

    def _load_into_ui(self):
        s = self._settings

        drives = get_drive_list()
        if s.get("default_drive") in drives:
            self._vars["default_drive"].set(s.get("default_drive", "C:\\"))
        elif drives:
            self._vars["default_drive"].set(drives[0])

        self._vars["scan_depth"].set(s.get("scan_depth", 2))
        self._vars["min_file_size_mb"].set(s.get("min_file_size_mb", 0))
        self._vars["permanent_delete"].set(s.get("permanent_delete", False))
        self._vars["show_hidden_files"].set(s.get("show_hidden_files", True))
        self._vars["scan_system_folders"].set(s.get("scan_system_folders", False))
        self._vars["auto_scan_on_startup"].set(s.get("auto_scan_on_startup", False))
        self._vars["show_file_count"].set(s.get("show_file_count", True))

        self._excl_listbox.delete(0, "end")
        for p in s.get("exclusions", []):
            self._excl_listbox.insert("end", p)

        self._prot_listbox.delete(0, "end")
        for p in s.get("custom_protected", []):
            self._prot_listbox.insert("end", p)

    def _add_exclusion(self):
        path = self._excl_entry.get().strip()
        if path:
            self._excl_listbox.insert("end", path)
            self._excl_entry.delete(0, "end")

    def _remove_exclusion(self):
        sel = self._excl_listbox.curselection()
        for i in reversed(sel):
            self._excl_listbox.delete(i)

    def _add_protected(self):
        path = self._prot_entry.get().strip()
        if path:
            self._prot_listbox.insert("end", path)
            self._prot_entry.delete(0, "end")

    def _remove_protected(self):
        sel = self._prot_listbox.curselection()
        for i in reversed(sel):
            self._prot_listbox.delete(i)

    def _save(self):
        self._settings["default_drive"]        = self._vars["default_drive"].get()
        self._settings["scan_depth"]           = self._vars["scan_depth"].get()
        self._settings["min_file_size_mb"]     = self._vars["min_file_size_mb"].get()
        self._settings["permanent_delete"]     = self._vars["permanent_delete"].get()
        self._settings["show_hidden_files"]    = self._vars["show_hidden_files"].get()
        self._settings["scan_system_folders"]  = self._vars["scan_system_folders"].get()
        self._settings["auto_scan_on_startup"] = self._vars["auto_scan_on_startup"].get()
        self._settings["show_file_count"]      = self._vars["show_file_count"].get()
        self._settings["exclusions"]           = list(self._excl_listbox.get(0, "end"))
        self._settings["custom_protected"]     = list(self._prot_listbox.get(0, "end"))

        try:
            save_settings(self._settings)
            messagebox.showinfo("Saved", "Settings saved successfully.")
        except Exception as e:
            messagebox.showerror("Save Failed", str(e))

    def _reset(self):
        if not messagebox.askyesno("Reset", "Reset all settings to defaults?"):
            return
        self._settings = DEFAULT_SETTINGS.copy()
        self._load_into_ui()
        save_settings(self._settings)
        messagebox.showinfo("Reset", "Settings reset to defaults.")

    def get_settings(self) -> dict:
        return self._settings
