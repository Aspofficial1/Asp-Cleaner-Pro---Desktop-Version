"""
deep_scan.py
------------
Page 7 - Deep Scan Report
Full analysis of the drive. Shows top folders, top files, file type breakdown,
total junk summary, and space recoverable. Export to TXT or CSV.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
from pathlib import Path
from collections import defaultdict

from core.scanner import get_drive_list, get_drive_info, scan_directory, find_large_files, format_size, BackgroundScanner
from core.detector import detect_junk, get_total_reclaimable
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


class DeepScanPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._scanner = BackgroundScanner()
        self._selected_drive = tk.StringVar(value="C:\\")
        self._report_data = {}
        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="DEEP SCAN REPORT", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Controls
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")
        self._drive_menu = ttk.Combobox(ctrl, textvariable=self._selected_drive,
                                         state="readonly", font=FONT_BODY, width=8)
        self._drive_menu.pack(side="left", padx=6)

        self._scan_btn = tk.Button(
            ctrl, text="RUN DEEP SCAN", font=("Arial", 11, "bold"),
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

        tk.Button(
            ctrl, text="EXPORT TXT", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=7,
            cursor="hand2", command=lambda: self._export("txt"),
        ).pack(side="right", padx=4)

        tk.Button(
            ctrl, text="EXPORT CSV", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=7,
            cursor="hand2", command=lambda: self._export("csv"),
        ).pack(side="right", padx=4)

        # Progress
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)
        self._status_var = tk.StringVar(value="Select a drive and click Run Deep Scan.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Scrollable report area
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=4)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._report_frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=self._report_frame, anchor="nw")
        self._report_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

        # Placeholder
        self._placeholder = tk.Label(
            self._report_frame,
            text="No report generated yet. Run a deep scan to see full analysis.",
            font=FONT_BODY, bg=BG, fg=TEXT_GRAY, pady=30,
        )
        self._placeholder.pack()

    def _refresh_drives(self):
        drives = get_drive_list()
        self._drive_menu["values"] = drives
        if drives:
            self._selected_drive.set(drives[0])

    def _start_scan(self):
        drive = self._selected_drive.get()
        self._scan_btn.config(state="disabled")
        self._stop_btn.config(state="normal")
        self._progress.start(10)
        self._status_var.set("Running deep scan — this may take several minutes...")
        self._clear_report()

        stop_event = threading.Event()
        self._current_stop = stop_event

        def on_progress(msg):
            short = msg[-60:] if len(msg) > 60 else msg
            self._status_var.set(f"Scanning: {short}")

        def run():
            report = {}
            try:
                # Drive info
                report["drive_info"] = get_drive_info(drive)

                # Top folders by size
                self._status_var.set("Scanning top folders...")
                folders = scan_directory(drive, depth=2, include_hidden=True,
                                        progress_callback=on_progress,
                                        stop_event=stop_event)
                report["top_folders"] = [f for f in folders if not f.is_file][:20]
                report["top_files"]   = [f for f in folders if f.is_file][:20]

                # Large files
                self._status_var.set("Finding large files...")
                large = find_large_files(drive, min_size_bytes=50 * 1024 * 1024,
                                         progress_callback=on_progress,
                                         stop_event=stop_event)
                report["large_files"] = large[:20]

                # Junk detection
                self._status_var.set("Detecting dev junk...")
                junk = detect_junk(drive, progress_callback=on_progress,
                                   stop_event=stop_event)
                report["junk_results"]     = junk
                report["total_reclaimable"] = get_total_reclaimable(junk)

            except Exception as e:
                report["error"] = str(e)

            self._report_data = report
            self.after(0, self._display_report)

        threading.Thread(target=run, daemon=True).start()

    def _stop_scan(self):
        if hasattr(self, "_current_stop"):
            self._current_stop.set()
        self._progress.stop()
        self._scan_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._status_var.set("Scan stopped.")

    def _clear_report(self):
        for w in self._report_frame.winfo_children():
            w.destroy()

    def _display_report(self):
        self._progress.stop()
        self._scan_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._clear_report()

        d = self._report_data
        if "error" in d:
            tk.Label(self._report_frame, text=f"Error: {d['error']}",
                     font=FONT_BODY, bg=BG, fg=DANGER_COL, pady=20).pack()
            return

        drive = self._selected_drive.get()
        self._status_var.set("Deep scan complete.")

        # Drive summary card
        self._section_header("DRIVE SUMMARY")
        info = d.get("drive_info", {})
        summary_card = tk.Frame(self._report_frame, bg=CARD_BG, bd=1, relief="solid", padx=12, pady=8)
        summary_card.pack(fill="x", pady=4)
        stats = [
            ("Drive",             drive),
            ("Total Space",       info.get("total_str", "--")),
            ("Used Space",        info.get("used_str",  "--")),
            ("Free Space",        info.get("free_str",  "--")),
            ("Used %",            f"{info.get('percent', 0):.1f}%"),
            ("Total Reclaimable", d.get("total_reclaimable", "--")),
            ("Large Files Found", str(len(d.get("large_files", [])))),
            ("Junk Categories",   str(len(d.get("junk_results", [])))),
        ]
        for label, value in stats:
            row = tk.Frame(summary_card, bg=CARD_BG)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=f"{label}:", font=("Arial", 10, "bold"),
                     bg=CARD_BG, fg=TEXT, width=22, anchor="w").pack(side="left")
            tk.Label(row, text=value, font=FONT_MONO,
                     bg=CARD_BG, fg=ACCENT).pack(side="left")

        # Top 20 folders
        self._section_header("TOP 20 LARGEST FOLDERS")
        for i, r in enumerate(d.get("top_folders", []), 1):
            self._result_row(f"{i:>2}. {r.size_str():<12}  {r.path}")

        # Top 20 files
        self._section_header("TOP 20 LARGEST FILES")
        for i, r in enumerate(d.get("top_files", []), 1):
            self._result_row(f"{i:>2}. {r.size_str():<12}  {r.path}")

        # Large files (50MB+)
        self._section_header("LARGE FILES (50 MB+)")
        for i, r in enumerate(d.get("large_files", []), 1):
            self._result_row(f"{i:>2}. {r.size_str():<12}  {r.path}")

        # Junk summary
        self._section_header("JUNK CATEGORY SUMMARY")
        for cat in d.get("junk_results", []):
            self._result_row(
                f"  [{cat.risk:<8}]  {cat.total_size_str:<12}  {cat.item_count} items  —  {cat.name}"
            )

        # Clean all button
        clean_frame = tk.Frame(self._report_frame, bg=BG, pady=12)
        clean_frame.pack(fill="x")
        tk.Button(
            clean_frame,
            text="CLEAN ALL FOUND JUNK",
            font=("Arial", 12, "bold"),
            bg=DANGER_COL, fg="#FFFFFF",
            relief="flat", padx=24, pady=10,
            cursor="hand2",
            command=self._clean_all_junk,
        ).pack()

    def _section_header(self, title):
        frame = tk.Frame(self._report_frame, bg=BG)
        frame.pack(fill="x", pady=(12, 2))
        tk.Label(frame, text=title, font=FONT_HEAD, bg=BG, fg=TEXT).pack(anchor="w")
        tk.Frame(self._report_frame, bg=BORDER, height=1).pack(fill="x", pady=2)

    def _result_row(self, text):
        tk.Label(
            self._report_frame,
            text=text,
            font=FONT_MONO,
            bg=BG, fg=TEXT,
            anchor="w",
        ).pack(fill="x", padx=8, pady=1)

    def _clean_all_junk(self):
        junk_results = self._report_data.get("junk_results", [])
        if not junk_results:
            messagebox.showinfo("Nothing Found", "No junk was detected in the last scan.")
            return

        paths = []
        for cat in junk_results:
            for item in cat.items:
                paths.append(item.path)

        total = sum(cat.total_size for cat in junk_results)
        if not messagebox.askyesno(
            "Clean All Junk",
            f"Delete {len(paths)} junk items?\n"
            f"Total: {format_size(total)}\n"
            f"Method: Recycle Bin (safe)\n\nProceed?"
        ):
            return

        self._progress.start(10)
        self._status_var.set("Cleaning all junk...")

        def run():
            summary = execute_delete(paths, permanent=False)
            log_delete_summary(summary)
            self.after(0, lambda: (
                self._progress.stop(),
                messagebox.showinfo(
                    "Clean Complete",
                    f"Deleted: {summary.success_count} items\n"
                    f"Freed:   {summary.total_freed_str}"
                ),
                self._status_var.set(f"Done. {summary.total_freed_str} freed.")
            ))

        threading.Thread(target=run, daemon=True).start()

    def _export(self, fmt):
        if not self._report_data:
            messagebox.showinfo("No Data", "Run a deep scan first.")
            return

        ext = ".txt" if fmt == "txt" else ".csv"
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(f"{fmt.upper()} files", f"*{ext}"), ("All files", "*.*")],
            title="Save Report",
        )
        if not path:
            return

        try:
            from datetime import datetime
            drive_info = self._report_data.get("drive_info", {})

            if fmt == "txt":
                with open(path, "w", encoding="utf-8") as f:
                    f.write("ASP PRO CLEANR — DEEP SCAN REPORT\n")
                    f.write("=" * 60 + "\n")
                    f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Drive: {self._selected_drive.get()}\n")
                    f.write(f"Total: {drive_info.get('total_str')}  "
                            f"Used: {drive_info.get('used_str')}  "
                            f"Free: {drive_info.get('free_str')}\n")
                    f.write(f"Total Reclaimable: {self._report_data.get('total_reclaimable')}\n\n")

                    f.write("TOP FOLDERS\n" + "-" * 40 + "\n")
                    for r in self._report_data.get("top_folders", []):
                        f.write(f"  {r.size_str():<12}  {r.path}\n")

                    f.write("\nTOP LARGE FILES\n" + "-" * 40 + "\n")
                    for r in self._report_data.get("large_files", []):
                        f.write(f"  {r.size_str():<12}  {r.path}\n")

                    f.write("\nJUNK CATEGORIES\n" + "-" * 40 + "\n")
                    for cat in self._report_data.get("junk_results", []):
                        f.write(f"  [{cat.risk}]  {cat.total_size_str:<12}  {cat.name}\n")

            elif fmt == "csv":
                import csv
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Type", "Path/Name", "Size", "Risk", "Items"])
                    for r in self._report_data.get("top_folders", []):
                        w.writerow(["Folder", r.path, r.size_str(), r.risk_level, r.item_count])
                    for r in self._report_data.get("large_files", []):
                        w.writerow(["Large File", r.path, r.size_str(), r.risk_level, 1])
                    for cat in self._report_data.get("junk_results", []):
                        w.writerow(["Junk Category", cat.name, cat.total_size_str, cat.risk, cat.item_count])

            messagebox.showinfo("Export Complete", f"Report saved to:\n{path}")

        except Exception as e:
            messagebox.showerror("Export Failed", str(e))
