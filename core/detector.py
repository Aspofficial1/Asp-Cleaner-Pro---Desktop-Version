"""
detector.py
-----------
Detects known developer junk and system cache categories across a drive.
Each category has a name, risk level, and list of found paths with sizes.
"""

import os
from pathlib import Path
from datetime import datetime

from core.scanner import get_folder_size, format_size
from core.protector import is_protected


# ---------------------------------------------------------------------------
# Category Definitions
# ---------------------------------------------------------------------------

JUNK_CATEGORIES = [
    {
        "id": "pycache",
        "name": "__pycache__ Folders",
        "description": "Python bytecode cache folders generated automatically.",
        "targets": ["__pycache__"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "pyc_files",
        "name": "Compiled .pyc Files",
        "description": "Compiled Python bytecode files.",
        "targets": [".pyc"],
        "is_file": True,
        "risk": "SAFE",
    },
    {
        "id": "pytest_cache",
        "name": ".pytest_cache Folders",
        "description": "Pytest test runner cache.",
        "targets": [".pytest_cache"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "mypy_cache",
        "name": ".mypy_cache Folders",
        "description": "MyPy static type checker cache.",
        "targets": [".mypy_cache"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "tox",
        "name": ".tox Folders",
        "description": "Tox virtual environment testing cache.",
        "targets": [".tox"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "coverage",
        "name": "Coverage Report Folders",
        "description": "Code coverage report output folders.",
        "targets": ["coverage", "htmlcov", ".coverage"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "egg_info",
        "name": "*.egg-info Folders",
        "description": "Python package metadata generated during development installs.",
        "targets": [".egg-info"],
        "is_file": False,
        "risk": "SAFE",
        "suffix_match": True,
    },
    {
        "id": "node_modules",
        "name": "node_modules Folders",
        "description": "NPM/Yarn package dependencies. Safe if project is not active.",
        "targets": ["node_modules"],
        "is_file": False,
        "risk": "CAUTION",
    },
    {
        "id": "next_cache",
        "name": ".next Cache Folders",
        "description": "Next.js build and cache output.",
        "targets": [".next"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "nuxt_cache",
        "name": ".nuxt Cache Folders",
        "description": "Nuxt.js build cache.",
        "targets": [".nuxt"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "turbo_cache",
        "name": ".turbo Cache Folders",
        "description": "Turborepo build cache.",
        "targets": [".turbo"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "parcel_cache",
        "name": ".parcel-cache Folders",
        "description": "Parcel bundler cache.",
        "targets": [".parcel-cache"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "eslint_cache",
        "name": ".eslintcache Files",
        "description": "ESLint linter cache files.",
        "targets": [".eslintcache"],
        "is_file": True,
        "risk": "SAFE",
    },
    {
        "id": "stylelint_cache",
        "name": ".stylelintcache Files",
        "description": "Stylelint cache files.",
        "targets": [".stylelintcache"],
        "is_file": True,
        "risk": "SAFE",
    },
    {
        "id": "venv",
        "name": "Virtual Environment Folders",
        "description": "Python virtual environments. Safe if project is not active.",
        "targets": ["venv", ".venv", "env", ".env_py"],
        "is_file": False,
        "risk": "CAUTION",
    },
    {
        "id": "dist_build",
        "name": "dist / build Folders",
        "description": "Build output folders from Python or JS projects.",
        "targets": ["dist", "build"],
        "is_file": False,
        "risk": "CAUTION",
    },
    {
        "id": "target",
        "name": "target Folders (Java/Rust)",
        "description": "Build output for Maven, Gradle, and Cargo projects.",
        "targets": ["target"],
        "is_file": False,
        "risk": "CAUTION",
    },
    {
        "id": "gradle_cache",
        "name": ".gradle Cache",
        "description": "Gradle build tool cache. Safe to delete.",
        "targets": [".gradle"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "m2_cache",
        "name": ".m2 Maven Cache",
        "description": "Maven local repository and cache.",
        "targets": [".m2"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "macosx",
        "name": "__MACOSX Folders",
        "description": "Junk folders created by macOS when zipping files.",
        "targets": ["__macosx"],
        "is_file": False,
        "risk": "SAFE",
    },
    {
        "id": "log_files",
        "name": "Log Files (*.log)",
        "description": "Application and system log files.",
        "targets": [".log"],
        "is_file": True,
        "risk": "SAFE",
    },
    {
        "id": "thumbs",
        "name": "Thumbs.db Files",
        "description": "Windows thumbnail cache files.",
        "targets": ["thumbs.db"],
        "is_file": True,
        "risk": "SAFE",
    },
]


# ---------------------------------------------------------------------------
# Detection Logic
# ---------------------------------------------------------------------------

class DetectedItem:
    """Represents a single detected junk item (file or folder)."""

    def __init__(self, category_id: str, path: str, size: int,
                 item_count: int, last_modified: datetime, risk: str):
        self.category_id = category_id
        self.path = path
        self.name = Path(path).name
        self.size = size
        self.size_str = format_size(size)
        self.item_count = item_count
        self.last_modified = last_modified
        self.modified_str = last_modified.strftime("%Y-%m-%d %H:%M")
        self.risk = risk


class CategoryResult:
    """Holds all detected items for a single junk category."""

    def __init__(self, category: dict):
        self.id = category["id"]
        self.name = category["name"]
        self.description = category["description"]
        self.risk = category["risk"]
        self.items = []

    @property
    def total_size(self) -> int:
        return sum(i.size for i in self.items)

    @property
    def total_size_str(self) -> str:
        return format_size(self.total_size)

    @property
    def item_count(self) -> int:
        return len(self.items)


def detect_junk(root_path: str, progress_callback=None,
                stop_event=None) -> list:
    """
    Scans root_path and returns a list of CategoryResult objects,
    each containing the detected junk items for that category.

    Parameters
    ----------
    root_path : str
        Drive or folder to scan.
    progress_callback : callable, optional
        Called with current folder path string during scan.
    stop_event : threading.Event, optional
        Set to cancel detection.

    Returns
    -------
    list of CategoryResult (only categories that have at least 1 item)
    """
    # Build category map
    category_map = {cat["id"]: CategoryResult(cat) for cat in JUNK_CATEGORIES}
    cat_defs = {cat["id"]: cat for cat in JUNK_CATEGORIES}

    for dirpath, dirnames, filenames in os.walk(root_path, topdown=True):
        if stop_event and stop_event.is_set():
            break

        # Skip protected directories
        protected, _ = is_protected(dirpath)
        if protected:
            dirnames.clear()
            continue

        if progress_callback:
            progress_callback(dirpath)

        # Check subdirectories
        dirs_to_remove = []
        for dirname in dirnames:
            full_path = os.path.join(dirpath, dirname)
            lower_name = dirname.lower()

            for cat_id, cat_def in cat_defs.items():
                if cat_def["is_file"]:
                    continue

                matched = False

                if cat_def.get("suffix_match"):
                    for target in cat_def["targets"]:
                        if lower_name.endswith(target.lower()):
                            matched = True
                            break
                else:
                    if lower_name in [t.lower() for t in cat_def["targets"]]:
                        matched = True

                if matched:
                    try:
                        size, count = get_folder_size(full_path)
                        try:
                            stat = os.stat(full_path)
                            mtime = datetime.fromtimestamp(stat.st_mtime)
                        except OSError:
                            mtime = datetime.now()

                        item = DetectedItem(
                            category_id=cat_id,
                            path=full_path,
                            size=size,
                            item_count=count,
                            last_modified=mtime,
                            risk=cat_def["risk"],
                        )
                        category_map[cat_id].items.append(item)

                        # Do not recurse into matched junk folders
                        dirs_to_remove.append(dirname)
                    except (PermissionError, OSError):
                        pass
                    break

        for d in dirs_to_remove:
            if d in dirnames:
                dirnames.remove(d)

        # Check files
        for filename in filenames:
            full_path = os.path.join(dirpath, filename)
            lower_name = filename.lower()
            ext = Path(filename).suffix.lower()

            for cat_id, cat_def in cat_defs.items():
                if not cat_def["is_file"]:
                    continue

                matched = False
                for target in cat_def["targets"]:
                    t = target.lower()
                    if t.startswith("."):
                        # Extension match
                        if ext == t or lower_name == t:
                            matched = True
                            break
                    else:
                        if lower_name == t:
                            matched = True
                            break

                if matched:
                    try:
                        stat = os.stat(full_path)
                        size = stat.st_size
                        mtime = datetime.fromtimestamp(stat.st_mtime)

                        item = DetectedItem(
                            category_id=cat_id,
                            path=full_path,
                            size=size,
                            item_count=1,
                            last_modified=mtime,
                            risk=cat_def["risk"],
                        )
                        category_map[cat_id].items.append(item)
                    except (PermissionError, OSError):
                        pass
                    break

    # Return only categories that found something
    return [cr for cr in category_map.values() if cr.item_count > 0]


def get_total_reclaimable(category_results: list) -> str:
    """Returns total reclaimable space across all category results."""
    total = sum(cr.total_size for cr in category_results)
    return format_size(total)
