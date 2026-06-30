"""
splash.py
---------
Handles the application startup sequence:
1. SplashScreen  - plays the intro video (8 seconds) with welcome text overlay
2. IntroScreen   - shows the intro image (blurred) with GET STARTED button
"""

import tkinter as tk
from tkinter import font as tkfont
from pathlib import Path
import threading
import time

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from PIL import Image, ImageTk, ImageFilter
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# ---------------------------------------------------------------------------
# Asset Paths
# ---------------------------------------------------------------------------

ASSETS = Path("D:/New Project For CV and Web II/Python_Desk_Cleanr/assets")
VIDEO_PATH   = ASSETS / "video" / "applcation starting video.mp4"
INTRO_IMAGE  = ASSETS / "images" / "intoImage.jpg"
ICON_PATH    = ASSETS / "icon" / "applcation_icon.jpg"

# Timing (seconds)
VIDEO_DURATION   = 8.0
TEXT_START       = 2.0
WELCOME_TEXT     = "Welcome to Asp Pro Cleanr"

# Window
WIN_W = 900
WIN_H = 600


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _center_window(win, w, h):
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    x = (sw - w) // 2
    y = (sh - h) // 2
    win.geometry(f"{w}x{h}+{x}+{y}")


def _set_icon(win):
    if PIL_AVAILABLE and ICON_PATH.exists():
        try:
            img = Image.open(str(ICON_PATH)).resize((32, 32))
            icon = ImageTk.PhotoImage(img)
            win.iconphoto(True, icon)
            win._icon_ref = icon
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Splash Screen (Video)
# ---------------------------------------------------------------------------

