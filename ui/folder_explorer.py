"""
folder_explorer.py
------------------
Page 3 - Folder Size Explorer
Browse any drive/folder like a file explorer but with sizes shown.
Sort by size, navigate deep, checkbox select, delete selected.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
from pathlib import Path

from core.scanner import get_drive_list, scan_directory, format_size, BackgroundScanner
from core.cleaner import prepare_delete_confirmation, execute_delete
from core.logger import log_delete_summary
from core.protector import get_risk_level, is_protected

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

RISK_COLORS = {
    "SAFE":    "#008000",
    "CAUTION": "#CC8800",
    "DANGER":  "#CC0000",
}


class FolderExplorerPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._scanner = BackgroundScanner()
        self._current_path = ""
        self._history = []
        self._results = []
        self._check_vars = {}
        self._selected_drive = tk.StringVar(value="C:\\")
        self._permanent_delete = tk.BooleanVar(value=False)
        self._sort_col = "size"
        self._sort_asc = False
        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="FOLDER SIZE EXPLORER", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Drive + scan controls
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")
        self._drive_menu = ttk.Combobox(ctrl, textvariable=self._selected_drive,
                                         state="readonly", font=FONT_BODY, width=8)
        self._drive_menu.pack(side="left", padx=6)

        tk.Button(
            ctrl, text="SCAN ROOT", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=16, pady=7,
            cursor="hand2", command=self._scan_root,
        ).pack(side="left", padx=6)

        tk.Button(
            ctrl, text="UP", font=FONT_BODY,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=12, pady=7,
            cursor="hand2", command=self._go_up,
        ).pack(side="left", padx=4)

        tk.Button(
            ctrl, text="BACK", font=FONT_BODY,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=12, pady=7,
            cursor="hand2", command=self._go_back,
        ).pack(side="left", padx=4)

        tk.Checkbutton(
            ctrl, text="Permanent Delete",
            variable=self._permanent_delete,
            font=FONT_SMALL, bg=BG, fg=DANGER_COL,
        ).pack(side="left", padx=12)

        # Search
        tk.Label(ctrl, text="Search:", font=FONT_SMALL, bg=BG, fg=TEXT).pack(side="right", padx=4)
        self._search_var = tk.StringVar()
        self._search_var.trace("w", lambda *a: self._apply_filter())
        tk.Entry(ctrl, textvariable=self._search_var, font=FONT_SMALL, width=16,
                 relief="solid", bd=1).pack(side="right", padx=4)

        # Breadcrumb
        self._breadcrumb_var = tk.StringVar(value="No folder selected.")
        tk.Label(self, textvariable=self._breadcrumb_var, font=FONT_SMALL,
                 bg=CARD_BG, fg=TEXT_GRAY, anchor="w", padx=24, pady=4).pack(fill="x")

        # Progress
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)
        self._status_var = tk.StringVar(value="Select a drive and click Scan Root.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Action buttons
        btn_row = tk.Frame(self, bg=BG, padx=24, pady=4)
        btn_row.pack(fill="x")

        tk.Button(
            btn_row, text="SELECT ALL", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=5,
            cursor="hand2", command=self._select_all,
        ).pack(side="left", padx=4)

        tk.Button(
            btn_row, text="DESELECT ALL", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=5,
            cursor="hand2", command=self._deselect_all,
        ).pack(side="left", padx=4)

        self._total_label = tk.Label(btn_row, text="Selected: 0 B",
                                      font=FONT_BODY, bg=BG, fg=ACCENT)
        self._total_label.pack(side="left", padx=12)

        self._delete_btn = tk.Button(
            btn_row, text="DELETE SELECTED", font=("Arial", 11, "bold"),
            bg=DANGER_COL, fg="#FFFFFF", relief="flat", padx=16, pady=5,
            cursor="hand2", command=self._delete_selected, state="disabled",
        )
        self._delete_btn.pack(side="right", padx=4)

        tk.Button(
            btn_row, text="OPEN IN EXPLORER", font=FONT_SMALL,
            bg=BG, fg=ACCENT, relief="solid", bd=1, padx=10, pady=5,
            cursor="hand2", command=self._open_in_explorer,
        ).pack(side="right", padx=4)

        # Table header
        col_frame = tk.Frame(self, bg=CARD_BG, bd=1, relief="solid")
        col_frame.pack(fill="x", padx=24, pady=2)

        headers = [
            ("",          4,   None),
            ("NAME",      36,  "name"),
            ("SIZE",      12,  "size"),
            ("ITEMS",     8,   "item_count"),
            ("MODIFIED",  14,  "modified"),
            ("RISK",      8,   "risk"),
        ]

        self._col_labels = {}
        for label, width, sort_key in headers:
            btn = tk.Button(
                col_frame, text=label,
                font=("Arial", 9, "bold"),
                bg=CARD_BG, fg=TEXT,
                relief="flat", bd=0,
                width=width, anchor="w",
                cursor="hand2" if sort_key else "arrow",
                command=(lambda k=sort_key: self._sort_by(k)) if sort_key else None,
            )
            btn.pack(side="left", padx=2, pady=4)
            if sort_key:
                self._col_labels[sort_key] = btn

        # Results list frame (scrollable)
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=2)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._list_frame = tk.Frame(canvas, bg=BG)
        self._canvas_win = canvas.create_window((0, 0), window=self._list_frame, anchor="nw")
        self._list_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")
        ))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(self._canvas_win, width=e.width))
        self._canvas = canvas

    def _refresh_drives(self):
        drives = get_drive_list()
        self._drive_menu["values"] = drives
        if drives:
            self._selected_drive.set(drives[0])

    def _scan_root(self):
        drive = self._selected_drive.get()
        self._navigate_to(drive)

    def _navigate_to(self, path):
        if self._current_path:
            self._history.append(self._current_path)

        self._current_path = path
        self._breadcrumb_var.set(f"Location: {path}")
        self._progress.start(10)
        self._status_var.set(f"Scanning {path} ...")
        self._clear_list()
        self._delete_btn.config(state="disabled")

        def on_progress(current):
            short = current[-50:] if len(current) > 50 else current
            self._status_var.set(f"Scanning: {short}")

        def on_complete(results):
            self._results = results
            self._all_results = results[:]
            self.after(0, self._display_results)

        self._scanner.start_scan(
            scan_directory,
            path,
            depth=1,
            include_hidden=True,
            on_complete=on_complete,
            on_progress=on_progress,
        )

    def _go_up(self):
        if self._current_path:
            parent = str(Path(self._current_path).parent)
            if parent != self._current_path:
                self._navigate_to(parent)

    def _go_back(self):
        if self._history:
            prev = self._history.pop()
            self._current_path = ""
            self._navigate_to(prev)
            if self._history:
                self._history.pop()

    def _clear_list(self):
        self._check_vars.clear()
        for w in self._list_frame.winfo_children():
            w.destroy()

    def _display_results(self):
        self._progress.stop()
        self._clear_list()

        results = self._results
        if not results:
            tk.Label(self._list_frame, text="Empty folder.",
                     font=FONT_BODY, bg=BG, fg=TEXT_GRAY, pady=20).pack()
            self._status_var.set("Folder is empty.")
            return

        total_size = sum(r.size for r in results)
        self._status_var.set(
            f"{len(results)} items  |  Total: {format_size(total_size)}"
        )
        self._delete_btn.config(state="normal")

        for result in results:
            self._add_row(result)

    def _add_row(self, result):
        protected, _ = is_protected(result.path)
        risk = result.risk_level
        row_bg = "#FFF8F8" if protected else BG

        row = tk.Frame(self._list_frame, bg=row_bg, bd=0)
        row.pack(fill="x", pady=1)

        # Separator
        tk.Frame(self._list_frame, bg=BORDER, height=1).pack(fill="x")

        # Checkbox
        var = tk.BooleanVar(value=False)
        self._check_vars[result.path] = (var, result)

        cb = tk.Checkbutton(row, variable=var, bg=row_bg,
                             command=self._update_total,
                             state="disabled" if protected else "normal")
        cb.pack(side="left", padx=4)

        # Type icon (folder or file)
        icon = "[DIR]" if not result.is_file else "[FILE]"
        tk.Label(row, text=icon, font=("Arial", 8), bg=row_bg, fg=TEXT_GRAY, width=6).pack(side="left")

        # Name (clickable for dirs)
        name_label = tk.Label(
            row, text=result.name, font=FONT_MONO,
            bg=row_bg, fg=ACCENT if not result.is_file else TEXT,
            cursor="hand2" if not result.is_file else "arrow",
            anchor="w", width=36,
        )
        name_label.pack(side="left")
        if not result.is_file:
            name_label.bind("<Button-1>", lambda e, p=result.path: self._navigate_to(p))

        # Size
        tk.Label(row, text=result.size_str(), font=FONT_MONO,
                 bg=row_bg, fg=TEXT, width=12, anchor="e").pack(side="left")

        # Item count
        count_text = str(result.item_count) if not result.is_file else "-"
        tk.Label(row, text=count_text, font=FONT_MONO,
                 bg=row_bg, fg=TEXT_GRAY, width=8, anchor="e").pack(side="left")

        # Modified
        tk.Label(row, text=result.modified_str(), font=("Arial", 9),
                 bg=row_bg, fg=TEXT_GRAY, width=14).pack(side="left")

        # Risk badge
        risk_color = RISK_COLORS.get(risk, TEXT)
        tk.Label(row, text=risk, font=("Arial", 8, "bold"),
                 bg=row_bg, fg=risk_color, width=8).pack(side="left")

        # Open in explorer button
        tk.Button(
            row, text="Open", font=("Arial", 8),
            bg=BG, fg=ACCENT, relief="flat", bd=0,
            cursor="hand2",
            command=lambda p=result.path: self._open_path(p),
        ).pack(side="right", padx=4)

    def _apply_filter(self):
        query = self._search_var.get().lower().strip()
        if not hasattr(self, "_all_results"):
            return
        if query:
            self._results = [r for r in self._all_results if query in r.name.lower()]
        else:
            self._results = self._all_results[:]
        self._display_results()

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
        elif col == "item_count":
            self._results.sort(key=lambda r: r.item_count, reverse=not self._sort_asc)
        elif col == "modified":
            self._results.sort(key=lambda r: r.last_modified, reverse=not self._sort_asc)
        elif col == "risk":
            order = {"DANGER": 0, "CAUTION": 1, "SAFE": 2}
            self._results.sort(key=lambda r: order.get(r.risk_level, 3),
                               reverse=self._sort_asc)

        self._display_results()

    def _select_all(self):
        for var, result in self._check_vars.values():
            protected, _ = is_protected(result.path)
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
            messagebox.showinfo("Nothing Selected", "Select at least one item to delete.")
            return

        confirm_data = prepare_delete_confirmation(paths)
        permanent = self._permanent_delete.get()

        msg = (
            f"Delete {confirm_data['safe_count']} items?\n"
            f"Total size: {confirm_data['total_size_str']}\n"
            f"Method: {'PERMANENT' if permanent else 'Recycle Bin'}"
        )
        if not messagebox.askyesno("Confirm Delete", msg):
            return

        self._delete_btn.config(state="disabled")
        self._progress.start(10)

        def run():
            summary = execute_delete(paths, permanent=permanent)
            log_delete_summary(summary)
            self.after(0, lambda: self._on_delete_done(summary))

        threading.Thread(target=run, daemon=True).start()

    def _on_delete_done(self, summary):
        self._progress.stop()
        messagebox.showinfo(
            "Delete Complete",
            f"Deleted: {summary.success_count} items\n"
            f"Failed:  {summary.fail_count} items\n"
            f"Freed:   {summary.total_freed_str}"
        )
        self._navigate_to(self._current_path)

    def _open_in_explorer(self):
        if self._current_path:
            self._open_path(self._current_path)

    def _open_path(self, path):
        try:
            import subprocess
            if os.path.isfile(path):
                subprocess.Popen(f'explorer /select,"{path}"')
            else:
                subprocess.Popen(f'explorer "{path}"')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open: {e}")
