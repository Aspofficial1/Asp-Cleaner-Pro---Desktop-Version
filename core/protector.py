"""
protector.py
------------
Defines all protected system paths that must never be deleted.
Every delete operation must pass through is_protected() before executing.
"""

import os
from pathlib import Path


# Hard-coded system paths that are ALWAYS protected regardless of settings
SYSTEM_PROTECTED_PATHS = [
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "C:\\ProgramData",
    "C:\\System Volume Information",
    "C:\\Recovery",
    "C:\\Boot",
    "C:\\bootmgr",
    "C:\\pagefile.sys",
    "C:\\hiberfil.sys",
    "C:\\swapfile.sys",
]

# User-level protected paths (built dynamically at runtime)
def get_user_protected_paths():
    """
    Returns a list of user-level protected paths built from the current
    user's profile directory.
    """
    user_profile = os.environ.get("USERPROFILE", "C:\\Users\\User")
    return [
        os.path.join(user_profile, "AppData", "Roaming"),
        os.path.join(user_profile, "AppData", "Local", "Microsoft"),
        os.path.join(user_profile, "AppData", "Local", "Packages"),
        os.path.join(user_profile, "AppData", "LocalLow"),
        os.path.join(user_profile, "Documents"),
        os.path.join(user_profile, "Desktop"),
    ]


def get_all_protected_paths():
    """
    Returns the combined list of all protected paths (system + user).
    """
    return SYSTEM_PROTECTED_PATHS + get_user_protected_paths()


def normalize(path: str) -> str:
    """
    Normalizes a path string to lowercase with resolved separators
    for consistent comparison.
    """
    return os.path.normcase(os.path.normpath(str(path)))


def is_protected(path: str, custom_exclusions: list = None) -> tuple:
    """
    Checks if a given path is protected and must not be deleted.

    Parameters
    ----------
    path : str
        The path to check.
    custom_exclusions : list, optional
        Additional user-defined paths to protect (from settings).

    Returns
    -------
    tuple : (bool, str)
        (True, reason_string) if protected
        (False, "") if safe to proceed
    """
    target = normalize(path)

    # Rule 1: Path too short — likely a root or drive letter
    if len(target) <= 10:
        return True, "Path is too short — likely a root or drive. Blocked for safety."

    # Rule 2: Check against all system protected paths
    all_protected = get_all_protected_paths()
    if custom_exclusions:
        all_protected += custom_exclusions

    for protected in all_protected:
        protected_norm = normalize(protected)
        if target == protected_norm or target.startswith(protected_norm + os.sep):
            return True, f"Protected system path: {protected}"

    # Rule 3: Drive root check (e.g. C:\, D:\)
    path_obj = Path(path)
    if path_obj == path_obj.anchor:
        return True, "Cannot delete a drive root."

    return False, ""


def get_risk_level(path: str) -> str:
    """
    Returns a risk level string for a given path.

    Returns
    -------
    str : "SAFE", "CAUTION", or "DANGER"
    """
    target = normalize(path)
    name = Path(path).name.lower()

    # Danger — system paths
    protected, _ = is_protected(path)
    if protected:
        return "DANGER"

    # Caution — project-level folders that might be needed
    caution_names = [
        "node_modules",
        "venv",
        ".venv",
        "dist",
        "build",
        "target",
        ".git",
        "env",
    ]
    if name in caution_names:
        return "CAUTION"

    # Safe — known cache and junk
    safe_names = [
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".tox",
        ".next",
        ".nuxt",
        ".turbo",
        ".parcel-cache",
        ".eslintcache",
        ".stylelintcache",
        "coverage",
        "__macosx",
        "thumbs.db",
        ".gradle",
        ".m2",
        "pip_cache",
        "npm_cache",
    ]
    if name in safe_names or name.endswith(".pyc") or name.endswith(".egg-info"):
        return "SAFE"

    return "CAUTION"


def describe_risk(level: str) -> str:
    """
    Returns a human-readable description of a risk level.
    """
    descriptions = {
        "SAFE": "Safe to delete. This is a known cache or temporary file.",
        "CAUTION": "Delete with caution. This may be needed by an active project.",
        "DANGER": "Do NOT delete. This is a protected system path.",
    }
    return descriptions.get(level, "Unknown risk level.")
