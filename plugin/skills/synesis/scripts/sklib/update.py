# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Is there a newer version of the Synesis assistant? (`sk.py doctor`)

One HTTPS GET of a small public file, `version.json`, from the latest GitHub release. Nothing
is sent but the request itself. Off with SYNESIS_SKILL_NO_UPDATE_CHECK=1; without a network, or
on any error, the answer is "unknown" and nothing else happens.
"""
import json
import os
import re
import urllib.request
from typing import Dict, Optional, Tuple

from . import __version__

LATEST_URL = "https://github.com/synesis-lang/synesis-skill/releases/latest/download/version.json"
TIMEOUT_S = 3


def _key(v: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def latest(url: str = LATEST_URL, timeout: float = TIMEOUT_S) -> Optional[Dict[str, str]]:
    if os.environ.get("SYNESIS_SKILL_NO_UPDATE_CHECK"):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"synesis-skill/{__version__}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https URL
            data = json.loads(r.read(4096).decode("utf-8"))
        return data if isinstance(data, dict) and re.match(r"^\d+\.\d+", str(data.get("version", ""))) else None
    except Exception:
        return None


def status(installed: str = __version__, info: Optional[Dict[str, str]] = None, check: bool = True) -> Dict[str, str]:
    """installed, latest ('' if unknown) and state: current | update_available | unknown."""
    if info is None and check:
        info = latest()
    if not info:
        return {"installed": installed, "latest": "", "state": "unknown"}
    newest = str(info["version"])
    state = "update_available" if _key(newest) > _key(installed) else "current"
    return {"installed": installed, "latest": newest, "state": state}
