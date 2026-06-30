"""
temp_cleaner.py
---------------
Page 6 - Temp & System Junk
Windows-level temp files, recycle bin, update cache, browser caches, and more.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
import subprocess
from pathlib import Path

from core.scanner import format_size, get_folder_size
from core.cleaner import execute_delete, empty_recycle_bin, get_recycle_bin_size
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


def _get_temp_categories():
    user = os.environ.get("USERPROFILE", "C:\\Users\\User")
    appdata_local = os.path.join(user, "AppData", "Local")
    categories = [
        {
            "id": "win_temp",
            "name": "Windows Temp Folder (%TEMP%)",
            "description": "Temporary files created by Windows and applications.",
            "path": os.environ.get("TEMP", os.path.join(appdata_local, "Temp")),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "sys_temp",
            "name": "System Temp (C:\\Windows\\Temp)",
            "description": "System-level temporary files.",
            "path": "C:\\Windows\\Temp",
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "prefetch",
            "name": "Prefetch Files",
            "description": "Windows prefetch files used to speed up app launches. Safe to delete.",
            "path": "C:\\Windows\\Prefetch",
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "thumbnail",
            "name": "Thumbnail Cache",
            "description": "Windows thumbnail cache for file explorer previews.",
            "path": os.path.join(appdata_local, "Microsoft", "Windows", "Explorer"),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
            "filter_ext": [".db"],
        },
        {
            "id": "win_update",
            "name": "Windows Update Cache",
            "description": "Downloaded Windows Update files. Safe to delete after updates complete.",
            "path": "C:\\Windows\\SoftwareDistribution\\Download",
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "delivery_opt",
            "name": "Delivery Optimization Cache",
            "description": "Cached files from Windows Update delivery optimization.",
            "path": "C:\\Windows\\ServiceProfiles\\NetworkService\\AppData\\Local\\Microsoft\\Windows\\DeliveryOptimization\\Cache",
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "chrome_cache",
            "name": "Chrome Browser Cache",
            "description": "Google Chrome cached web data.",
            "path": os.path.join(appdata_local, "Google", "Chrome", "User Data", "Default", "Cache"),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "edge_cache",
            "name": "Edge Browser Cache",
            "description": "Microsoft Edge cached web data.",
            "path": os.path.join(appdata_local, "Microsoft", "Edge", "User Data", "Default", "Cache"),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "firefox_cache",
            "name": "Firefox Browser Cache",
            "description": "Mozilla Firefox cached web data.",
            "path": os.path.join(appdata_local, "Mozilla", "Firefox", "Profiles"),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "error_reports",
            "name": "Windows Error Reports",
            "description": "Windows crash and error reporting files.",
            "path": os.path.join(user, "AppData", "Local", "Microsoft", "Windows", "WER"),
            "risk": "SAFE",
            "is_dir": True,
            "clean_contents_only": True,
        },
        {
            "id": "recent_files",
            "name": "Recent Files History",
            "description": "Windows recent files list. Clears your file open history.",
            "path": os.path.join(user, "AppData", "Roaming", "Microsoft", "Windows", "Recent"),
            "risk": "CAUTION",
            "is_dir": True,
            "clean_contents_only": True,
        },
    ]
    return categories


class TempCleanerPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._categories = []
        self._check_vars = {}
        self._size_labels = {}
        self._permanent_delete = tk.BooleanVar(value=False)
        self._build_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="TEMP & SYSTEM JUNK", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Controls
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Button(
            ctrl, text="SCAN ALL CATEGORIES", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=16, pady=7,
            cursor="hand2", command=self._scan_all,
        ).pack(side="left", padx=4)

        tk.Checkbutton(
            ctrl, text="Permanent Delete",
            variable=self._permanent_delete,
            font=FONT_SMALL, bg=BG, fg=DANGER_COL,
        ).pack(side="left", padx=12)

        self._total_label = tk.Label(ctrl, text="Total selected: 0 B",
                                      font=FONT_BODY, bg=BG, fg=ACCENT)
        self._total_label.pack(side="right")

        # Progress
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)
        self._status_var = tk.StringVar(value="Click Scan All Categories to check sizes.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Recycle Bin card
        rb_card = tk.Frame(self, bg="#E8F5E8", bd=1, relief="solid", padx=16, pady=10)
        rb_card.pack(fill="x", padx=24, pady=4)

        rb_top = tk.Frame(rb_card, bg="#E8F5E8")
        rb_top.pack(fill="x")

        tk.Label(rb_top, text="Recycle Bin", font=FONT_HEAD, bg="#E8F5E8", fg=TEXT).pack(side="left")
        self._rb_size_label = tk.Label(rb_top, text="Size: checking...",
                                        font=FONT_BODY, bg="#E8F5E8", fg=SAFE_COL)
        self._rb_size_label.pack(side="left", padx=12)

        tk.Button(
            rb_top, text="EMPTY RECYCLE BIN", font=("Arial", 10, "bold"),
            bg=SAFE_COL, fg="#FFFFFF", relief="flat", padx=12, pady=4,
            cursor="hand2", command=self._empty_recycle_bin,
        ).pack(side="right")

        tk.Label(rb_card, text="Permanently deletes all items currently in the Recycle Bin.",
                 font=FONT_SMALL, bg="#E8F5E8", fg=TEXT_GRAY).pack(anchor="w")

        # Action buttons
        btn_row = tk.Frame(self, bg=BG, padx=24, pady=4)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="SELECT ALL SAFE", font=FONT_SMALL,
                  bg=SAFE_COL, fg="#FFFFFF", relief="flat", padx=12, pady=5,
                  cursor="hand2", command=self._select_all_safe).pack(side="left", padx=4)

        tk.Button(btn_row, text="DESELECT ALL", font=FONT_SMALL,
                  bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=5,
                  cursor="hand2", command=self._deselect_all).pack(side="left", padx=4)

        self._clean_btn = tk.Button(
            btn_row, text="CLEAN SELECTED", font=("Arial", 11, "bold"),
            bg=DANGER_COL, fg="#FFFFFF", relief="flat", padx=16, pady=5,
            cursor="hand2", command=self._clean_selected, state="disabled",
        )
        self._clean_btn.pack(side="right", padx=4)

        tk.Button(
            btn_row, text="CLEAN ALL SAFE (ONE CLICK)", font=("Arial", 10, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=12, pady=5,
            cursor="hand2", command=self._clean_all_safe,
        ).pack(side="right", padx=4)

        # Category list
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=4)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._cat_frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=self._cat_frame, anchor="nw")
        self._cat_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

        # Build category rows immediately (sizes shown as "?" until scan)
        self._categories = _get_temp_categories()
        for cat in self._categories:
            self._add_category_row(cat)

        # Load recycle bin size
        threading.Thread(target=self._load_rb_size, daemon=True).start()

    def _load_rb_size(self):
        size_str = get_recycle_bin_size()
        self.after(0, lambda: self._rb_size_label.config(text=f"Size: {size_str}"))

    def _add_category_row(self, cat):
        path = cat.get("path", "")
        risk = cat.get("risk", "SAFE")
        exists = os.path.exists(path)

        if risk == "SAFE":
            bg_col, badge_col = "#E8F5E8", SAFE_COL
        else:
            bg_col, badge_col = "#FFF8E0", CAUTION

        row = tk.Frame(self._cat_frame, bg=bg_col, bd=1, relief="solid", padx=10, pady=6)
        row.pack(fill="x", pady=2)

        top = tk.Frame(row, bg=bg_col)
        top.pack(fill="x")

        var = tk.BooleanVar(value=False)
        self._check_vars[cat["id"]] = (var, cat)

        tk.Checkbutton(
            top, variable=var, bg=bg_col,
            command=self._update_total,
            state="normal" if exists else "disabled",
        ).pack(side="left")

        tk.Label(top, text=cat["name"], font=FONT_HEAD, bg=bg_col, fg=TEXT).pack(side="left")

        tk.Label(top, text=f" {risk} ", font=FONT_SMALL,
                 bg=badge_col, fg="#FFFFFF", padx=6, pady=1).pack(side="left", padx=8)

        size_lbl = tk.Label(top, text="--", font=("Arial", 12, "bold"),
                             bg=bg_col, fg=badge_col)
        size_lbl.pack(side="right")
        self._size_labels[cat["id"]] = size_lbl

        if not exists:
            tk.Label(top, text="[Not found on this system]",
                     font=FONT_SMALL, bg=bg_col, fg=TEXT_GRAY).pack(side="right", padx=8)

        tk.Label(row, text=cat["description"], font=FONT_SMALL, bg=bg_col, fg=TEXT_GRAY).pack(anchor="w", padx=20)

        # Path label
        short_path = path[-70:] if len(path) > 70 else path
        tk.Label(row, text=short_path, font=("Arial", 8), bg=bg_col, fg=TEXT_GRAY).pack(anchor="w", padx=20)

    def _scan_all(self):
        self._progress.start(10)
        self._status_var.set("Scanning category sizes...")

        def run():
            for cat in self._categories:
                path = cat.get("path", "")
                if not os.path.exists(path):
                    continue
                size, _ = get_folder_size(path)
                cat["_size"] = size
                lbl = self._size_labels.get(cat["id"])
                if lbl:
                    self.after(0, lambda l=lbl, s=format_size(size): l.config(text=s))

            self.after(0, self._on_scan_done)

        threading.Thread(target=run, daemon=True).start()

    def _on_scan_done(self):
        self._progress.stop()
        self._clean_btn.config(state="normal")
        total = sum(cat.get("_size", 0) for cat in self._categories)
        self._status_var.set(f"Scan complete. Total temp junk found: {format_size(total)}")

    def _select_all_safe(self):
        for cat_id, (var, cat) in self._check_vars.items():
            if cat.get("risk") == "SAFE" and os.path.exists(cat.get("path", "")):
                var.set(True)
        self._update_total()

    def _deselect_all(self):
        for var, _ in self._check_vars.values():
            var.set(False)
        self._update_total()

    def _update_total(self):
        total = 0
        for var, cat in self._check_vars.values():
            if var.get():
                total += cat.get("_size", 0)
        self._total_label.config(text=f"Total selected: {format_size(total)}")

    def _get_paths_to_delete(self, categories):
        paths = []
        for cat in categories:
            path = cat.get("path", "")
            if not os.path.exists(path):
                continue
            if cat.get("clean_contents_only"):
                filter_ext = cat.get("filter_ext")
                try:
                    for entry in os.scandir(path):
                        try:
                            if filter_ext:
                                if Path(entry.name).suffix.lower() in filter_ext:
                                    paths.append(entry.path)
                            else:
                                paths.append(entry.path)
                        except Exception:
                            pass
                except (PermissionError, OSError):
                    pass
            else:
                paths.append(path)
        return paths

    def _clean_selected(self):
        selected_cats = [cat for var, cat in self._check_vars.values() if var.get()]
        if not selected_cats:
            messagebox.showinfo("Nothing Selected", "Select at least one category to clean.")
            return

        total = sum(cat.get("_size", 0) for cat in selected_cats)
        permanent = self._permanent_delete.get()

        if not messagebox.askyesno(
            "Confirm Clean",
            f"Clean {len(selected_cats)} categories?\n"
            f"Estimated size: {format_size(total)}\n"
            f"Method: {'PERMANENT' if permanent else 'Recycle Bin'}"
        ):
            return

        paths = self._get_paths_to_delete(selected_cats)
        self._run_delete(paths, permanent)

    def _clean_all_safe(self):
        safe_cats = [cat for _, cat in self._check_vars.values()
                     if cat.get("risk") == "SAFE" and os.path.exists(cat.get("path", ""))]
        if not safe_cats:
            messagebox.showinfo("Nothing to Clean", "No safe categories found on this system.")
            return

        total = sum(cat.get("_size", 0) for cat in safe_cats)
        if not messagebox.askyesno(
            "Clean All Safe",
            f"This will clean all {len(safe_cats)} SAFE categories.\n"
            f"Estimated size: {format_size(total)}\n"
            f"Method: Recycle Bin (safe)\n\nProceed?"
        ):
            return

        paths = self._get_paths_to_delete(safe_cats)
        self._run_delete(paths, permanent=False)

    def _run_delete(self, paths, permanent):
        if not paths:
            messagebox.showinfo("Nothing to Delete", "No files found to delete.")
            return

        self._clean_btn.config(state="disabled")
        self._progress.start(10)
        self._status_var.set("Cleaning...")

        def run():
            summary = execute_delete(paths, permanent=permanent,
                                     progress_callback=lambda p: self._status_var.set(
                                         f"Deleting: {p[-50:]}"
                                     ))
            log_delete_summary(summary)
            self.after(0, lambda: self._on_done(summary))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, summary):
        self._progress.stop()
        self._clean_btn.config(state="normal")
        messagebox.showinfo(
            "Clean Complete",
            f"Deleted: {summary.success_count} items\n"
            f"Failed:  {summary.fail_count} items\n"
            f"Freed:   {summary.total_freed_str}"
        )
        self._status_var.set(f"Done. {summary.total_freed_str} freed.")
        self._scan_all()

    def _empty_recycle_bin(self):
        if not messagebox.askyesno(
            "Empty Recycle Bin",
            "This will permanently delete everything in the Recycle Bin.\nThis cannot be undone.\n\nProceed?"
        ):
            return

        success, error = empty_recycle_bin()
        if success:
            messagebox.showinfo("Done", "Recycle Bin emptied successfully.")
            self._rb_size_label.config(text="Size: 0 B")
        else:
            messagebox.showerror("Error", f"Failed to empty Recycle Bin:\n{error}")