class SplashScreen:
    """
    Plays the intro video in a centered 900x600 window.
    Overlays welcome text starting at 2 seconds.
    Calls on_complete() when video ends at 8 seconds.
    Falls back to a static color screen if video/cv2 not available.
    """

    def __init__(self, on_complete):
        self.on_complete = on_complete
        self._running = True

        self.root = tk.Tk()
        self.root.title("Asp Pro Cleanr")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)  # No title bar for splash
        _center_window(self.root, WIN_W, WIN_H)
        _set_icon(self.root)

        # Canvas fills the entire window
        self.canvas = tk.Canvas(
            self.root,
            width=WIN_W,
            height=WIN_H,
            bg="#000000",
            highlightthickness=0,
        )
        self.canvas.pack()

        # Text label (hidden until TEXT_START)
        self._text_id = self.canvas.create_text(
            WIN_W // 2,
            WIN_H // 2 + 20,
            text=WELCOME_TEXT,
            font=("Arial", 26, "bold"),
            fill="#FFFFFF",
            state="hidden",
        )

        # Sub label
        self._sub_id = self.canvas.create_text(
            WIN_W // 2,
            WIN_H // 2 + 60,
            text="Developer Storage Cleaner",
            font=("Arial", 13),
            fill="#CCCCCC",
            state="hidden",
        )

        self._photo_ref = None
        self._start_time = time.time()

        if CV2_AVAILABLE and PIL_AVAILABLE and VIDEO_PATH.exists():
            self._play_video()
        else:
            # Fallback: animated text countdown
            self._fallback_splash()

    def _play_video(self):
        cap = cv2.VideoCapture(str(VIDEO_PATH))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        delay_ms = max(1, int(1000 / fps))

        def next_frame():
            if not self._running:
                cap.release()
                return

            elapsed = time.time() - self._start_time

            # Show welcome text at 2 seconds
            if elapsed >= TEXT_START:
                self.canvas.itemconfig(self._text_id, state="normal")
                self.canvas.itemconfig(self._sub_id, state="normal")

            # End video at 8 seconds
            if elapsed >= VIDEO_DURATION:
                cap.release()
                self._finish()
                return

            ret, frame = cap.read()
            if not ret:
                # Loop video if it ends before 8 seconds
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self.root.after(delay_ms, next_frame)
                return

            # Resize frame to window
            frame = cv2.resize(frame, (WIN_W, WIN_H))
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)
            photo = ImageTk.PhotoImage(image=img)

            # Draw frame on canvas (behind text)
            self.canvas.create_image(0, 0, anchor="nw", image=photo)
            self.canvas.tag_raise(self._text_id)
            self.canvas.tag_raise(self._sub_id)
            self._photo_ref = photo

            self.root.after(delay_ms, next_frame)

        self.root.after(0, next_frame)
        self.root.mainloop()

    def _fallback_splash(self):
        """Fallback when cv2 or video not available — animated black screen."""
        self.canvas.configure(bg="#000000")
        self.canvas.itemconfig(self._text_id, state="normal")
        self.canvas.itemconfig(self._sub_id, state="normal")

        # Loading bar
        bar_bg = self.canvas.create_rectangle(
            WIN_W // 2 - 150, WIN_H - 80,
            WIN_W // 2 + 150, WIN_H - 60,
            outline="#333333", fill="#111111",
        )
        bar_fill = self.canvas.create_rectangle(
            WIN_W // 2 - 150, WIN_H - 80,
            WIN_W // 2 - 150, WIN_H - 60,
            outline="", fill="#0066FF",
        )
        status_text = self.canvas.create_text(
            WIN_W // 2, WIN_H - 45,
            text="Loading...",
            font=("Arial", 9),
            fill="#666666",
        )

        steps = 80
        step_duration = int((VIDEO_DURATION * 1000) / steps)
        current = [0]

        def animate():
            if current[0] >= steps:
                self._finish()
                return
            current[0] += 1
            progress = current[0] / steps
            x2 = (WIN_W // 2 - 150) + int(300 * progress)
            self.canvas.coords(
                bar_fill,
                WIN_W // 2 - 150, WIN_H - 80,
                x2, WIN_H - 60,
            )
            pct = int(progress * 100)
            self.canvas.itemconfig(status_text, text=f"Initializing... {pct}%")
            self.root.after(step_duration, animate)

        self.root.after(int(TEXT_START * 1000), lambda: (
            self.canvas.itemconfig(self._text_id, state="normal"),
            self.canvas.itemconfig(self._sub_id, state="normal"),
        ))
        self.root.after(0, animate)
        self.root.mainloop()

    def _finish(self):
        self._running = False
        self.root.after(0, self._destroy)

    def _destroy(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        self.on_complete()


# ---------------------------------------------------------------------------
# Intro Screen (Image + GET STARTED button)
# ---------------------------------------------------------------------------

class IntroScreen:
    """
    Shows the intro image (blurred) as background.
    App name and GET STARTED button centered on top.
    Calls on_enter() when button clicked.
    """

    def __init__(self, on_enter):
        self.on_enter = on_enter
        self._dots = 0
        self._anim_running = True

        self.root = tk.Tk()
        self.root.title("Asp Pro Cleanr")
        self.root.resizable(False, False)
        _center_window(self.root, WIN_W, WIN_H)
        _set_icon(self.root)

        self.canvas = tk.Canvas(
            self.root,
            width=WIN_W,
            height=WIN_H,
            bg="#FFFFFF",
            highlightthickness=0,
        )
        self.canvas.pack()

        self._load_background()
        self._build_ui()
        self._animate_dots()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _load_background(self):
        if PIL_AVAILABLE and INTRO_IMAGE.exists():
            try:
                img = Image.open(str(INTRO_IMAGE)).resize((WIN_W, WIN_H))
                img = img.filter(ImageFilter.GaussianBlur(radius=8))
                # Lighten the blurred image so white UI elements are readable
                overlay = Image.new("RGBA", img.size, (255, 255, 255, 120))
                img = img.convert("RGBA")
                img = Image.alpha_composite(img, overlay).convert("RGB")
                self._bg_photo = ImageTk.PhotoImage(img)
                self.canvas.create_image(0, 0, anchor="nw", image=self._bg_photo)
            except Exception:
                self.canvas.configure(bg="#F0F0F0")
        else:
            self.canvas.configure(bg="#F0F0F0")

    def _build_ui(self):
        center_x = WIN_W // 2
        center_y = WIN_H // 2

        # Semi-transparent white card behind content
        self.canvas.create_rectangle(
            center_x - 280, center_y - 160,
            center_x + 280, center_y + 160,
            fill="#FFFFFF", outline="#DDDDDD", width=1,
        )

        # App title
        self.canvas.create_text(
            center_x, center_y - 100,
            text="ASP PRO CLEANR",
            font=("Arial", 28, "bold"),
            fill="#000000",
        )

        # Subtitle
        self.canvas.create_text(
            center_x, center_y - 60,
            text="Developer Storage Cleaner  |  Windows Edition",
            font=("Arial", 11),
            fill="#444444",
        )

        # Divider line
        self.canvas.create_line(
            center_x - 200, center_y - 35,
            center_x + 200, center_y - 35,
            fill="#CCCCCC", width=1,
        )

        # Loading animation text
        self._loading_id = self.canvas.create_text(
            center_x, center_y,
            text="Initializing",
            font=("Arial", 10),
            fill="#888888",
        )

        # GET STARTED button (built with a Frame placed via canvas window)
        btn_frame = tk.Frame(self.root, bg="#000000", bd=0)
        btn = tk.Button(
            btn_frame,
            text="GET STARTED",
            font=("Arial", 13, "bold"),
            fg="#FFFFFF",
            bg="#000000",
            activeforeground="#000000",
            activebackground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=40,
            pady=12,
            cursor="hand2",
            command=self._enter,
        )
        btn.pack()

        self.canvas.create_window(
            center_x, center_y + 80,
            window=btn_frame,
        )

        # Version tag
        self.canvas.create_text(
            center_x, center_y + 140,
            text="v1.0.0  |  Build With Asp",
            font=("Arial", 9),
            fill="#AAAAAA",
        )

    def _animate_dots(self):
        if not self._anim_running:
            return
        dots = "." * (self._dots % 4)
        self.canvas.itemconfig(self._loading_id, text=f"Initializing{dots}")
        self._dots += 1
        self.root.after(500, self._animate_dots)

    def _enter(self):
        self._anim_running = False
        try:
            self.root.destroy()
        except Exception:
            pass
        self.on_enter()

    def _on_close(self):
        self._anim_running = False
        try:
            self.root.destroy()
        except Exception:
            pass
        import sys
        sys.exit(0)
