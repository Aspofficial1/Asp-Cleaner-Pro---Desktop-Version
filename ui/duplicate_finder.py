"""
duplicate_finder.py
-------------------
Page 5 - Duplicate Finder
Finds identical files by content hash. Groups duplicates, lets user pick what to delete.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

from core.hasher import find_duplicates, get_total_wasted_space
from core.scanner import get_drive_list, format_size
from core.cleaner import execute_delete
from core.logger import log_delete_summary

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


class DuplicateFinderPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._groups = []
        self._check_vars = {}
        self._selected_drive = tk.StringVar(value="C:\\")
        self._permanent_delete = tk.BooleanVar(value=False)
        self._scanning = False
        self._stop_event = threading.Event()
        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="DUPLICATE FINDER", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Warning notice
        notice = tk.Frame(self, bg="#FFFBE6", bd=1, relief="solid")
        notice.pack(fill="x", padx=24, pady=4)
        tk.Label(
            notice,
            text="NOTE: Duplicate scan uses file hashing and may take several minutes on large drives. "
                 "Run this scan separately — it does not run with the main scan.",
            font=FONT_SMALL, bg="#FFFBE6", fg="#886600", padx=12, pady=6, wraplength=900, justify="left",
        ).pack(anchor="w")

        # Controls
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")
        self._drive_menu = ttk.Combobox(ctrl, textvariable=self._selected_drive,
                                         state="readonly", font=FONT_BODY, width=8)
        self._drive_menu.pack(side="left", padx=6)

        self._scan_btn = tk.Button(
            ctrl, text="FIND DUPLICATES", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=16, pady=7,
            cursor="hand2", command=self._start_scan,
        )
        self._scan_btn.pack(side="left", padx=8)

        self._stop_btn = tk.Button(
            ctrl, text="STOP", font=FONT_BODY,
            bg=BG, fg=DANGER_COL, relief="solid", bd=1, padx=12, pady=7,
            cursor="hand2", command=self._stop_scan, state="disabled",
        )
        self._stop_btn.pack(side="left", padx=4)

        tk.Checkbutton(
            ctrl, text="Permanent Delete",
            variable=self._permanent_delete,
            font=FONT_SMALL, bg=BG, fg=DANGER_COL,
        ).pack(side="left", padx=12)

        # Progress
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)
        self._status_var = tk.StringVar(value="Select a drive and click Find Duplicates.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Action row
        btn_row = tk.Frame(self, bg=BG, padx=24, pady=4)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="AUTO SELECT DUPLICATES", font=FONT_SMALL,
                  bg=SAFE_COL, fg="#FFFFFF", relief="flat", padx=12, pady=5,
                  cursor="hand2", command=self._auto_select).pack(side="left", padx=4)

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

        # Scrollable results
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=4)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._results_frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=self._results_frame, anchor="nw")
        self._results_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        self._canvas = canvas

    def _refresh_drives(self):
        drives = get_drive_list()
        self._drive_menu["values"] = drives
        if drives:
            self._selected_drive.set(drives[0])

    def _start_scan(self):
        drive = self._selected_drive.get()
        self._stop_event.clear()
        self._scan_btn.config(state="disabled")
        self._stop_btn.config(state="normal")
        self._delete_btn.config(state="disabled")
        self._progress.start(10)
        self._status_var.set(f"Phase 1/3: Indexing files on {drive} ...")
        self._clear_results()
        self._scanning = True

        def on_progress(msg):
            short = msg[-60:] if len(msg) > 60 else msg
            self._status_var.set(short)

        def run():
            groups = find_duplicates(
                drive,
                min_size_bytes=1024,
                progress_callback=on_progress,
                stop_event=self._stop_event,
            )
            self._groups = groups
            self.after(0, self._display_results)

        threading.Thread(target=run, daemon=True).start()

    def _stop_scan(self):
        self._stop_event.set()
        self._progress.stop()
        self._scan_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._status_var.set("Scan stopped by user.")
        self._scanning = False

    def _clear_results(self):
        self._check_vars.clear()
        for w in self._results_frame.winfo_children():
            w.destroy()

    def _display_results(self):
        self._progress.stop()
        self._scan_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._scanning = False
        self._clear_results()

        if not self._groups:
            tk.Label(self._results_frame,
                     text="No duplicate files found.",
                     font=FONT_BODY, bg=BG, fg=SAFE_COL, pady=20).pack()
            self._status_var.set("Scan complete. No duplicates found.")
            return

        wasted = get_total_wasted_space(self._groups)
        self._status_var.set(
            f"Found {len(self._groups)} duplicate groups  |  Wasted space: {wasted}"
        )
        self._delete_btn.config(state="normal")

        for group in self._groups:
            self._add_group_card(group)

    def _add_group_card(self, group):
        card = tk.Frame(self._results_frame, bg=CARD_BG, bd=1, relief="solid",
                        padx=12, pady=8)
        card.pack(fill="x", pady=3)

        # Header
        top = tk.Frame(card, bg=CARD_BG)
        top.pack(fill="x")

        tk.Label(top, text=f"{group.count} copies  |  {group.file_size_str} each  |  Wasted: {group.wasted_space_str}",
                 font=FONT_HEAD, bg=CARD_BG, fg=CAUTION).pack(side="left")

        tk.Label(top, text=f"Hash: {group.file_hash[:16]}...",
                 font=("Arial", 8), bg=CARD_BG, fg=TEXT_GRAY).pack(side="right")

        # Files in group
        for i, dup_file in enumerate(group.files):
            row = tk.Frame(card, bg=CARD_BG)
            row.pack(fill="x", pady=2, padx=8)

            is_keep = (i == 0)

            if is_keep:
                # Recommended keep — no checkbox
                tk.Label(row, text="[KEEP]", font=("Arial", 8, "bold"),
                         bg=CARD_BG, fg=SAFE_COL, width=8).pack(side="left")
            else:
                var = tk.BooleanVar(value=False)
                key = f"{group.file_hash}_{dup_file.path}"
                self._check_vars[key] = (var, dup_file)
                tk.Checkbutton(row, variable=var, bg=CARD_BG,
                               command=self._update_total).pack(side="left")
                tk.Label(row, text="[DEL?]", font=("Arial", 8),
                         bg=CARD_BG, fg=DANGER_COL, width=6).pack(side="left")

            # Path
            path_text = dup_file.path if len(dup_file.path) < 70 else "..." + dup_file.path[-67:]
            tk.Label(row, text=path_text, font=("Arial", 9), bg=CARD_BG, fg=TEXT,
                     anchor="w").pack(side="left", fill="x", expand=True)

            # Modified
            tk.Label(row, text=dup_file.modified_str, font=("Arial", 8),
                     bg=CARD_BG, fg=TEXT_GRAY).pack(side="right", padx=4)

    def _auto_select(self):
        for var, _ in self._check_vars.values():
            var.set(True)
        self._update_total()

    def _deselect_all(self):
        for var, _ in self._check_vars.values():
            var.set(False)
        self._update_total()

    def _update_total(self):
        total = sum(f.size for var, f in self._check_vars.values() if var.get())
        self._total_label.config(text=f"Selected: {format_size(total)}")

    def _delete_selected(self):
        paths = [f.path for var, f in self._check_vars.values() if var.get()]
        if not paths:
            messagebox.showinfo("Nothing Selected", "Select at least one duplicate to delete.")
            return

        total_size = sum(f.size for var, f in self._check_vars.values() if var.get())
        permanent = self._permanent_delete.get()
        msg = (
            f"Delete {len(paths)} duplicate files?\n"
            f"Total size: {format_size(total_size)}\n"
            f"Method: {'PERMANENT' if permanent else 'Recycle Bin'}\n\n"
            "Original (newest) copies will be kept."
        )
        if not messagebox.askyesno("Confirm Delete Duplicates", msg):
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
            f"Deleted: {summary.success_count} duplicates\n"
            f"Failed:  {summary.fail_count}\n"
            f"Freed:   {summary.total_freed_str}"
        )
        self._status_var.set(f"Done. {summary.total_freed_str} freed.")
        self._delete_btn.config(state="normal")
        self._start_scan()
