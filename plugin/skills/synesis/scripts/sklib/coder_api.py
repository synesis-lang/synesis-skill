# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The synesis-coder entry points the skill uses, in one place.

From synesis-coder 0.16.0 they come from the public `synesis_coder.api` (a stable contract,
with API_VERSION). With 0.15.x, from the internal modules, as before. The import is lazy:
commands that do not run the coder work without it installed.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Optional

_CACHE: Optional[SimpleNamespace] = None


def coder() -> SimpleNamespace:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    try:
        from synesis_coder import api

        from synesis_coder.llm_client import LLMClient as _LLM

        ns = SimpleNamespace(
            has_api=True, api_version=api.API_VERSION,
            LLMClient=api.LLMClient, parse_json_response=api.parse_json_response,
            TokenUsage=api.TokenUsage, read_document=api.read_document,
            clean_document=api.clean_document, altered_guideline_lines=api.altered_guideline_lines,
            process_abstract=api.process_abstract, process_dataset=api.process_dataset,
            process_document=api.process_document, process_ontology=api.process_ontology,
            load_project_env=api.load_project_env,
        )
        # Looked up at call time on the class (tests and subclasses may replace it).
        ns.build_fix_messages = lambda *a, **k: _LLM._build_fix_messages(*a, **k)
    except ImportError:
        from synesis_coder.llm_client import LLMClient, _parse_json_response
        from synesis_coder.modes.abstract_mode import process_abstract
        from synesis_coder.modes.dataset_mode import process_dataset
        from synesis_coder.modes.document_mode import process_document, read_document
        from synesis_coder.modes.ontology_mode import process_ontology
        from synesis_coder.template_lint import altered_guideline_lines
        from synesis_coder.text_cleaner import clean_document
        from synesis_coder.token_usage import TokenUsage

        ns = SimpleNamespace(
            has_api=False, api_version=None, LLMClient=LLMClient,
            parse_json_response=_parse_json_response, TokenUsage=TokenUsage,
            read_document=read_document, clean_document=clean_document,
            altered_guideline_lines=altered_guideline_lines,
            process_abstract=process_abstract, process_dataset=process_dataset,
            process_document=process_document, process_ontology=process_ontology,
            load_project_env=None,
            build_fix_messages=lambda *a, **k: LLMClient._build_fix_messages(*a, **k),
        )
    _CACHE = ns
    return ns


def last_run_summary() -> Optional[Any]:
    """The coder's run report summary of the last batch run in this process (0.16.0+)."""
    try:
        from synesis_coder import run_state
    except ImportError:
        return None
    return run_state.LAST_SUMMARY
