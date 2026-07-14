import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from backup import BackupManager
from logger import BackupLogger
from config import ConfigManager


class BackupGUI:
    """Tkinter front-end for the BackupManager."""

    def __init__(self, root):
        self.root = root
        self.root.title("File Backup Logger")
        self.root.geometry("740x560")
        self.root.minsize(620, 480)

        self.config = ConfigManager()
        self.logger = BackupLogger()
        self.manager = BackupManager(logger=self.logger)

        self.source_var = tk.StringVar(value=self.config.get("source"))
        self.dest_var = tk.StringVar(value=self.config.get("destination"))
        self.zip_var = tk.BooleanVar(value=self.config.get("zip"))
        self.interval_var = tk.IntVar(value=self.config.get("interval_minutes"))
        self.status_var = tk.StringVar(value="Ready.")

        self._auto_job = None
        self._worker = None

        self._build_widgets()
        self._schedule_auto()

    # --- widgets ----------------------------------------------------------

    def _build_widgets(self):
        pad = {"padx": 10, "pady": 5}

        # source row
        src_frame = tk.Frame(self.root)
        src_frame.pack(fill="x", **pad)
        tk.Label(src_frame, text="Source:", width=12, anchor="w").pack(side="left")
        tk.Entry(src_frame, textvariable=self.source_var).pack(
            side="left", fill="x", expand=True, padx=6
        )
        tk.Button(src_frame, text="Browse...", command=self._pick_source).pack(side="left")

        # destination row
        dst_frame = tk.Frame(self.root)
        dst_frame.pack(fill="x", **pad)
        tk.Label(dst_frame, text="Destination:", width=12, anchor="w").pack(side="left")
        tk.Entry(dst_frame, textvariable=self.dest_var).pack(
            side="left", fill="x", expand=True, padx=6
        )
        tk.Button(dst_frame, text="Browse...", command=self._pick_dest).pack(side="left")

        # options row
        opt_frame = tk.Frame(self.root)
        opt_frame.pack(fill="x", **pad)
        tk.Checkbutton(
            opt_frame, text="Zip the backup", variable=self.zip_var,
        ).pack(side="left")
        tk.Label(opt_frame, text="Auto every (minutes, 0 = off):").pack(side="left", padx=(20, 4))
        tk.Spinbox(
            opt_frame, from_=0, to=1440, width=6, textvariable=self.interval_var,
            command=self._on_interval_change,
        ).pack(side="left")
        tk.Button(
            opt_frame, text="Save prefs", command=self._save_prefs,
        ).pack(side="right", padx=4)

        # action row
        act_frame = tk.Frame(self.root)
        act_frame.pack(fill="x", **pad)
        self.backup_btn = tk.Button(
            act_frame, text="Back up now", width=15,
            bg="#4CAF50", fg="white", command=self._start_backup,
        )
        self.backup_btn.pack(side="left")
        tk.Button(
            act_frame, text="Show log", width=15, command=self._reload_log,
        ).pack(side="left", padx=6)
        tk.Button(
            act_frame, text="List backups", width=15, command=self._list_backups,
        ).pack(side="left", padx=6)

        # progress
        self.progress = ttk.Progressbar(self.root, mode="determinate")
        self.progress.pack(fill="x", **pad)

        # log area
        tk.Label(self.root, text="Activity:").pack(anchor="w", padx=10)
        self.log_area = scrolledtext.ScrolledText(self.root, height=14, wrap="word")
        self.log_area.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self.log_area.configure(state="disabled")

        # status bar
        tk.Label(
            self.root, textvariable=self.status_var,
            anchor="w", bd=1, relief="sunken",
        ).pack(fill="x", side="bottom")

    # --- helpers ----------------------------------------------------------

    def _pick_source(self):
        folder = filedialog.askdirectory(title="Choose source folder")
        if folder:
            self.source_var.set(folder)

    def _pick_dest(self):
        folder = filedialog.askdirectory(title="Choose destination folder")
        if folder:
            self.dest_var.set(folder)

    def _log_line(self, line):
        self.log_area.configure(state="normal")
        self.log_area.insert("end", line + "\n")
        self.log_area.see("end")
        self.log_area.configure(state="disabled")

    def _save_prefs(self):
        self.config.set("source", self.source_var.get().strip())
        self.config.set("destination", self.dest_var.get().strip())
        self.config.set("zip", bool(self.zip_var.get()))
        try:
            self.config.set("interval_minutes", int(self.interval_var.get()))
        except (tk.TclError, ValueError):
            self.config.set("interval_minutes", 0)
        self.config.save()
        self._log_line("Preferences saved.")
        self.status_var.set("Preferences saved.")

    def _reload_log(self):
        content = self.logger.read_all()
        self.log_area.configure(state="normal")
        self.log_area.delete("1.0", "end")
        self.log_area.insert("end", content)
        self.log_area.see("end")
        self.log_area.configure(state="disabled")

    def _list_backups(self):
        try:
            self.manager.set_destination(self.dest_var.get().strip())
        except NotADirectoryError:
            pass
        items = self.manager.list_backups()
        if not items:
            self._log_line("(no backups yet in destination)")
            return
        self._log_line("Backups in destination:")
        for name in items:
            self._log_line("  " + name)

    # --- backup workflow --------------------------------------------------

    def _start_backup(self):
        source = self.source_var.get().strip()
        dest = self.dest_var.get().strip()

        if not source or not os.path.isdir(source):
            messagebox.showwarning("Source", "Pick a source folder that exists.")
            return
        if not dest:
            messagebox.showwarning("Destination", "Pick a destination folder.")
            return

        # apply values to the manager
        try:
            self.manager.set_source(source)
        except NotADirectoryError as e:
            messagebox.showerror("Source", str(e))
            return
        self.manager.set_destination(dest)

        self._set_running(True)
        self.progress.configure(mode="determinate", value=0, maximum=1)
        self._log_line(f"--- Starting backup of {source} ---")

        self._worker = threading.Thread(target=self._backup_worker, daemon=True)
        self._worker.start()

    def _backup_worker(self):
        try:
            summary = self.manager.back_up(
                zipped=bool(self.zip_var.get()),
                on_progress=self._on_progress,
            )
            self.root.after(0, self._on_done, summary)
        except (NotADirectoryError, ValueError, PermissionError, OSError) as e:
            self.root.after(0, self._on_error, str(e))

    def _on_progress(self, current, total, name):
        # bounce back to the main thread
        def update():
            self.progress.configure(maximum=max(total, 1), value=current)
            self.status_var.set(f"Copying {current}/{total}: {name}")
        self.root.after(0, update)

    def _on_done(self, summary):
        self._set_running(False)
        self.progress.configure(value=self.progress["maximum"])
        self._log_line(
            f"--- Done. {summary['files']} files in {summary['duration']}s -> {summary['name']} ---"
        )
        self.status_var.set(
            f"Done. {summary['files']} files, {summary['duration']}s."
        )

    def _on_error(self, message):
        self._set_running(False)
        self.status_var.set("Error.")
        messagebox.showerror("Backup failed", message)
        self._log_line(f"ERROR: {message}")

    def _set_running(self, running):
        self.backup_btn.configure(state="disabled" if running else "normal")

    # --- auto-backup ------------------------------------------------------

    def _on_interval_change(self):
        self._save_prefs()
        self._schedule_auto()

    def _schedule_auto(self):
        # cancel any pending job
        if self._auto_job is not None:
            self.root.after_cancel(self._auto_job)
            self._auto_job = None
        try:
            minutes = int(self.interval_var.get())
        except (tk.TclError, ValueError):
            minutes = 0
        if minutes <= 0:
            return
        ms = minutes * 60 * 1000
        self._auto_job = self.root.after(ms, self._auto_fire)

    def _auto_fire(self):
        # only run if nothing is already running
        if self._worker is None or not self._worker.is_alive():
            self._start_backup()
        # reschedule regardless
        self._schedule_auto()
