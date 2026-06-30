"""
dev_junk.py
-----------
Page 2 - Dev Junk Cleaner
Auto-detects all developer cache categories and lists them with risk badges.
User selects categories and hits Clean Selected.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

from core.detector import detect_junk, JUNK_CATEGORIES, get_total_reclaimable
from core.cleaner import prepare_delete_confirmation, execute_delete
from core.logger import log_delete_summary
from core.scanner import get_drive_list, format_size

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

BADGE_COLORS = {
    "SAFE":    ("#008000", "#E8F5E8"),
    "CAUTION": ("#CC8800", "#FFF8E0"),
    "DANGER":  ("#CC0000", "#FFE8E8"),
}


class DevJunkPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._results = []
        self._check_vars = {}
        self._selected_drive = tk.StringVar(value="C:\\")
        self._permanent_delete = tk.BooleanVar(value=False)
        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="DEV JUNK CLEANER", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Controls row
        ctrl = tk.Frame(self, bg=BG, padx=24, pady=6)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")
        self._drive_menu = ttk.Combobox(ctrl, textvariable=self._selected_drive,
                                         state="readonly", font=FONT_BODY, width=8)
        self._drive_menu.pack(side="left", padx=6)

        self._scan_btn = tk.Button(
            ctrl, text="SCAN FOR JUNK", font=("Arial", 11, "bold"),
            bg="#000000", fg="#FFFFFF", relief="flat", padx=20, pady=8,
            cursor="hand2", command=self._start_scan,
        )
        self._scan_btn.pack(side="left", padx=8)

        tk.Checkbutton(
            ctrl, text="Permanent Delete (no Recycle Bin)",
            variable=self._permanent_delete,
            font=FONT_SMALL, bg=BG, fg=DANGER_COL,
        ).pack(side="left", padx=12)

        self._total_label = tk.Label(ctrl, text="Total selected: 0 B",
                                      font=FONT_BODY, bg=BG, fg=ACCENT)
        self._total_label.pack(side="right")

        # Progress bar
        self._progress = ttk.Progressbar(self, mode="indeterminate")
        self._progress.pack(fill="x", padx=24, pady=2)

        self._status_var = tk.StringVar(value="Select a drive and click Scan.")
        tk.Label(self, textvariable=self._status_var, font=FONT_SMALL,
                 bg=BG, fg=TEXT_GRAY).pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Action buttons
        btn_row = tk.Frame(self, bg=BG, padx=24, pady=4)
        btn_row.pack(fill="x")

        tk.Button(
            btn_row, text="SELECT ALL SAFE", font=FONT_SMALL,
            bg=SAFE_COL, fg="#FFFFFF", relief="flat", padx=12, pady=6,
            cursor="hand2", command=self._select_all_safe,
        ).pack(side="left", padx=4)

        tk.Button(
            btn_row, text="DESELECT ALL", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=12, pady=6,
            cursor="hand2", command=self._deselect_all,
        ).pack(side="left", padx=4)

        self._clean_btn = tk.Button(
            btn_row, text="CLEAN SELECTED", font=("Arial", 11, "bold"),
            bg=DANGER_COL, fg="#FFFFFF", relief="flat", padx=20, pady=6,
            cursor="hand2", command=self._clean_selected, state="disabled",
        )
        self._clean_btn.pack(side="right", padx=4)

        # Scrollable results area
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True, padx=24, pady=4)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._results_frame = tk.Frame(canvas, bg=BG)
        self._canvas_window = canvas.create_window((0, 0), window=self._results_frame, anchor="nw")

        self._results_frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")
        ))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(
            self._canvas_window, width=e.width
        ))

        self._canvas = canvas

        # Placeholder
        self._placeholder = tk.Label(
            self._results_frame,
            text="No scan run yet. Select a drive and click Scan For Junk.",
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
        self._clean_btn.config(state="disabled")
        self._progress.start(10)
        self._status_var.set(f"Scanning {drive} for developer junk...")
        self._clear_results()

        def on_progress(current):
            short = current[-50:] if len(current) > 50 else current
            self._status_var.set(f"Scanning: ...{short}")

        def run():
            results = detect_junk(drive, progress_callback=on_progress)
            self._results = results
            self.after(0, lambda: self._display_results(results))

        threading.Thread(target=run, daemon=True).start()

    def _clear_results(self):
        self._check_vars.clear()
        for w in self._results_frame.winfo_children():
            w.destroy()

    def _display_results(self, results):
        self._progress.stop()
        self._scan_btn.config(state="normal")
        self._clear_results()

        if not results:
            tk.Label(
                self._results_frame,
                text="No junk found on this drive.",
                font=FONT_BODY, bg=BG, fg=SAFE_COL, pady=20,
            ).pack()
            self._status_var.set("Scan complete. Drive looks clean.")
            return

        total = get_total_reclaimable(results)
        self._status_var.set(
            f"Scan complete. {len(results)} junk categories found.  Total reclaimable: {total}"
        )
        self._clean_btn.config(state="normal")

        for cat_result in results:
            self._add_category_card(cat_result)

        self._update_total_label()

    def _add_category_card(self, cat_result):
        risk = cat_result.risk
        fg_col, bg_col = BADGE_COLORS.get(risk, ("#000000", "#F8F8F8"))

        card = tk.Frame(self._results_frame, bg=bg_col, bd=1, relief="solid",
                        padx=12, pady=8)
        card.pack(fill="x", pady=3)

        # Header row
        top = tk.Frame(card, bg=bg_col)
        top.pack(fill="x")

        # Category checkbox
        var = tk.BooleanVar(value=False)
        self._check_vars[cat_result.id] = (var, cat_result)

        tk.Checkbutton(
            top, variable=var, bg=bg_col,
            command=self._update_total_label,
        ).pack(side="left")

        tk.Label(top, text=cat_result.name, font=FONT_HEAD,
                 bg=bg_col, fg=TEXT).pack(side="left")

        badge = tk.Label(top, text=f" {risk} ", font=FONT_SMALL,
                          bg=fg_col, fg="#FFFFFF", padx=6, pady=2)
        badge.pack(side="left", padx=8)

        tk.Label(top, text=cat_result.total_size_str,
                 font=("Arial", 12, "bold"), bg=bg_col, fg=fg_col).pack(side="right")

        tk.Label(top, text=f"{cat_result.item_count} items",
                 font=FONT_SMALL, bg=bg_col, fg=TEXT_GRAY).pack(side="right", padx=8)

        # Description
        tk.Label(card, text=cat_result.description, font=FONT_SMALL,
                 bg=bg_col, fg=TEXT_GRAY).pack(anchor="w", padx=20)

        # Show first 5 paths
        if cat_result.items:
            for item in cat_result.items[:5]:
                path_text = item.path if len(item.path) < 80 else "..." + item.path[-77:]
                tk.Label(
                    card,
                    text=f"  {item.size_str:<12}  {path_text}",
                    font=("Arial", 9),
                    bg=bg_col, fg=TEXT_GRAY,
                    anchor="w",
                ).pack(anchor="w", padx=20)
            if len(cat_result.items) > 5:
                tk.Label(
                    card,
                    text=f"  ... and {len(cat_result.items) - 5} more items",
                    font=FONT_SMALL, bg=bg_col, fg=TEXT_GRAY,
                ).pack(anchor="w", padx=20)

    def _select_all_safe(self):
        for cat_id, (var, cat_result) in self._check_vars.items():
            if cat_result.risk == "SAFE":
                var.set(True)
        self._update_total_label()

    def _deselect_all(self):
        for var, _ in self._check_vars.values():
            var.set(False)
        self._update_total_label()

    def _update_total_label(self):
        total = 0
        for var, cat_result in self._check_vars.values():
            if var.get():
                total += cat_result.total_size
        self._total_label.config(text=f"Total selected: {format_size(total)}")

    def _clean_selected(self):
        paths = []
        for var, cat_result in self._check_vars.values():
            if var.get():
                for item in cat_result.items:
                    paths.append(item.path)

        if not paths:
            messagebox.showinfo("Nothing Selected", "Please select at least one category to clean.")
            return

        confirm_data = prepare_delete_confirmation(paths)
        permanent = self._permanent_delete.get()

        msg = (
            f"You are about to delete {confirm_data['safe_count']} items.\n"
            f"Total size: {confirm_data['total_size_str']}\n\n"
            f"Method: {'PERMANENT DELETE' if permanent else 'Send to Recycle Bin'}\n\n"
        )
        if confirm_data["blocked_count"] > 0:
            msg += f"WARNING: {confirm_data['blocked_count']} protected items will be SKIPPED.\n\n"

        if permanent:
            msg += "WARNING: Permanent delete CANNOT be undone!\n"
            confirm_text = "TYPE 'DELETE' TO CONFIRM PERMANENT DELETE"
            answer = tk.simpledialog.askstring("Confirm Permanent Delete", confirm_text)
            if answer != "DELETE":
                messagebox.showinfo("Cancelled", "Permanent delete cancelled.")
                return
        else:
            if not messagebox.askyesno("Confirm Clean", msg):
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
            self.after(0, lambda: self._on_clean_done(summary))

        threading.Thread(target=run, daemon=True).start()

    def _on_clean_done(self, summary):
        self._progress.stop()
        self._clean_btn.config(state="normal")
        msg = (
            f"Clean complete.\n\n"
            f"Deleted:  {summary.success_count} items\n"
            f"Failed:   {summary.fail_count} items\n"
            f"Freed:    {summary.total_freed_str}"
        )
        messagebox.showinfo("Clean Complete", msg)
        self._status_var.set(
            f"Done. {summary.success_count} items deleted. {summary.total_freed_str} freed."
        )
        # Re-scan to refresh view
        self._start_scan()
