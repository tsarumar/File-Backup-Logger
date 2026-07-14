import os
import shutil
import zipfile
import time
from datetime import datetime


class BackupManager:
    """
    Core class. Given a source and destination folder it makes a versioned
    backup copy (plain folder or zipped) and reports how it went.
    """

    def __init__(self, source=None, destination=None, logger=None):
        self.source = source
        self.destination = destination
        self.logger = logger

    # --- setters ----------------------------------------------------------

    def set_source(self, folder):
        if not os.path.isdir(folder):
            raise NotADirectoryError(f"{folder} is not a valid folder")
        self.source = folder

    def set_destination(self, folder):
        # destination doesn't have to exist yet, we can create it
        self.destination = folder

    # --- main work --------------------------------------------------------

    def back_up(self, zipped=False, on_progress=None):
        """
        Do one backup run. Returns a summary dict.
        `on_progress(current, total, filename)` fires per file if given.
        """
        if not self.source or not os.path.isdir(self.source):
            raise NotADirectoryError("Source folder is not set or does not exist.")
        if not self.destination:
            raise ValueError("Destination folder is not set.")

        os.makedirs(self.destination, exist_ok=True)

        date_str = datetime.now().strftime("%Y-%m-%d")
        version = self._next_version(date_str)
        base_name = f"backup_{date_str}_v{version}"

        start = time.time()
        if self.logger:
            self.logger.log_start(self.source, base_name, zipped)

        try:
            if zipped:
                total, backup_path = self._zip_backup(base_name, on_progress)
            else:
                total, backup_path = self._folder_backup(base_name, on_progress)
        except (PermissionError, OSError) as e:
            if self.logger:
                self.logger.log_error(self.source, str(e))
            raise

        duration = round(time.time() - start, 2)
        if self.logger:
            self.logger.log_finish(base_name, total, duration)

        return {
            "name": base_name,
            "path": backup_path,
            "files": total,
            "duration": duration,
            "zipped": zipped,
        }

    # --- helpers ----------------------------------------------------------

    def _next_version(self, date_str):
        """Find v1, v2, ... for a given date so we never overwrite."""
        existing = os.listdir(self.destination) if os.path.isdir(self.destination) else []
        prefix = f"backup_{date_str}_v"
        used = []
        for name in existing:
            if name.startswith(prefix):
                # strip the .zip extension if present
                stem = name[:-4] if name.endswith(".zip") else name
                tail = stem[len(prefix):]
                try:
                    used.append(int(tail))
                except ValueError:
                    continue
        return (max(used) + 1) if used else 1

    def _count_files(self, folder):
        n = 0
        for _, _, files in os.walk(folder):
            n += len(files)
        return n

    def _folder_backup(self, base_name, on_progress):
        dest_folder = os.path.join(self.destination, base_name)
        # Use copytree so nested folders come along, but do it file-by-file
        # so we can report progress.
        os.makedirs(dest_folder, exist_ok=True)
        total = self._count_files(self.source)
        moved = 0
        for root, dirs, files in os.walk(self.source):
            rel = os.path.relpath(root, self.source)
            target_root = os.path.join(dest_folder, rel) if rel != "." else dest_folder
            os.makedirs(target_root, exist_ok=True)
            for name in files:
                src = os.path.join(root, name)
                dst = os.path.join(target_root, name)
                try:
                    shutil.copy2(src, dst)
                except (PermissionError, OSError) as e:
                    if self.logger:
                        self.logger.log_error(src, str(e))
                    continue
                moved += 1
                if on_progress:
                    on_progress(moved, total, name)
        return moved, dest_folder

    def _zip_backup(self, base_name, on_progress):
        zip_path = os.path.join(self.destination, base_name + ".zip")
        total = self._count_files(self.source)
        added = 0
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(self.source):
                for name in files:
                    src = os.path.join(root, name)
                    arcname = os.path.relpath(src, self.source)
                    try:
                        zf.write(src, arcname)
                    except (PermissionError, OSError) as e:
                        if self.logger:
                            self.logger.log_error(src, str(e))
                        continue
                    added += 1
                    if on_progress:
                        on_progress(added, total, name)
        return added, zip_path

    # --- info -------------------------------------------------------------

    def list_backups(self):
        """Return backup names already in the destination, newest last."""
        if not self.destination or not os.path.isdir(self.destination):
            return []
        items = [f for f in os.listdir(self.destination) if f.startswith("backup_")]
        return sorted(items)
