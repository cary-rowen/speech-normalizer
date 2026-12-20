"""Preserve ASCII-only keyword matching on both Java Pattern and Android ICU."""

import re


def ascii_case_groups(pattern: str) -> str:
	# These groups contain literal alternatives, optionally wrapped in one noncapturing group.
	# ICU's (?i:) also folds Unicode characters such as long s and dotted/dotless i.
	pattern = re.sub(
		r"\(\?ai:((?:\(\?:)?(?:[A-Za-z|\u3400-\u9fff]|\\[^\w])+(?:\))?)\)",
		lambda match: (
			"(?:"
			+ re.sub(r"[A-Za-z]", lambda letter: f"[{letter[0].lower()}{letter[0].upper()}]", match[1])
			+ ")"
		),
		pattern,
	)
	assert "(?ai:" not in pattern, "Extend the ASCII converter before adding nonliteral keyword groups"
	return pattern
