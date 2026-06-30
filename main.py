"""
main.py
-------
Asp Pro Cleanr - Entry Point
Runs the startup sequence then launches the main application window.

Startup sequence:
1. SplashScreen  (video + welcome text)
2. IntroScreen   (blurred image + GET STARTED button)
3. MainApp       (tabbed window with all 9 pages)
"""

import tkinter as tk
from tkinter import ttk
from pathlib import Path

# ---------------------------------------------------------------------------
# Asset Paths
# ---------------------------------------------------------------------------

ASSETS     = Path("D:/New Project For CV and Web II/Python_Desk_Cleanr/assets")
ICON_PATH  = ASSETS / "icon" / "applcation_icon.jpg"

# ---------------------------------------------------------------------------
# Window Constants
# ---------------------------------------------------------------------------

APP_W = 1280
APP_H = 720
APP_TITLE = "Asp Pro Cleanr - Developer Edition"

# ---------------------------------------------------------------------------
# Colors & Fonts (shared across all pages)
# ---------------------------------------------------------------------------

BG        = "#FFFFFF"
TEXT      = "#000000"
TEXT_GRAY = "#555555"
ACCENT    = "#0066FF"
BORDER    = "#DDDDDD"
CARD_BG   = "#F8F8F8"
NAV_BG    = "#000000"
NAV_FG    = "#FFFFFF"
NAV_SEL   = "#333333"

FONT_NAV   = ("Arial", 10, "bold")
FONT_TITLE = ("Arial", 20, "bold")


# ---------------------------------------------------------------------------
# Main Application Window
# ---------------------------------------------------------------------------

