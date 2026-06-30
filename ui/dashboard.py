"""
dashboard.py
------------
Page 1 - Dashboard
The command center. Shows drive info, quick stats, and launches full scan.
"""

import tkinter as tk
from tkinter import ttk
import threading

from core.scanner import get_drive_list, get_drive_info, BackgroundScanner, format_size
from core.detector import detect_junk, get_total_reclaimable


# ---------------------------------------------------------------------------
# Colors & Fonts
# ---------------------------------------------------------------------------

BG         = "#FFFFFF"
TEXT       = "#000000"
TEXT_GRAY  = "#555555"
ACCENT     = "#0066FF"
SAFE_COL   = "#008000"
CAUTION    = "#CC8800"
DANGER_COL = "#CC0000"
BORDER     = "#DDDDDD"
CARD_BG    = "#F8F8F8"

FONT_TITLE  = ("Arial", 20, "bold")
FONT_HEAD   = ("Arial", 13, "bold")
FONT_BODY   = ("Arial", 11)
FONT_SMALL  = ("Arial", 9)
FONT_MONO   = ("Arial", 10)


# ---------------------------------------------------------------------------
# Dashboard Frame
# ---------------------------------------------------------------------------

class DashboardPage(tk.Frame):
    """
    Main dashboard page embedded inside the MainApp notebook/frame.
    """

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.app = app
        self._scanner = BackgroundScanner()
        self._scan_results = []
        self._junk_results = []
        self._selected_drive = tk.StringVar(value="C:\\")
        self._build_ui()
        self._refresh_drives()
        self._refresh_drive_info()

    # ------------------------------------------------------------------
    # UI Build
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Top header bar
        header = tk.Frame(self, bg=BG, pady=16)
        header.pack(fill="x", padx=24)

        tk.Label(
            header,
            text="DASHBOARD",
            font=FONT_TITLE,
            bg=BG,
            fg=TEXT,
        ).pack(side="left")

        tk.Label(
            header,
            text="Asp Pro Cleanr  |  Developer Edition",
            font=FONT_SMALL,
            bg=BG,
            fg=TEXT_GRAY,
        ).pack(side="right", pady=4)

        self._add_divider()

        # Drive selector row
        drive_row = tk.Frame(self, bg=BG, padx=24, pady=8)
        drive_row.pack(fill="x")

        tk.Label(drive_row, text="Select Drive:", font=FONT_BODY, bg=BG, fg=TEXT).pack(side="left")

        self._drive_menu = ttk.Combobox(
            drive_row,
            textvariable=self._selected_drive,
            state="readonly",
            font=FONT_BODY,
            width=8,
        )
        self._drive_menu.pack(side="left", padx=8)
        self._drive_menu.bind("<<ComboboxSelected>>", lambda e: self._refresh_drive_info())

        self._refresh_btn = tk.Button(
            drive_row,
            text="Refresh",
            font=FONT_SMALL,
            bg=BG,
            fg=TEXT,
            relief="solid",
            bd=1,
            padx=10,
            cursor="hand2",
            command=self._refresh_drives,
        )
        self._refresh_btn.pack(side="left", padx=4)

        # Last scan label
        self._last_scan_var = tk.StringVar(value="No scan run yet.")
        tk.Label(
            drive_row,
            textvariable=self._last_scan_var,
            font=FONT_SMALL,
            bg=BG,
            fg=TEXT_GRAY,
        ).pack(side="right")

        # Disk usage card
        self._disk_frame = tk.Frame(self, bg=CARD_BG, bd=1, relief="solid", padx=20, pady=14)
        self._disk_frame.pack(fill="x", padx=24, pady=4)
        self._build_disk_card()

        # Quick stats row
        stats_outer = tk.Frame(self, bg=BG, padx=24, pady=8)
        stats_outer.pack(fill="x")

        self._stat_vars = {
            "junk":   tk.StringVar(value="--"),
            "large":  tk.StringVar(value="--"),
            "dupes":  tk.StringVar(value="--"),
            "freed":  tk.StringVar(value="--"),
        }

        stat_defs = [
            ("Total Junk Found",      "junk",  DANGER_COL),
            ("Large Files Found",     "large", CAUTION),
            ("Duplicates Found",      "dupes", CAUTION),
            ("Space Recoverable",     "freed", SAFE_COL),
        ]

        for label, key, color in stat_defs:
            card = tk.Frame(stats_outer, bg=CARD_BG, bd=1, relief="solid",
                            padx=16, pady=12)
            card.pack(side="left", expand=True, fill="both", padx=4)
            tk.Label(card, textvariable=self._stat_vars[key],
                     font=("Arial", 18, "bold"), bg=CARD_BG, fg=color).pack()
            tk.Label(card, text=label,
                     font=FONT_SMALL, bg=CARD_BG, fg=TEXT_GRAY).pack()

        self._add_divider()

        # Scan button + progress
        scan_area = tk.Frame(self, bg=BG, padx=24, pady=8)
        scan_area.pack(fill="x")

        self._scan_btn = tk.Button(
            scan_area,
            text="START FULL SCAN",
            font=("Arial", 13, "bold"),
            bg="#000000",
            fg="#FFFFFF",
            activebackground="#333333",
            activeforeground="#FFFFFF",
            relief="flat",
            padx=32,
            pady=12,
            cursor="hand2",
            command=self._start_scan,
        )
        self._scan_btn.pack(side="left")

        self._stop_btn = tk.Button(
            scan_area,
            text="STOP",
            font=FONT_BODY,
            bg=BG,
            fg=DANGER_COL,
            relief="solid",
            bd=1,
            padx=16,
            pady=12,
            cursor="hand2",
            command=self._stop_scan,
            state="disabled",
        )
        self._stop_btn.pack(side="left", padx=8)

        self._progress_var = tk.StringVar(value="")
        tk.Label(
            scan_area,
            textvariable=self._progress_var,
            font=FONT_SMALL,
            bg=BG,
            fg=TEXT_GRAY,
        ).pack(side="left", padx=12)

        # Progress bar
        self._progress_bar = ttk.Progressbar(
            self,
            mode="indeterminate",
            length=WIN_W - 48,
        )
        self._progress_bar.pack(padx=24, pady=4, fill="x")

        self._add_divider()

        # Results summary area
        results_area = tk.Frame(self, bg=BG, padx=24, pady=8)
        results_area.pack(fill="both", expand=True)

        tk.Label(
            results_area,
            text="SCAN RESULTS",
            font=FONT_HEAD,
            bg=BG,
            fg=TEXT,
        ).pack(anchor="w")

        # Scrollable results list
        list_frame = tk.Frame(results_area, bg=BG)
        list_frame.pack(fill="both", expand=True, pady=4)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")

        self._results_list = tk.Listbox(
            list_frame,
            font=FONT_MONO,
            bg=CARD_BG,
            fg=TEXT,
            selectbackground=ACCENT,
            selectforeground="#FFFFFF",
            relief="solid",
            bd=1,
            yscrollcommand=scrollbar.set,
        )
        self._results_list.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self._results_list.yview)

        self._results_list.insert("end", "Run a scan to see results here.")

    def _build_disk_card(self):
        for w in self._disk_frame.winfo_children():
            w.destroy()

        drive = self._selected_drive.get()
        try:
            info = get_drive_info(drive)
        except Exception:
            tk.Label(self._disk_frame, text="Could not read drive info.",
                     font=FONT_BODY, bg=CARD_BG, fg=DANGER_COL).pack()
            return

        # Row: Total / Used / Free labels
        row = tk.Frame(self._disk_frame, bg=CARD_BG)
        row.pack(fill="x")

        for label, value, color in [
            ("Total", info["total_str"], TEXT),
            ("Used",  info["used_str"],  DANGER_COL),
            ("Free",  info["free_str"],  SAFE_COL),
        ]:
            col = tk.Frame(row, bg=CARD_BG)
            col.pack(side="left", padx=20)
            tk.Label(col, text=value, font=("Arial", 16, "bold"),
                     bg=CARD_BG, fg=color).pack()
            tk.Label(col, text=label, font=FONT_SMALL,
                     bg=CARD_BG, fg=TEXT_GRAY).pack()

        # Visual bar
        bar_outer = tk.Frame(self._disk_frame, bg=BORDER, height=14, bd=0)
        bar_outer.pack(fill="x", pady=8)
        bar_outer.pack_propagate(False)

        pct = info["percent"] / 100
        bar_color = SAFE_COL if pct < 0.7 else (CAUTION if pct < 0.9 else DANGER_COL)

        bar_inner = tk.Frame(bar_outer, bg=bar_color, height=14)
        bar_inner.place(relx=0, rely=0, relwidth=pct, relheight=1)

        tk.Label(
            self._disk_frame,
            text=f"{info['percent']:.1f}% used  —  Drive {drive}",
            font=FONT_SMALL,
            bg=CARD_BG,
            fg=TEXT_GRAY,
        ).pack(anchor="w")

    def _add_divider(self):
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24, pady=2)

    # ------------------------------------------------------------------
    # Drive Refresh
    # ------------------------------------------------------------------

    def _refresh_drives(self):
        drives = get_drive_list()
        self._drive_menu["values"] = drives
        if drives:
            if self._selected_drive.get() not in drives:
                self._selected_drive.set(drives[0])
        self._refresh_drive_info()

    def _refresh_drive_info(self):
        self._build_disk_card()

    # ------------------------------------------------------------------
    # Scan
    # ------------------------------------------------------------------

    def _start_scan(self):
        drive = self._selected_drive.get()
        self._scan_btn.config(state="disabled")
        self._stop_btn.config(state="normal")
        self._progress_bar.start(10)
        self._progress_var.set("Scanning...")
        self._results_list.delete(0, "end")
        self._results_list.insert("end", f"Scanning {drive} ...")

        def on_progress(current):
            short = current[-60:] if len(current) > 60 else current
            self._progress_var.set(f"Scanning: ...{short}")

        def on_complete(results):
            self._scan_results = results
            self._progress_bar.stop()
            self._scan_btn.config(state="normal")
            self._stop_btn.config(state="disabled")
            self._progress_var.set(f"Scan complete. {len(results)} items found.")

            # Run junk detection
            def detect():
                junk = detect_junk(drive, progress_callback=on_progress)
                self._junk_results = junk
                total = get_total_reclaimable(junk)
                self._update_stats(results, junk, total)

            threading.Thread(target=detect, daemon=True).start()

            import datetime
            self._last_scan_var.set(
                f"Last scan: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
            )

        from core.scanner import scan_directory
        self._scanner.start_scan(
            scan_directory,
            drive,
            depth=2,
            include_hidden=True,
            on_complete=on_complete,
            on_progress=on_progress,
        )

    def _stop_scan(self):
        self._scanner.stop_scan()
        self._progress_bar.stop()
        self._scan_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._progress_var.set("Scan stopped.")

    def _update_stats(self, results, junk_results, total_reclaimable):
        large_count = sum(1 for r in results if r.size > 104_857_600)
        self._stat_vars["junk"].set(f"{len(junk_results)} categories")
        self._stat_vars["large"].set(f"{large_count} files")
        self._stat_vars["dupes"].set("Run separately")
        self._stat_vars["freed"].set(total_reclaimable)

        self._results_list.delete(0, "end")
        for r in results[:50]:
            badge = {"SAFE": "[SAFE]", "CAUTION": "[CAUTION]", "DANGER": "[DANGER]"}.get(
                r.risk_level, "[?]"
            )
            line = f"{badge:<12} {r.size_str():<12} {r.name}"
            self._results_list.insert("end", line)

        self._refresh_drive_info()


WIN_W = 1280
