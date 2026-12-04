import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
import keyboard
from PIL import Image, ImageDraw
import pyautogui
import pystray

pyautogui.FAILSAFE = False
TASK_NAME = "KeepAwakeProStartup"

# Save settings in AppData so they persist even if you move or rebuild the .exe
CONFIG_DIR = os.path.join(
    os.getenv("APPDATA", os.path.expanduser("~")), "KeepAwakePro"
)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


class KeepAwakePro:

    def __init__(self, root):
        self.root = root
        self.root.title("Keep Awake Pro")
        self.root.geometry("350x450")
        self.root.resizable(False, False)

        self.is_running = False
        self.tray_icon = None
        self.toggle_hotkey_id = None
        self.quit_hotkey_id = None

        # Load previously saved settings
        self.settings = self.load_settings()

        # Admin status warning
        if not is_admin():
            tk.Label(
                root,
                text="⚠ Run as Admin for Presence Lock & Global Hotkeys",
                font=("Arial", 8, "bold"),
                fg="#D84315",
            ).pack(pady=(6, 0))

        # Status Display
        self.status_label = tk.Label(
            root, text="Status: Inactive", font=("Arial", 12, "bold"), fg="gray"
        )
        self.status_label.pack(pady=(10, 6))

        # Custom Interval Input
        interval_frame = tk.Frame(root)
        interval_frame.pack(pady=4)
        tk.Label(
            interval_frame, text="Interval (seconds):", font=("Arial", 10)
        ).pack(side=tk.LEFT, padx=5)
        self.interval_var = tk.StringVar(
            value=str(self.settings.get("interval", "60"))
        )
        self.interval_entry = tk.Entry(
            interval_frame, textvariable=self.interval_var, width=6, justify="center"
        )
        self.interval_entry.pack(side=tk.LEFT)

        # Custom Hotkeys Frame
        hotkey_frame = tk.LabelFrame(
            root, text="Global Hotkeys", font=("Arial", 9, "bold"), padx=10, pady=6
        )
        hotkey_frame.pack(pady=8, padx=15, fill="x")

        # Start/Stop Hotkey
        row1 = tk.Frame(hotkey_frame)
        row1.pack(fill="x", pady=2)
        tk.Label(row1, text="Start / Stop Key:", font=("Arial", 9)).pack(
            side=tk.LEFT
        )
        self.toggle_key_var = tk.StringVar(
            value=self.settings.get("toggle_key", "ctrl+alt+k")
        )
        tk.Entry(
            row1, textvariable=self.toggle_key_var, width=14, justify="center"
        ).pack(side=tk.RIGHT)

        # Close App Hotkey
        row2 = tk.Frame(hotkey_frame)
        row2.pack(fill="x", pady=2)
        tk.Label(row2, text="Close App Key:", font=("Arial", 9)).pack(
            side=tk.LEFT
        )
        self.quit_key_var = tk.StringVar(
            value=self.settings.get("quit_key", "ctrl+alt+q")
        )
        tk.Entry(
            row2, textvariable=self.quit_key_var, width=14, justify="center"
        ).pack(side=tk.RIGHT)

        # Apply & Save Hotkeys Button
        tk.Button(
            hotkey_frame,
            text="Apply & Save Hotkeys",
            font=("Arial", 8),
            command=self.register_hotkeys,
        ).pack(pady=(5, 0))

        # Auto-start on Boot Checkbox
        self.autostart_var = tk.BooleanVar(value=self.check_autostart_exists())
        self.autostart_chk = tk.Checkbutton(
            root,
            text="Auto-start when laptop boots up",
            font=("Arial", 9),
            variable=self.autostart_var,
            command=self.toggle_autostart,
        )
        self.autostart_chk.pack(pady=4)

        # Action Buttons
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=6)

        self.toggle_btn = tk.Button(
            btn_frame,
            text="Start Keeping Awake",
            font=("Arial", 10, "bold"),
            width=20,
            height=2,
            bg="#4CAF50",
            fg="white",
            command=self.toggle_state,
        )
        self.toggle_btn.pack(pady=(0, 6))

        self.tray_btn = tk.Button(
            btn_frame,
            text="Minimize to System Tray",
            font=("Arial", 9),
            command=self.hide_to_tray,
        )
        self.tray_btn.pack()

        # Register saved hotkeys on launch
        self.register_hotkeys(silent=True)

        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)

    # --- Settings Persistence ---
    def load_settings(self):
        defaults = {
            "interval": "60",
            "toggle_key": "ctrl+alt+k",
            "quit_key": "ctrl+alt+q",
        }
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    defaults.update(data)
        except Exception:
            pass
        return defaults

    def save_settings(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            data = {
                "interval": self.interval_var.get().strip(),
                "toggle_key": self.toggle_key_var.get().strip().lower(),
                "quit_key": self.quit_key_var.get().strip().lower(),
            }
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception:
            pass
    # --- Global Hotkeys ---
    def register_hotkeys(self, silent=False):
        try:
            if self.toggle_hotkey_id is not None:
                keyboard.remove_hotkey(self.toggle_hotkey_id)
                self.toggle_hotkey_id = None
            if self.quit_hotkey_id is not None:
                keyboard.remove_hotkey(self.quit_hotkey_id)
                self.quit_hotkey_id = None

            t_key = self.toggle_key_var.get().strip().lower()
            q_key = self.quit_key_var.get().strip().lower()

            if t_key:
                self.toggle_hotkey_id = keyboard.add_hotkey(
                    t_key, lambda: self.root.after(0, self.toggle_state)
                )
            if q_key:
                self.quit_hotkey_id = keyboard.add_hotkey(
                    q_key, lambda: self.root.after(0, self.quit_app)
                )

            if not silent:
                self.save_settings()
                messagebox.showinfo(
                    "Settings Saved",
                    f"Start/Stop: {t_key}\nClose App: {q_key}",
                )
        except Exception as e:
            messagebox.showerror(
                "Invalid Hotkey",
                f"Could not bind hotkey. Use formats like 'ctrl+alt+k' or 'f9'.\n\nError: {e}",
            )

    # --- Auto-Start via Windows Task Scheduler ---
    def get_exe_path(self):
        if getattr(sys, "frozen", False):
            return sys.executable
        return os.path.abspath(__file__)

    def check_autostart_exists(self):
        res = subprocess.run(
            ["schtasks", "/query", "/tn", TASK_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return res.returncode == 0

    def toggle_autostart(self):
        if not is_admin():
            messagebox.showwarning(
                "Admin Required",
                "Please run the app as Administrator to change boot startup settings.",
            )
            self.autostart_var.set(not self.autostart_var.get())
            return

        if self.autostart_var.get():
            exe_path = self.get_exe_path()
            cmd = [
                "schtasks",
                "/create",
                "/tn",
                TASK_NAME,
                "/tr",
                f'"{exe_path}"',
                "/sc",
                "onlogon",
                "/rl",
                "highest",
                "/f",
            ]
            res = subprocess.run(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
            if res.returncode != 0:
                messagebox.showerror("Error", "Failed to enable auto-start.")
                self.autostart_var.set(False)
        else:
            subprocess.run(
                ["schtasks", "/delete", "/tn", TASK_NAME, "/f"],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

    # --- Core Keep Awake & Presence Lock Logic ---
    def set_presence_sensing(self, enable: bool):
        cmd = ["net", "start" if enable else "stop", "SensrSvc"]
        subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW)

    def get_interval(self):
        try:
            val = int(self.interval_var.get())
            if val < 1:
                raise ValueError
            return val
        except ValueError:
            messagebox.showerror(
                "Invalid Input",
                "Please enter a valid whole number (1 or higher).",
            )
            return None

    def toggle_state(self):
        if not self.is_running:
            interval = self.get_interval()
            if interval is None:
                return

            # Save interval & hotkeys whenever you start
            self.save_settings()

            self.is_running = True
            self.interval_entry.config(state="disabled")
            self.status_label.config(text="Status: Active", fg="#2E7D32")
            self.toggle_btn.config(text="Stop", bg="#F44336")

            self.set_presence_sensing(False)

            threading.Thread(
                target=self.keep_awake_loop, args=(interval,), daemon=True
            ).start()
        else:
            self.stop_active_mode()

    def stop_active_mode(self):
        if self.is_running:
            self.is_running = False
            self.set_presence_sensing(True)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

        self.interval_entry.config(state="normal")
        self.status_label.config(text="Status: Inactive", fg="gray")
        self.toggle_btn.config(text="Start Keeping Awake", bg="#4CAF50")

    def keep_awake_loop(self, interval):
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)

        while self.is_running:
            for _ in range(interval):
                if not self.is_running:
                    return
                time.sleep(1)

            if self.is_running:
                pyautogui.moveRel(60, 0, duration=0.2)
                pyautogui.moveRel(-60, 0, duration=0.2)

    # --- System Tray & Exit ---
    def create_tray_image(self):
        img = Image.new("RGB", (64, 64), color=(30, 30, 30))
        draw = ImageDraw.Draw(img)
        draw.ellipse((12, 12, 52, 52), fill=(76, 175, 80))
        return img

    def hide_to_tray(self):
        self.root.withdraw()
        menu = pystray.Menu(
            pystray.MenuItem("Open Window", self.restore_from_tray, default=True),
            pystray.MenuItem("Quit & Restore Normal", self.quit_from_tray),
        )
        self.tray_icon = pystray.Icon(
            "keep_awake", self.create_tray_image(), "Keep Awake Pro", menu
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def restore_from_tray(self, icon=None, item=None):
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.root.after(0, self.root.deiconify)

    def quit_from_tray(self, icon=None, item=None):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.quit_app)

    def quit_app(self):
        self.save_settings()
        self.is_running = False
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        subprocess.Popen(
            ["net", "start", "SensrSvc"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()
        os._exit(0)


if __name__ == "__main__":
    root = tk.Tk()
    app = KeepAwakePro(root)
    root.mainloop()
