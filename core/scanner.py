"""
scanner.py
----------
Handles all disk scanning operations.
Provides folder size calculation, file discovery, and drive info.
All scanning runs in a background thread to keep the UI responsive.
"""

import os
import threading
from pathlib import Path
from datetime import datetime

import psutil

from core.protector import is_protected, get_risk_level


class ScanResult:
    """
    Stores the result of a single scanned folder or file entry.
    """

    def __init__(self, path: str, size: int, item_count: int,
                 last_modified: datetime, is_file: bool = False):
        self.path = path
        self.name = Path(path).name
        self.size = size
        self.item_count = item_count
        self.last_modified = last_modified
        self.is_file = is_file
        self.risk_level = get_risk_level(path)
        protected, reason = is_protected(path)
        self.is_protected = protected
        self.protection_reason = reason

    def size_str(self) -> str:
        """Returns human-readable size string."""
        return format_size(self.size)

    def modified_str(self) -> str:
        """Returns formatted last modified date string."""
        return self.last_modified.strftime("%Y-%m-%d %H:%M")


def format_size(size_bytes: int) -> str:
    """
    Converts a byte count into a human-readable string.
    """
    if size_bytes >= 1_073_741_824:
        return f"{size_bytes / 1_073_741_824:.2f} GB"
    elif size_bytes >= 1_048_576:
        return f"{size_bytes / 1_048_576:.2f} MB"
    elif size_bytes >= 1024:
        return f"{size_bytes / 1024:.2f} KB"
    else:
        return f"{size_bytes} B"


def get_drive_list() -> list:
    """
    Returns a list of available drive letters on the system.
    Example: ['C:\\', 'D:\\']
    """
    drives = []
    for partition in psutil.disk_partitions(all=False):
        if os.path.exists(partition.mountpoint):
            drives.append(partition.mountpoint)
    return drives


def get_drive_info(drive: str) -> dict:
    """
    Returns disk usage info for a given drive.

    Returns
    -------
    dict with keys: total, used, free, percent
    """
    usage = psutil.disk_usage(drive)
    return {
        "total": usage.total,
        "used": usage.used,
        "free": usage.free,
        "percent": usage.percent,
        "total_str": format_size(usage.total),
        "used_str": format_size(usage.used),
        "free_str": format_size(usage.free),
    }


def get_folder_size(path: str) -> tuple:
    """
    Recursively calculates the total size and item count of a folder.

    Returns
    -------
    tuple : (total_size_bytes, item_count)
    """
    total_size = 0
    item_count = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_file(follow_symlinks=False):
                    total_size += entry.stat().st_size
                    item_count += 1
                elif entry.is_dir(follow_symlinks=False):
                    sub_size, sub_count = get_folder_size(entry.path)
                    total_size += sub_size
                    item_count += sub_count
            except (PermissionError, OSError):
                continue
    except (PermissionError, OSError):
        pass
    return total_size, item_count


def scan_directory(path: str, depth: int = 1, include_hidden: bool = True,
                   progress_callback=None, stop_event: threading.Event = None) -> list:
    """
    Scans a directory and returns a list of ScanResult objects sorted by size.

    Parameters
    ----------
    path : str
        Root path to scan.
    depth : int
        How many levels deep to scan (1 = immediate children only).
    include_hidden : bool
        Whether to include hidden folders/files.
    progress_callback : callable, optional
        Called with (current_item_name: str) during scan for UI updates.
    stop_event : threading.Event, optional
        Set this event to cancel the scan mid-way.

    Returns
    -------
    list of ScanResult sorted by size descending
    """
    results = []

    try:
        entries = list(os.scandir(path))
    except (PermissionError, OSError):
        return results

    for entry in entries:
        if stop_event and stop_event.is_set():
            break

        try:
            # Skip hidden files/folders if option is off
            if not include_hidden:
                if entry.name.startswith(".") or _is_windows_hidden(entry.path):
                    continue

            if progress_callback:
                progress_callback(entry.name)

            if entry.is_dir(follow_symlinks=False):
                size, count = get_folder_size(entry.path)
                try:
                    mtime = datetime.fromtimestamp(entry.stat().st_mtime)
                except OSError:
                    mtime = datetime.now()

                result = ScanResult(
                    path=entry.path,
                    size=size,
                    item_count=count,
                    last_modified=mtime,
                    is_file=False,
                )
                results.append(result)

                # Recurse deeper if depth allows
                if depth > 1:
                    sub_results = scan_directory(
                        entry.path,
                        depth=depth - 1,
                        include_hidden=include_hidden,
                        progress_callback=progress_callback,
                        stop_event=stop_event,
                    )
                    results.extend(sub_results)

            elif entry.is_file(follow_symlinks=False):
                try:
                    stat = entry.stat()
                    size = stat.st_size
                    mtime = datetime.fromtimestamp(stat.st_mtime)
                except OSError:
                    size = 0
                    mtime = datetime.now()

                result = ScanResult(
                    path=entry.path,
                    size=size,
                    item_count=1,
                    last_modified=mtime,
                    is_file=True,
                )
                results.append(result)

        except (PermissionError, OSError):
            continue

    results.sort(key=lambda r: r.size, reverse=True)
    return results


