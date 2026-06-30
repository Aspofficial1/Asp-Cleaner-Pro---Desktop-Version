"""
history_log.py
--------------
Page 8 - Clean History Log
Shows all past delete operations. Filter by date, type, status. Export to TXT/CSV.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta

from core.logger import (
    get_all_history, get_history_filtered, get_stats,
    clear_history, export_history_txt, export_history_csv,
    get_total_space_freed,
)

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


class HistoryLogPage(tk.Frame):

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._all_entries = []
        self._filtered_entries = []
        self._filter_range = tk.StringVar(value="All Time")
        self._filter_type  = tk.StringVar(value="All")
        self._filter_status = tk.StringVar(value="All")
        self._build_ui()
        self._load_history()

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)
        tk.Label(header, text="CLEAN HISTORY LOG", font=FONT_TITLE, bg=BG, fg=TEXT).pack(side="left")

        # Stats bar
        self._stats_frame = tk.Frame(self, bg=CARD_BG, bd=1, relief="solid", padx=16, pady=8)
        self._stats_frame.pack(fill="x", padx=24, pady=4)
        self._build_stats_bar()

        # Filters
        filter_row = tk.Frame(self, bg=BG, padx=24, pady=6)
        filter_row.pack(fill="x")

        tk.Label(filter_row, text="Date Range:", font=FONT_SMALL, bg=BG, fg=TEXT).pack(side="left")
        ttk.Combobox(
            filter_row, textvariable=self._filter_range,
            values=["All Time", "Today", "Last 7 Days", "Last 30 Days"],
            state="readonly", font=FONT_SMALL, width=14,
        ).pack(side="left", padx=6)

        tk.Label(filter_row, text="Type:", font=FONT_SMALL, bg=BG, fg=TEXT).pack(side="left", padx=(12, 4))
        ttk.Combobox(
            filter_row, textvariable=self._filter_type,
            values=["All", "Recycle Bin", "Permanent"],
            state="readonly", font=FONT_SMALL, width=14,
        ).pack(side="left", padx=4)

        tk.Label(filter_row, text="Status:", font=FONT_SMALL, bg=BG, fg=TEXT).pack(side="left", padx=(12, 4))
        ttk.Combobox(
            filter_row, textvariable=self._filter_status,
            values=["All", "Success", "Failed"],
            state="readonly", font=FONT_SMALL, width=10,
        ).pack(side="left", padx=4)

        tk.Button(
            filter_row, text="APPLY FILTER", font=FONT_SMALL,
            bg="#000000", fg="#FFFFFF", relief="flat", padx=10, pady=4,
            cursor="hand2", command=self._apply_filter,
        ).pack(side="left", padx=8)

        tk.Button(
            filter_row, text="REFRESH", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=4,
            cursor="hand2", command=self._load_history,
        ).pack(side="left", padx=4)

        tk.Button(
            filter_row, text="EXPORT TXT", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=4,
            cursor="hand2", command=lambda: self._export("txt"),
        ).pack(side="right", padx=4)

        tk.Button(
            filter_row, text="EXPORT CSV", font=FONT_SMALL,
            bg=BG, fg=TEXT, relief="solid", bd=1, padx=10, pady=4,
            cursor="hand2", command=lambda: self._export("csv"),
        ).pack(side="right", padx=4)

        tk.Button(
            filter_row, text="CLEAR ALL HISTORY", font=FONT_SMALL,
            bg=DANGER_COL, fg="#FFFFFF", relief="flat", padx=10, pady=4,
            cursor="hand2", command=self._clear_history,
        ).pack(side="right", padx=4)

        # Count label
        self._count_label = tk.Label(self, text="0 entries", font=FONT_SMALL,
                                      bg=BG, fg=TEXT_GRAY, anchor="w")
        self._count_label.pack(anchor="w", padx=24)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # Table header
        col_frame = tk.Frame(self, bg=CARD_BG, bd=1, relief="solid")
        col_frame.pack(fill="x", padx=24, pady=2)

        for label, width in [
            ("TIMESTAMP",  18),
            ("NAME",       28),
            ("SIZE",       10),
            ("TYPE",       12),
            ("STATUS",     16),
            ("PATH",       36),
        ]:
            tk.Label(col_frame, text=label, font=("Arial", 9, "bold"),
                     bg=CARD_BG, fg=TEXT, width=width, anchor="w",
                     padx=4).pack(side="left", pady=4)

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

    def _build_stats_bar(self):
        for w in self._stats_frame.winfo_children():
            w.destroy()

        stats = get_stats()
        items = [
            ("Total Operations", str(stats["total_operations"]), TEXT),
            ("Successful",       str(stats["success_count"]),    SAFE_COL),
            ("Failed",           str(stats["fail_count"]),       DANGER_COL),
            ("Total Freed",      stats["total_freed_str"],       ACCENT),
            ("Recycle Bin",      str(stats["recycle_count"]),    TEXT_GRAY),
            ("Permanent",        str(stats["permanent_count"]),  CAUTION),
        ]
        for label, value, color in items:
            col = tk.Frame(self._stats_frame, bg=CARD_BG)
            col.pack(side="left", padx=16)
            tk.Label(col, text=value, font=("Arial", 14, "bold"),
                     bg=CARD_BG, fg=color).pack()
            tk.Label(col, text=label, font=FONT_SMALL,
                     bg=CARD_BG, fg=TEXT_GRAY).pack()

    def _load_history(self):
        self._all_entries = get_all_history()
        self._filtered_entries = self._all_entries[:]
        self._build_stats_bar()
        self._render_list()

    def _apply_filter(self):
        date_range = self._filter_range.get()
        delete_type = self._filter_type.get()
        status = self._filter_status.get()

        now = datetime.now()
        start_date = None
        if date_range == "Today":
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif date_range == "Last 7 Days":
            start_date = now - timedelta(days=7)
        elif date_range == "Last 30 Days":
            start_date = now - timedelta(days=30)

        success_only = (status == "Success")
        permanent_only = (delete_type == "Permanent")

        entries = get_history_filtered(
            start_date=start_date,
            success_only=success_only if status != "All" else False,
            permanent_only=permanent_only if delete_type != "All" else False,
        )

        # Additional client-side filter for Failed
        if status == "Failed":
            entries = [e for e in entries if not e.get("success", False)]
        if delete_type == "Recycle Bin":
            entries = [e for e in entries if not e.get("permanent", False)]

        self._filtered_entries = entries
        self._render_list()

    def _render_list(self):
        for w in self._list_frame.winfo_children():
            w.destroy()

        entries = self._filtered_entries
        self._count_label.config(text=f"{len(entries)} entries")

        if not entries:
            tk.Label(self._list_frame, text="No history entries found.",
                     font=FONT_BODY, bg=BG, fg=TEXT_GRAY, pady=20).pack()
            return

        for entry in entries:
            self._add_row(entry)

    def _add_row(self, entry):
        success = entry.get("success", False)
        permanent = entry.get("permanent", False)
        row_bg = BG

        row = tk.Frame(self._list_frame, bg=row_bg)
        row.pack(fill="x", pady=1)
        tk.Frame(self._list_frame, bg=BORDER, height=1).pack(fill="x")

        # Timestamp
        ts_raw = entry.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_raw).strftime("%Y-%m-%d %H:%M")
        except Exception:
            ts = ts_raw[:16]

        tk.Label(row, text=ts, font=FONT_MONO, bg=row_bg, fg=TEXT_GRAY,
                 width=18, anchor="w").pack(side="left", padx=4)

        # Name
        name = entry.get("name", "")
        short_name = name[:28] if len(name) <= 28 else name[:25] + "..."
        tk.Label(row, text=short_name, font=FONT_MONO, bg=row_bg, fg=TEXT,
                 width=28, anchor="w").pack(side="left")

        # Size
        tk.Label(row, text=entry.get("size_str", "0 B"), font=FONT_MONO,
                 bg=row_bg, fg=TEXT, width=10, anchor="e").pack(side="left")

        # Delete type
        type_text = "Permanent" if permanent else "Recycle Bin"
        type_color = CAUTION if permanent else SAFE_COL
        tk.Label(row, text=type_text, font=FONT_SMALL,
                 bg=row_bg, fg=type_color, width=12).pack(side="left")

        # Status
        status_text = entry.get("status", "Unknown")
        short_status = status_text[:16] if len(status_text) <= 16 else status_text[:13] + "..."
        status_color = SAFE_COL if success else DANGER_COL
        tk.Label(row, text=short_status, font=FONT_SMALL,
                 bg=row_bg, fg=status_color, width=16).pack(side="left")

        # Path
        path = entry.get("path", "")
        short_path = path[-36:] if len(path) > 36 else path
        tk.Label(row, text=short_path, font=("Arial", 8), bg=row_bg, fg=TEXT_GRAY,
                 anchor="w").pack(side="left", fill="x", expand=True)

    def _export(self, fmt):
        if not self._all_entries:
            messagebox.showinfo("No Data", "No history to export.")
            return

        ext = ".txt" if fmt == "txt" else ".csv"
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(f"{fmt.upper()} files", f"*{ext}"), ("All files", "*.*")],
            title="Export History",
        )
        if not path:
            return

        if fmt == "txt":
            success, error = export_history_txt(path)
        else:
            success, error = export_history_csv(path)

        if success:
            messagebox.showinfo("Export Complete", f"History exported to:\n{path}")
        else:
            messagebox.showerror("Export Failed", error)

    def _clear_history(self):
        if not messagebox.askyesno(
            "Clear History",
            "This will permanently delete all history records.\n\nAre you sure?"
        ):
            return
        clear_history()
        self._load_history()
        messagebox.showinfo("Done", "History cleared.")
