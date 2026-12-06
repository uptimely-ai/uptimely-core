"""Prepare implementation metadata for Explorer function catalogs."""

from __future__ import annotations

import pathlib
import re
import typing

import docstring_parser

from uptimely.codebase.python import entrypoint as entrypoint_module
from uptimely.codebase.python import inspection

_SECTION_HEADER_COLON = re.compile(r"^([A-Z][A-Za-z ]*):(\n-+)$", flags=re.MULTILINE)
_DOCTEST_PROMPT = re.compile(r"^(?:>>>|\.\.\.) ?", flags=re.MULTILINE)
_DOCTEST_DIRECTIVE = re.compile(r"[ \t]*#[ \t]*doctest:.*$", flags=re.MULTILINE)


def _format_examples(examples: typing.Iterable[docstring_parser.DocstringExample]) -> str:
    """Render parsed example fragments as plain Python code with output.

    Doctest prompts and doctest directive comments are removed so the
    example reads as an ordinary snippet.

    Args:
        examples: Parsed docstring examples with optional snippets and output.

    Returns:
        The cleaned example text.
    """
    text = "\n".join(
        part for example in examples for part in (example.snippet, example.description) if part
    )
    text = _DOCTEST_PROMPT.sub("", text)
    return _DOCTEST_DIRECTIVE.sub("", text).strip()


def _parse_docstring(docstring: str) -> dict[str, typing.Any] | None:
    """Parse a function docstring into structured documentation sections.

    Numpy-style section headers that a Google-style linter suffixed with a
    colon are normalized back before parsing.

    Args:
        docstring: Cleaned docstring text in any style docstring_parser detects.

    Returns:
        Parsed documentation sections, or None when the docstring cannot be parsed.
    """
    normalized = _SECTION_HEADER_COLON.sub(r"\1\2", docstring)
    try:
        parsed = docstring_parser.parse(normalized)
    except docstring_parser.ParseError:
        return None
    returns = parsed.returns
    if parsed.style == docstring_parser.DocstringStyle.NUMPYDOC:
        # NumPy's Examples section is one continuous narrative; the parser
        # splits it whenever a new prompt follows output or a continuation.
        examples = [_format_examples(parsed.examples)] if parsed.examples else []
    else:
        examples = [_format_examples([example]) for example in parsed.examples]
    return {
        "summary": parsed.short_description,
        "body": parsed.long_description,
        "params": {parameter.arg_name: parameter.description for parameter in parsed.params},
        "returns": (returns.description or returns.type_name) if returns else None,
        "raises": [
            {"type": error.type_name, "description": error.description} for error in parsed.raises
        ],
        "examples": examples,
    }


def enrich_functions(
    function_definitions: dict[str, typing.Any],
    project_root: pathlib.Path | None,
) -> None:
    """Add inspected Python metadata to function catalog entries in place.

    Args:
        function_definitions: Serialized function declarations to enrich.
        project_root: Project directory used to identify source origins.
    """
    for function in function_definitions.values():
        if not isinstance(function, dict):
            continue
        validate_signature = function.get("validate_signature", True)
        function["signature_validation_disabled"] = not validate_signature
        entrypoint = function.get("entrypoint")
        if not isinstance(entrypoint, str) or ":" not in entrypoint:
            continue
        if validate_signature:
            function_entrypoint = entrypoint_module.Entrypoint(entrypoint)
            callable_inspection = inspection.CallableInspection.read(
                function_entrypoint, project_root
            )
            function["entrypoint_file"] = (
                pathlib.Path(callable_inspection.source_file).resolve().as_uri()
            )
            function["source_origin"] = callable_inspection.source_origin.kind
            if callable_inspection.source_origin.distribution is not None:
                function["source_distribution"] = callable_inspection.source_origin.distribution
            if callable_inspection.display_signature.args:
                function["python_args"] = callable_inspection.display_signature.args
            return_type = callable_inspection.display_signature.returns
            if return_type:
                function["return_type"] = return_type
            docstring = callable_inspection.docstring
            documentation = _parse_docstring(docstring) if docstring else None
            if documentation:
                function["doc"] = documentation
                if not function.get("description"):
                    function["description"] = documentation["summary"]