def find_large_files(root_path: str, min_size_bytes: int = 104_857_600,
                     extensions: list = None, progress_callback=None,
                     stop_event: threading.Event = None) -> list:
    """
    Recursively finds files larger than min_size_bytes.

    Parameters
    ----------
    root_path : str
        Drive or folder to scan.
    min_size_bytes : int
        Minimum file size in bytes (default 100MB).
    extensions : list, optional
        Filter by file extension list e.g. ['.zip', '.iso'].
        If None, all file types are returned.
    progress_callback : callable, optional
        Called with current folder name during scan.
    stop_event : threading.Event, optional
        Set to cancel scan.

    Returns
    -------
    list of ScanResult sorted by size descending
    """
    results = []

    for dirpath, dirnames, filenames in os.walk(root_path):
        if stop_event and stop_event.is_set():
            break

        if progress_callback:
            progress_callback(dirpath)

        # Remove protected dirs from walk to avoid scanning them
        protected, _ = is_protected(dirpath)
        if protected:
            dirnames.clear()
            continue

        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            try:
                stat = os.stat(filepath)
                size = stat.st_size

                if size < min_size_bytes:
                    continue

                if extensions:
                    ext = Path(filename).suffix.lower()
                    if ext not in extensions:
                        continue

                mtime = datetime.fromtimestamp(stat.st_mtime)
                result = ScanResult(
                    path=filepath,
                    size=size,
                    item_count=1,
                    last_modified=mtime,
                    is_file=True,
                )
                results.append(result)

            except (PermissionError, OSError):
                continue

    results.sort(key=lambda r: r.size, reverse=True)
    return results


def _is_windows_hidden(path: str) -> bool:
    """
    Checks if a file or folder has the Windows hidden attribute set.
    Returns False on non-Windows systems.
    """
    try:
        import ctypes
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        if attrs == -1:
            return False
        return bool(attrs & 2)  # FILE_ATTRIBUTE_HIDDEN = 0x2
    except Exception:
        return False


class BackgroundScanner:
    """
    Wraps scan functions to run in a background thread.
    Provides start, stop, and callback hooks for the UI.
    """

    def __init__(self):
        self._thread = None
        self._stop_event = threading.Event()

    def start_scan(self, target_func, *args, on_complete=None, on_progress=None, **kwargs):
        """
        Starts a scan function in a background thread.

        Parameters
        ----------
        target_func : callable
            The scan function to run (e.g. scan_directory).
        on_complete : callable, optional
            Called with results list when scan finishes.
        on_progress : callable, optional
            Called with current item name during scan.
        """
        self._stop_event.clear()

        def run():
            kwargs["progress_callback"] = on_progress
            kwargs["stop_event"] = self._stop_event
            results = target_func(*args, **kwargs)
            if on_complete:
                on_complete(results)

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop_scan(self):
        """Signals the running scan to stop."""
        self._stop_event.set()

    def is_running(self) -> bool:
        """Returns True if a scan is currently running."""
        return self._thread is not None and self._thread.is_alive()