class MainApp:
    """
    Main application window. Contains the left-side navigation bar
    and swaps page frames on nav click.
    """

    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.geometry(f"{APP_W}x{APP_H}")
        self.root.resizable(True, True)
        self.root.configure(bg=BG)
        self._set_icon()
        self._center_window()
        self._build_ui()
        self._show_page("Dashboard")

    def _set_icon(self):
        try:
            from PIL import Image, ImageTk
            if ICON_PATH.exists():
                img = Image.open(str(ICON_PATH)).resize((32, 32))
                icon = ImageTk.PhotoImage(img)
                self.root.iconphoto(True, icon)
                self.root._icon_ref = icon
        except Exception:
            pass

    def _center_window(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - APP_W) // 2
        y = (sh - APP_H) // 2
        self.root.geometry(f"{APP_W}x{APP_H}+{x}+{y}")

    def _build_ui(self):
        # Main layout: left nav + right content
        self._main_frame = tk.Frame(self.root, bg=BG)
        self._main_frame.pack(fill="both", expand=True)

        # Left navigation bar
        self._nav = tk.Frame(self._main_frame, bg=NAV_BG, width=190)
        self._nav.pack(side="left", fill="y")
        self._nav.pack_propagate(False)

        # App logo / name in nav
        logo_frame = tk.Frame(self._nav, bg=NAV_BG, pady=20)
        logo_frame.pack(fill="x")
        tk.Label(logo_frame, text="ASP PRO", font=("Arial", 14, "bold"),
                 bg=NAV_BG, fg="#FFFFFF").pack()
        tk.Label(logo_frame, text="CLEANR", font=("Arial", 14, "bold"),
                 bg=NAV_BG, fg=ACCENT).pack()
        tk.Label(logo_frame, text="Developer Edition", font=("Arial", 8),
                 bg=NAV_BG, fg="#888888").pack()

        tk.Frame(self._nav, bg="#333333", height=1).pack(fill="x", pady=4)

        # Nav buttons
        self._nav_buttons = {}
        self._current_page = None
        self._page_frames = {}

        pages = [
            ("Dashboard",        "01  DASHBOARD"),
            ("DevJunk",          "02  DEV JUNK"),
            ("FolderExplorer",   "03  FOLDER EXPLORER"),
            ("LargeFiles",       "04  LARGE FILES"),
            ("DuplicateFinder",  "05  DUPLICATES"),
            ("TempCleaner",      "06  TEMP JUNK"),
            ("DeepScan",         "07  DEEP SCAN"),
            ("HistoryLog",       "08  HISTORY LOG"),
            ("Settings",         "09  SETTINGS"),
        ]

        for page_key, label in pages:
            btn = tk.Button(
                self._nav,
                text=label,
                font=FONT_NAV,
                bg=NAV_BG,
                fg=NAV_FG,
                activebackground=NAV_SEL,
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                anchor="w",
                padx=20,
                pady=10,
                cursor="hand2",
                command=lambda k=page_key: self._show_page(k),
            )
            btn.pack(fill="x")
            self._nav_buttons[page_key] = btn

        # Spacer
        tk.Frame(self._nav, bg=NAV_BG).pack(fill="both", expand=True)

        # Version at bottom of nav
        tk.Label(
            self._nav,
            text="v1.0.0  |  Build With Asp",
            font=("Arial", 8),
            bg=NAV_BG,
            fg="#555555",
            pady=10,
        ).pack()

        # Right content area
        self._content = tk.Frame(self._main_frame, bg=BG)
        self._content.pack(side="left", fill="both", expand=True)

        # Load all pages (lazy - only when first visited)
        self._page_classes = {
            "Dashboard":       self._load_dashboard,
            "DevJunk":         self._load_dev_junk,
            "FolderExplorer":  self._load_folder_explorer,
            "LargeFiles":      self._load_large_files,
            "DuplicateFinder": self._load_duplicate_finder,
            "TempCleaner":     self._load_temp_cleaner,
            "DeepScan":        self._load_deep_scan,
            "HistoryLog":      self._load_history_log,
            "Settings":        self._load_settings,
        }

    def _show_page(self, page_key):
        # Update nav button styles
        for key, btn in self._nav_buttons.items():
            if key == page_key:
                btn.config(bg=NAV_SEL, fg="#FFFFFF")
            else:
                btn.config(bg=NAV_BG, fg=NAV_FG)

        # Hide current page
        if self._current_page and self._current_page in self._page_frames:
            self._page_frames[self._current_page].pack_forget()

        # Lazy-load page if not yet created
        if page_key not in self._page_frames:
            frame = self._page_classes[page_key]()
            self._page_frames[page_key] = frame

        # Show selected page
        self._page_frames[page_key].pack(fill="both", expand=True)
        self._current_page = page_key

    # ------------------------------------------------------------------
    # Page Loaders (lazy initialization)
    # ------------------------------------------------------------------

    def _load_dashboard(self):
        from ui.dashboard import DashboardPage
        return DashboardPage(self._content, self)

    def _load_dev_junk(self):
        from ui.dev_junk import DevJunkPage
        return DevJunkPage(self._content, self)

    def _load_folder_explorer(self):
        from ui.folder_explorer import FolderExplorerPage
        return FolderExplorerPage(self._content, self)

    def _load_large_files(self):
        from ui.large_files import LargeFilesPage
        return LargeFilesPage(self._content, self)

    def _load_duplicate_finder(self):
        from ui.duplicate_finder import DuplicateFinderPage
        return DuplicateFinderPage(self._content, self)

    def _load_temp_cleaner(self):
        from ui.temp_cleaner import TempCleanerPage
        return TempCleanerPage(self._content, self)

    def _load_deep_scan(self):
        from ui.deep_scan import DeepScanPage
        return DeepScanPage(self._content, self)

    def _load_history_log(self):
        from ui.history_log import HistoryLogPage
        return HistoryLogPage(self._content, self)

    def _load_settings(self):
        from ui.settings import SettingsPage
        return SettingsPage(self._content, self)

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def run_splash_then_intro(on_done):
    """Runs splash screen then intro screen, then calls on_done."""
    try:
        from ui.splash import SplashScreen, IntroScreen

        def after_splash():
            IntroScreen(on_enter=on_done)

        SplashScreen(on_complete=after_splash)

    except Exception as e:
        print(f"[main] Splash/Intro error (skipping): {e}")
        on_done()


def main():
    """Application entry point."""

    # Install required packages check
    _check_dependencies()

    app_instance = [None]

    def launch_app():
        app = MainApp()
        app_instance[0] = app
        app.run()

    # Run: Splash -> Intro -> Main App
    run_splash_then_intro(on_done=launch_app)


def _check_dependencies():
    """Warn user if optional packages are missing."""
    missing = []
    try:
        import cv2
    except ImportError:
        missing.append("opencv-python  (for video splash)")
    try:
        from PIL import Image
    except ImportError:
        missing.append("Pillow  (for image/video support)")

    if missing:
        print("[Asp Pro Cleanr] Optional packages not installed:")
        for m in missing:
            print(f"  pip install {m}")
        print("App will run with fallback splash screen.\n")


if __name__ == "__main__":
    main()
