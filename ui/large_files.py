"""
large_files.py
--------------
Page 4 - Large File Hunter
Find files eating your storage silently. Filter by size and type.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import os
import subprocess
from pathlib import Path

from core.scanner import get_drive_list, find_large_files, format_size, BackgroundScanner
from core.cleaner import prepare_delete_confirmation, execute_delete
from core.logger import log_delete_summary
from core.protector import is_protected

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
FONT_MONO  = ("Arial", 10)

SIZE_PRESETS = [
    ("50 MB+",  50  * 1024 * 1024),
    ("100 MB+", 100 * 1024 * 1024),
    ("250 MB+", 250 * 1024 * 1024),
    ("500 MB+", 500 * 1024 * 1024),
    ("1 GB+",   1024 * 1024 * 1024),
]

EXT_GROUPS = {
    "All Files":        None,
    "Archives":         [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Disk Images":      [".iso", ".img", ".vhd", ".vmdk"],
    "Video":            [".mp4", ".mkv", ".avi", ".mov", ".wmv"],
    "Logs":             [".log"],
    "Backups":          [".bak", ".old", ".backup"],
    "Executables":      [".exe", ".msi"],
}


class LargeFilesPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._scanner = BackgroundScanner()
        self._results = []
        self._all_results = []
        self._check_vars = {}
        self._selected_drive = tk.StringVar(value="C:\\")
        self._size_preset = tk.StringVar(value="100 MB+")
        self._ext_group   = tk.StringVar(value="All Files")
        self._permanent_delete = tk.BooleanVar(value=False)
        self._sort_col = "size"
        self._sort_asc = False
        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="LARGE FILE HUNTER", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Controls
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")
        self._drive_menu = ttk.Combobox(ctrl, textvariable=self._selected_drive,
                                         state="readonly", font=FONT_BODY, width=8)
        self._drive_menu.pack(side="left", padx=6)

        tk.Label(ctrl, text="Min Size:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left", padx=(12, 4))
        size_menu = ttk.Combobox(ctrl, textvariable=self._size_preset,
                                  values=[s[0] for s in SIZE_PRESETS],
                                  state="readonly", font=FONT_BODY, width=10)
        size_menu.pack(side="left", padx=4)

        tk.Label(ctrl, text="Type:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left", padx=(12, 4))
        ext_menu = ttk.Combobox(ctrl, textvariable=self._ext_group,
                                 values=list(EXT_GROUPS.keys()),
                                 state="readonly", font=FONT_BODY, width=12)
        ext_menu.pack(side="left", padx=4)

        tk.Button(
            ctrl, text="FIND LARGE FILES", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=16, pady=7,
            cursor="hand2", command=self._start_scan,
        ).pack(side="left", padx=12)

        tk.Checkbutton(
            ctrl, text="Permanent Delete",
            variable=self._permanent_delete,
            font=FONT_SMALL, bg=BG, fg=DANGER_COL,
        ).pack(side="left", padx=8)

        # Progress
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)
        self._status_var = tk.StringVar(value="Select a drive and click Find Large Files.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Action row
        btn_row = tk.Frame(self, bg=BG, padx=24, pady=4)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="SELECT ALL", font=FONT_SMALL,
                  bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=5,
                  cursor="hand2", command=self._select_all).pack(side="left", padx=4)
        tk.Button(btn_row, text="DESELECT ALL", font=FONT_SMALL,
                  bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=5,
                  cursor="hand2", command=self._deselect_all).pack(side="left", padx=4)

        self._total_label = tk.Label(btn_row, text="Selected: 0 B",
                                      font=FONT_BODY, bg=BG, fg=ACCENT)
        self._total_label.pack(side="left", padx=12)

        self._delete_btn = tk.Button(
            btn_row, text="DELETE SELECTED", font=("Arial", 11, "bold"),
            bg=DANGER_COL, fg="#FFFFFF", relief="flat", padx=16, pady=5,
            cursor="hand2", command=self._delete_selected, state="disabled",
        )
        self._delete_btn.pack(side="right", padx=4)

        # Table header
        col_frame = tk.Frame(self, bg=CARD_BG, bd=1, relief="solid")
        col_frame.pack(fill="x", padx=24, pady=2)
        for label, width, sort_key in [
            ("",          4,   None),
            ("FILE NAME", 32,  "name"),
            ("SIZE",      12,  "size"),
            ("TYPE",      8,   "type"),
            ("MODIFIED",  14,  "modified"),
            ("PATH",      30,  None),
        ]:
            btn = tk.Button(
                col_frame, text=label, font=("Arial", 9, "bold"),
                bg=CARD_BG, fg=TEXT, relief="flat", bd=0, width=width, anchor="w",
                cursor="hand2" if sort_key else "arrow",
                command=(lambda k=sort_key: self._sort_by(k)) if sort_key else None,
            )
            btn.pack(side="left", padx=2, pady=4)

        # Scrollable list
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=2)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._list_frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=self._list_frame, anchor="nw")
        self._list_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

    def _refresh_drives(self):
        drives = get_drive_list()
        self._drive_menu["values"] = drives
        if drives:
            self._selected_drive.set(drives[0])

    def _get_min_size(self):
        label = self._size_preset.get()
        for name, val in SIZE_PRESETS:
            if name == label:
                return val
        return 100 * 1024 * 1024

    def _get_extensions(self):
        group = self._ext_group.get()
        return EXT_GROUPS.get(group)

    def _start_scan(self):
        drive = self._selected_drive.get()
        min_size = self._get_min_size()
        extensions = self._get_extensions()

        self._progress.start(10)
        self._status_var.set(f"Scanning {drive} for files larger than {self._size_preset.get()}...")
        self._delete_btn.config(state="disabled")
        self._clear_list()

        def on_progress(current):
            short = current[-50:] if len(current) > 50 else current
            self._status_var.set(f"Scanning: {short}")

        def run():
            results = find_large_files(
                drive,
                min_size_bytes=min_size,
                extensions=extensions,
                progress_callback=on_progress,
            )
            self._all_results = results
            self._results = results[:]
            self.after(0, self._display_results)

        threading.Thread(target=run, daemon=True).start()

    def _clear_list(self):
        self._check_vars.clear()
        for w in self._list_frame.winfo_children():
            w.destroy()

    def _display_results(self):
        self._progress.stop()
        self._clear_list()

        if not self._results:
            tk.Label(self._list_frame, text="No large files found with current filters.",
                     font=FONT_BODY, bg=BG, fg=SAFE_COL, pady=20).pack()
            self._status_var.set("No results found.")
            return

        total = sum(r.size for r in self._results)
        self._status_var.set(
            f"{len(self._results)} large files found  |  Total: {format_size(total)}"
        )
        self._delete_btn.config(state="normal")

        for result in self._results:
            self._add_row(result)

    def _add_row(self, result):
        protected, _ = is_protected(result.path)
        row_bg = "#FFF8F8" if protected else BG

        row = tk.Frame(self._list_frame, bg=row_bg)
        row.pack(fill="x", pady=1)
        tk.Frame(self._list_frame, bg=BORDER, height=1).pack(fill="x")

        var = tk.BooleanVar(value=False)
        self._check_vars[result.path] = (var, result)

        tk.Checkbutton(row, variable=var, bg=row_bg,
                       command=self._update_total,
                       state="disabled" if protected else "normal").pack(side="left", padx=4)

        # Name
        tk.Label(row, text=result.name, font=FONT_MONO, bg=row_bg, fg=TEXT,
                 width=32, anchor="w").pack(side="left")

        # Size
        tk.Label(row, text=result.size_str(), font=FONT_MONO, bg=row_bg, fg=DANGER_COL,
                 width=12, anchor="e").pack(side="left")

        # Extension
        ext = Path(result.name).suffix.upper() or "FILE"
        tk.Label(row, text=ext, font=("Arial", 9), bg=row_bg, fg=TEXT_GRAY,
                 width=8).pack(side="left")

        # Modified
        tk.Label(row, text=result.modified_str(), font=("Arial", 9), bg=row_bg, fg=TEXT_GRAY,
                 width=14).pack(side="left")

        # Path (truncated)
        path_dir = str(Path(result.path).parent)
        short_path = path_dir[-40:] if len(path_dir) > 40 else path_dir
        tk.Label(row, text=short_path, font=("Arial", 8), bg=row_bg, fg=TEXT_GRAY,
                 anchor="w").pack(side="left", fill="x", expand=True)

        # Open location
        tk.Button(
            row, text="Open", font=("Arial", 8), bg=BG, fg=ACCENT,
            relief="flat", bd=0, cursor="hand2",
            command=lambda p=result.path: self._open_location(p),
        ).pack(side="right", padx=4)

    def _sort_by(self, col):
        if self._sort_col == col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = False

        if col == "size":
            self._results.sort(key=lambda r: r.size, reverse=not self._sort_asc)
        elif col == "name":
            self._results.sort(key=lambda r: r.name.lower(), reverse=self._sort_asc)
        elif col == "modified":
            self._results.sort(key=lambda r: r.last_modified, reverse=not self._sort_asc)
        elif col == "type":
            self._results.sort(key=lambda r: Path(r.name).suffix.lower(), reverse=self._sort_asc)

        self._display_results()

    def _select_all(self):
        for p, (var, result) in self._check_vars.items():
            protected, _ = is_protected(p)
            if not protected:
                var.set(True)
        self._update_total()

    def _deselect_all(self):
        for var, _ in self._check_vars.values():
            var.set(False)
        self._update_total()

    def _update_total(self):
        total = sum(r.size for var, r in self._check_vars.values() if var.get())
        self._total_label.config(text=f"Selected: {format_size(total)}")

    def _delete_selected(self):
        paths = [p for p, (var, _) in self._check_vars.items() if var.get()]
        if not paths:
            messagebox.showinfo("Nothing Selected", "Select at least one file to delete.")
            return

        confirm_data = prepare_delete_confirmation(paths)
        permanent = self._permanent_delete.get()
        msg = (
            f"Delete {confirm_data['safe_count']} files?\n"
            f"Total: {confirm_data['total_size_str']}\n"
            f"Method: {'PERMANENT' if permanent else 'Recycle Bin'}"
        )
        if not messagebox.askyesno("Confirm Delete", msg):
            return

        self._delete_btn.config(state="disabled")
        self._progress.start(10)

        def run():
            summary = execute_delete(paths, permanent=permanent)
            log_delete_summary(summary)
            self.after(0, lambda: self._on_done(summary))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, summary):
        self._progress.stop()
        messagebox.showinfo(
            "Delete Complete",
            f"Deleted: {summary.success_count} files\n"
            f"Failed:  {summary.fail_count} files\n"
            f"Freed:   {summary.total_freed_str}"
        )
        self._start_scan()

    def _open_location(self, path):
        try:
            subprocess.Popen(f'explorer /select,"{path}"')
        except Exception as e:
            messagebox.showerror("Error", str(e))
