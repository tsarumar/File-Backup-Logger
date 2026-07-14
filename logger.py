import os
from datetime import datetime


class BackupLogger:
    """Writes a plain-text log line for every backup event."""

    def __init__(self, log_file="backup.log"):
        self.log_file = log_file
        if not os.path.exists(self.log_file):
            with open(self.log_file, "w", encoding="utf-8") as f:
                f.write(f"--- Log started {self._now()} ---\n")

    @staticmethod
    def _now():
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def log_start(self, source, backup_name, zipped):
        kind = "ZIP" if zipped else "COPY"
        line = f"[{self._now()}] START {kind}  {source}  -> {backup_name}\n"
        self._write(line)

    def log_finish(self, backup_name, file_count, duration):
        line = (
            f"[{self._now()}] DONE  {backup_name}  "
            f"files={file_count}  duration={duration}s\n"
        )
        self._write(line)

    def log_error(self, path, message):
        line = f"[{self._now()}] ERROR  {path}  |  {message}\n"
        self._write(line)

    def log_info(self, message):
        line = f"[{self._now()}] INFO  {message}\n"
        self._write(line)

    def _write(self, line):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass

    def read_all(self):
        if not os.path.exists(self.log_file):
            return ""
        with open(self.log_file, "r", encoding="utf-8") as f:
            return f.read()
