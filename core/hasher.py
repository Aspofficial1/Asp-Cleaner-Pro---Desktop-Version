"""
hasher.py
---------
Finds duplicate files by comparing actual file content using MD5 hashing.
Groups duplicates together so the user can choose which copies to delete.
Runs in a background thread for large drives.
"""

import os
import hashlib
import threading
from pathlib import Path
from datetime import datetime
from collections import defaultdict

from core.scanner import format_size
from core.protector import is_protected


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------

def compute_md5(filepath: str, chunk_size: int = 65536) -> str:
    """
    Computes the MD5 hash of a file's content.

    Parameters
    ----------
    filepath : str
        Path to the file.
    chunk_size : int
        Read chunk size in bytes (default 64KB).

    Returns
    -------
    str : MD5 hex digest, or empty string on error.
    """
    hasher = hashlib.md5()
    try:
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()
    except (PermissionError, OSError, IOError):
        return ""


def compute_quick_hash(filepath: str, sample_size: int = 8192) -> str:
    """
    Computes a fast hash using only the first and last 8KB of a file.
    Used as a pre-filter before full MD5 to speed up duplicate detection.

    Returns
    -------
    str : Quick hash string, or empty string on error.
    """
    hasher = hashlib.md5()
    try:
        size = os.path.getsize(filepath)
        with open(filepath, "rb") as f:
            # Read first 8KB
            hasher.update(f.read(sample_size))
            # Read last 8KB if file is large enough
            if size > sample_size * 2:
                f.seek(-sample_size, 2)
                hasher.update(f.read(sample_size))
        # Include size in hash to avoid false positives
        hasher.update(str(size).encode())
        return hasher.hexdigest()
    except (PermissionError, OSError, IOError):
        return ""


# ---------------------------------------------------------------------------
# Duplicate Group
# ---------------------------------------------------------------------------

class DuplicateFile:
    """Represents a single file in a duplicate group."""

    def __init__(self, path: str, size: int, last_modified: datetime):
        self.path = path
        self.name = Path(path).name
        self.size = size
        self.size_str = format_size(size)
        self.last_modified = last_modified
        self.modified_str = last_modified.strftime("%Y-%m-%d %H:%M")


class DuplicateGroup:
    """
    Represents a group of files that are identical in content.
    """

    def __init__(self, file_hash: str, files: list):
        self.file_hash = file_hash
        self.files = files  # list of DuplicateFile
        # Sort by date: newest first
        self.files.sort(key=lambda f: f.last_modified, reverse=True)

    @property
    def count(self) -> int:
        return len(self.files)

    @property
    def wasted_space(self) -> int:
        """Space wasted by duplicates (all copies minus one original)."""
        if self.files:
            return self.files[0].size * (len(self.files) - 1)
        return 0

    @property
    def wasted_space_str(self) -> str:
        return format_size(self.wasted_space)

    @property
    def file_size(self) -> int:
        return self.files[0].size if self.files else 0

    @property
    def file_size_str(self) -> str:
        return format_size(self.file_size)

    def get_recommended_keep(self) -> DuplicateFile:
        """Returns the newest file — recommended to keep."""
        return self.files[0] if self.files else None

    def get_recommended_delete(self) -> list:
        """Returns all files except the newest — recommended to delete."""
        return self.files[1:] if len(self.files) > 1 else []


# ---------------------------------------------------------------------------
# Duplicate Finder
# ---------------------------------------------------------------------------

def find_duplicates(root_path: str, min_size_bytes: int = 1024,
                    progress_callback=None,
                    stop_event: threading.Event = None) -> list:
    """
    Scans root_path and returns a list of DuplicateGroup objects.

    Strategy:
    1. Group files by size (fast — no hashing needed for unique sizes)
    2. For size groups with 2+ files, compute quick hash
    3. For quick hash groups with 2+ files, compute full MD5
    4. Return confirmed duplicate groups

    Parameters
    ----------
    root_path : str
        Drive or folder to scan.
    min_size_bytes : int
        Minimum file size to consider (default 1KB — skips empty files).
    progress_callback : callable, optional
        Called with current folder path during scan.
    stop_event : threading.Event, optional
        Set to cancel scan.

    Returns
    -------
    list of DuplicateGroup sorted by wasted space descending
    """

    # Phase 1: Group by size
    size_groups = defaultdict(list)

    for dirpath, dirnames, filenames in os.walk(root_path, topdown=True):
        if stop_event and stop_event.is_set():
            break

        protected, _ = is_protected(dirpath)
        if protected:
            dirnames.clear()
            continue

        if progress_callback:
            progress_callback(f"Indexing: {dirpath}")

        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            try:
                size = os.path.getsize(filepath)
                if size >= min_size_bytes:
                    size_groups[size].append(filepath)
            except (PermissionError, OSError):
                continue

    # Phase 2: Quick hash on size groups with 2+ files
    quick_hash_groups = defaultdict(list)
    candidate_sizes = {size: paths for size, paths in size_groups.items()
                       if len(paths) >= 2}

    for size, paths in candidate_sizes.items():
        if stop_event and stop_event.is_set():
            break

        if progress_callback:
            progress_callback(f"Quick hashing {len(paths)} files of size {format_size(size)}")

        for filepath in paths:
            qhash = compute_quick_hash(filepath)
            if qhash:
                quick_hash_groups[qhash].append(filepath)

    # Phase 3: Full MD5 on quick hash groups with 2+ files
    full_hash_groups = defaultdict(list)
    candidates = {qh: paths for qh, paths in quick_hash_groups.items()
                  if len(paths) >= 2}

    for qhash, paths in candidates.items():
        if stop_event and stop_event.is_set():
            break

        if progress_callback:
            progress_callback(f"Full hashing {len(paths)} candidate files...")

        for filepath in paths:
            full_hash = compute_md5(filepath)
            if full_hash:
                full_hash_groups[full_hash].append(filepath)

    # Phase 4: Build DuplicateGroup objects
    duplicate_groups = []
    confirmed = {fh: paths for fh, paths in full_hash_groups.items()
                 if len(paths) >= 2}

    for file_hash, paths in confirmed.items():
        dup_files = []
        for filepath in paths:
            try:
                stat = os.stat(filepath)
                mtime = datetime.fromtimestamp(stat.st_mtime)
                dup_file = DuplicateFile(
                    path=filepath,
                    size=stat.st_size,
                    last_modified=mtime,
                )
                dup_files.append(dup_file)
            except (PermissionError, OSError):
                continue

        if len(dup_files) >= 2:
            group = DuplicateGroup(file_hash=file_hash, files=dup_files)
            duplicate_groups.append(group)

    # Sort by wasted space descending
    duplicate_groups.sort(key=lambda g: g.wasted_space, reverse=True)
    return duplicate_groups


def get_total_wasted_space(groups: list) -> str:
    """Returns total wasted space across all duplicate groups."""
    total = sum(g.wasted_space for g in groups)
    return format_size(total)
