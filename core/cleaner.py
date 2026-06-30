"""
cleaner.py
----------
Handles all file and folder deletion operations.
Every delete passes through the safety pipeline:
  1. Protected path check
  2. Confirmation data preparation
  3. Long path handling
  4. Recycle Bin or permanent delete
  5. Result reporting
"""

import os
import shutil
import ctypes
from pathlib import Path
from datetime import datetime

import send2trash

from core.protector import is_protected
from core.scanner import format_size


# ---------------------------------------------------------------------------
# Result Objects
# ---------------------------------------------------------------------------

class DeleteResult:
    """
    Stores the outcome of a single delete operation.
    """

    def __init__(self, path: str, size: int, success: bool,
                 error: str = "", permanent: bool = False):
        self.path = path
        self.name = Path(path).name
        self.size = size
        self.size_str = format_size(size)
        self.success = success
        self.error = error
        self.permanent = permanent
        self.timestamp = datetime.now()

    def status_str(self) -> str:
        if self.success:
            return "Deleted" if self.permanent else "Sent to Recycle Bin"
        return f"Failed: {self.error}"


class DeleteSummary:
    """
    Aggregates results from a batch delete operation.
    """

    def __init__(self, results: list):
        self.results = results
        self.success_count = sum(1 for r in results if r.success)
        self.fail_count = sum(1 for r in results if not r.success)
        self.total_freed = sum(r.size for r in results if r.success)
        self.total_freed_str = format_size(self.total_freed)

    def failed_items(self) -> list:
        return [r for r in self.results if not r.success]

    def success_items(self) -> list:
        return [r for r in self.results if r.success]


# ---------------------------------------------------------------------------
# Long Path Handling
# ---------------------------------------------------------------------------

def _make_long_path_safe(path: str) -> str:
    """
    Prepends \\?\ to a path to bypass Windows 260-character path limit.
    Only applied on Windows when path is long enough to need it.
    """
    if os.name == "nt" and len(path) > 200:
        if not path.startswith("\\\\?\\"):
            path = "\\\\?\\" + os.path.abspath(path)
    return path


def _get_item_size(path: str) -> int:
    """
    Returns the size of a file or folder in bytes.
    Returns 0 on error.
    """
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        total = 0
        for dirpath, dirnames, filenames in os.walk(path):
            for f in filenames:
                try:
                    total += os.path.getsize(os.path.join(dirpath, f))
                except OSError:
                    continue
        return total
    except OSError:
        return 0


# ---------------------------------------------------------------------------
# Core Delete Functions
# ---------------------------------------------------------------------------

def delete_to_recycle_bin(path: str) -> tuple:
    """
    Sends a file or folder to the Windows Recycle Bin.

    Returns
    -------
    tuple : (success: bool, error: str)
    """
    try:
        send2trash.send2trash(path)
        return True, ""
    except Exception as e:
        return False, str(e)


def delete_permanent(path: str) -> tuple:
    """
    Permanently deletes a file or folder.
    Handles long paths and locked files gracefully.

    Returns
    -------
    tuple : (success: bool, error: str)
    """
    safe_path = _make_long_path_safe(path)
    try:
        if os.path.isfile(safe_path) or os.path.islink(safe_path):
            os.remove(safe_path)
        elif os.path.isdir(safe_path):
            shutil.rmtree(safe_path, onerror=_handle_rmtree_error)
        else:
            return False, "Path does not exist."
        return True, ""
    except PermissionError as e:
        return False, f"Permission denied: {e}"
    except FileNotFoundError:
        return True, ""  # Already gone, treat as success
    except Exception as e:
        return False, str(e)


def _handle_rmtree_error(func, path, exc_info):
    """
    Error handler for shutil.rmtree.
    Attempts to remove read-only attribute before retrying delete.
    """
    try:
        os.chmod(path, 0o777)
        func(path)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Safety Pipeline
# ---------------------------------------------------------------------------

def prepare_delete_confirmation(paths: list) -> dict:
    """
    Prepares confirmation data for a list of paths before deletion.
    Returns a dict with item details and total size.

    Parameters
    ----------
    paths : list of str
        Paths selected for deletion.

    Returns
    -------
    dict with keys:
        items: list of dicts (name, path, size_str, blocked, block_reason)
        total_size: int
        total_size_str: str
        blocked_count: int
        safe_count: int
    """
    items = []
    total_size = 0
    blocked_count = 0
    safe_count = 0

    for path in paths:
        protected, reason = is_protected(path)
        size = _get_item_size(path)

        item = {
            "name": Path(path).name,
            "path": path,
            "size": size,
            "size_str": format_size(size),
            "blocked": protected,
            "block_reason": reason,
        }
        items.append(item)

        if protected:
            blocked_count += 1
        else:
            safe_count += 1
            total_size += size

    return {
        "items": items,
        "total_size": total_size,
        "total_size_str": format_size(total_size),
        "blocked_count": blocked_count,
        "safe_count": safe_count,
    }


def execute_delete(paths: list, permanent: bool = False,
                   progress_callback=None) -> DeleteSummary:
    """
    Executes deletion for a list of paths after safety checks.

    Parameters
    ----------
    paths : list of str
        Paths to delete.
    permanent : bool
        If True, permanently delete. If False, send to Recycle Bin.
    progress_callback : callable, optional
        Called with (current_path: str) during batch delete.

    Returns
    -------
    DeleteSummary
    """
    results = []

    for path in paths:
        if progress_callback:
            progress_callback(path)

        # Safety check — never delete protected paths
        protected, reason = is_protected(path)
        if protected:
            results.append(DeleteResult(
                path=path,
                size=0,
                success=False,
                error=f"BLOCKED: {reason}",
                permanent=permanent,
            ))
            continue

        # Measure size before deletion
        size = _get_item_size(path)

        # Execute delete
        if permanent:
            success, error = delete_permanent(path)
        else:
            success, error = delete_to_recycle_bin(path)

        results.append(DeleteResult(
            path=path,
            size=size if success else 0,
            success=success,
            error=error,
            permanent=permanent,
        ))

    return DeleteSummary(results)


# ---------------------------------------------------------------------------
# Windows Recycle Bin Size
# ---------------------------------------------------------------------------

def get_recycle_bin_size() -> str:
    """
    Returns the total size of items in the Windows Recycle Bin.
    Returns "Unknown" on error.
    """
    try:
        SHQUERYRBINFO = ctypes.Structure
        class SHQUERYRBINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_ulong),
                ("i64Size", ctypes.c_longlong),
                ("i64NumItems", ctypes.c_longlong),
            ]

        rb_info = SHQUERYRBINFO()
        rb_info.cbSize = ctypes.sizeof(rb_info)
        result = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(rb_info))
        if result == 0:
            return format_size(rb_info.i64Size)
        return "Unknown"
    except Exception:
        return "Unknown"


def empty_recycle_bin() -> tuple:
    """
    Empties the Windows Recycle Bin.

    Returns
    -------
    tuple : (success: bool, error: str)
    """
    try:
        # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND = 0x7
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
        return True, ""
    except Exception as e:
        return False, str(e)
