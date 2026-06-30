"""
logger.py
---------
Writes and reads the clean history log stored in data/history.json.
Every delete operation is recorded here for the History Log page.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from core.scanner import format_size


# ---------------------------------------------------------------------------
# Path Setup
# ---------------------------------------------------------------------------

# Resolve history file path relative to project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
HISTORY_FILE = _PROJECT_ROOT / "data" / "history.json"


def _ensure_history_file():
    """Creates the history file if it does not exist."""
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not HISTORY_FILE.exists():
        _write_all([])


# ---------------------------------------------------------------------------
# Read / Write
# ---------------------------------------------------------------------------

def _read_all() -> list:
    """Reads all history entries from disk. Returns empty list on error."""
    _ensure_history_file()
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
    except (json.JSONDecodeError, OSError):
        pass
    return []


def _write_all(entries: list):
    """Writes all history entries to disk."""
    _ensure_history_file()
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)
    except OSError as e:
        print(f"[logger] Failed to write history: {e}")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def log_delete_summary(summary):
    """
    Logs all results from a DeleteSummary to the history file.

    Parameters
    ----------
    summary : DeleteSummary
        The result object returned by cleaner.execute_delete().
    """
    entries = _read_all()

    for result in summary.results:
        entry = {
            "timestamp": result.timestamp.isoformat(),
            "name": result.name,
            "path": result.path,
            "size": result.size,
            "size_str": result.size_str,
            "permanent": result.permanent,
            "success": result.success,
            "error": result.error,
            "status": result.status_str(),
        }
        entries.append(entry)

    # Keep last 2000 entries to avoid file bloat
    if len(entries) > 2000:
        entries = entries[-2000:]

    _write_all(entries)


def get_all_history() -> list:
    """
    Returns all history entries sorted newest first.

    Each entry is a dict with keys:
        timestamp, name, path, size, size_str,
        permanent, success, error, status
    """
    entries = _read_all()
    entries.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
    return entries


def get_history_filtered(start_date: datetime = None,
                         end_date: datetime = None,
                         success_only: bool = False,
                         permanent_only: bool = False) -> list:
    """
    Returns filtered history entries.

    Parameters
    ----------
    start_date : datetime, optional
        Only return entries on or after this date.
    end_date : datetime, optional
        Only return entries on or before this date.
    success_only : bool
        If True, only return successful deletions.
    permanent_only : bool
        If True, only return permanent deletions.
    """
    entries = get_all_history()
    filtered = []

    for entry in entries:
        try:
            ts = datetime.fromisoformat(entry["timestamp"])
        except (ValueError, KeyError):
            continue

        if start_date and ts < start_date:
            continue
        if end_date and ts > end_date:
            continue
        if success_only and not entry.get("success", False):
            continue
        if permanent_only and not entry.get("permanent", False):
            continue

        filtered.append(entry)

    return filtered


def get_total_space_freed() -> str:
    """Returns total space freed across all successful history entries."""
    entries = _read_all()
    total = sum(
        e.get("size", 0)
        for e in entries
        if e.get("success", False)
    )
    return format_size(total)


def get_stats() -> dict:
    """
    Returns summary statistics for the history log.

    Returns
    -------
    dict with keys:
        total_operations, success_count, fail_count,
        total_freed_str, permanent_count, recycle_count
    """
    entries = _read_all()
    success_entries = [e for e in entries if e.get("success", False)]
    fail_entries = [e for e in entries if not e.get("success", False)]
    permanent_entries = [e for e in success_entries if e.get("permanent", False)]
    recycle_entries = [e for e in success_entries if not e.get("permanent", False)]
    total_freed = sum(e.get("size", 0) for e in success_entries)

    return {
        "total_operations": len(entries),
        "success_count": len(success_entries),
        "fail_count": len(fail_entries),
        "total_freed_str": format_size(total_freed),
        "permanent_count": len(permanent_entries),
        "recycle_count": len(recycle_entries),
    }


def clear_history():
    """Clears all history entries from disk."""
    _write_all([])


def export_history_txt(output_path: str) -> tuple:
    """
    Exports history to a plain text file.

    Returns
    -------
    tuple : (success: bool, error: str)
    """
    entries = get_all_history()
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("PC CLEANER PRO - CLEAN HISTORY REPORT\n")
            f.write("=" * 60 + "\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total entries: {len(entries)}\n")
            f.write(f"Total space freed: {get_total_space_freed()}\n")
            f.write("=" * 60 + "\n\n")

            for entry in entries:
                ts = entry.get("timestamp", "Unknown")
                name = entry.get("name", "Unknown")
                size_str = entry.get("size_str", "0 B")
                status = entry.get("status", "Unknown")
                path = entry.get("path", "")

                f.write(f"[{ts}]\n")
                f.write(f"  Name   : {name}\n")
                f.write(f"  Path   : {path}\n")
                f.write(f"  Size   : {size_str}\n")
                f.write(f"  Status : {status}\n")
                f.write("\n")

        return True, ""
    except OSError as e:
        return False, str(e)


def export_history_csv(output_path: str) -> tuple:
    """
    Exports history to a CSV file.

    Returns
    -------
    tuple : (success: bool, error: str)
    """
    import csv
    entries = get_all_history()
    try:
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "timestamp", "name", "path", "size_str",
                "permanent", "success", "status", "error"
            ])
            writer.writeheader()
            for entry in entries:
                writer.writerow({
                    "timestamp": entry.get("timestamp", ""),
                    "name": entry.get("name", ""),
                    "path": entry.get("path", ""),
                    "size_str": entry.get("size_str", ""),
                    "permanent": entry.get("permanent", False),
                    "success": entry.get("success", False),
                    "status": entry.get("status", ""),
                    "error": entry.get("error", ""),
                })
        return True, ""
    except OSError as e:
        return False, str(e)
