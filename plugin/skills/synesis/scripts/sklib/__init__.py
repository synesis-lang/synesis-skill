# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""synesis-skill helper library.

Uses the published `synesis` and `synesis-coder` packages as libraries and never
modifies them. Everything here could later move into those packages; see
the skill README ("What should move upstream").
"""

# The skill's own version: the same as plugin/.claude-plugin/plugin.json (a test keeps them
# equal). It travels with the skill, so `sk.py doctor` knows it in Claude Code and in OpenCode.
__version__ = "0.5.0"
