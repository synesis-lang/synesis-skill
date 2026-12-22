# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The synesis-coder entry points the skill uses, in one place.

They come only from the public `synesis_coder.api` (a stable contract, with API_VERSION), which
synesis-coder has since 0.16.0; the installers pin a newer one. The import is lazy: commands that
do not run the coder work without it installed.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Optional

_CACHE: Optional[SimpleNamespace] = None


def coder() -> SimpleNamespace:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    from synesis_coder import api

    _CACHE = SimpleNamespace(
        api_version=api.API_VERSION,
        LLMClient=api.LLMClient, parse_json_response=api.parse_json_response,
        build_fix_messages=api.build_fix_messages,
        TokenUsage=api.TokenUsage, read_document=api.read_document,
        clean_document=api.clean_document,
        process_abstract=api.process_abstract, process_dataset=api.process_dataset,
        process_document=api.process_document, process_ontology=api.process_ontology,
        load_project_env=api.load_project_env,
    )
    return _CACHE


def last_run_summary() -> Optional[Any]:
    """The coder's run report summary of the last batch run in this process (0.16.0+)."""
    try:
        from synesis_coder import run_state
    except ImportError:
        return None
    return run_state.LAST_SUMMARY
