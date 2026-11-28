"""Aggregate metadata discovered from a Python entrypoint."""

from __future__ import annotations

import dataclasses
import inspect
import pathlib
import typing

from . import address, dataframes, origin, signatures


@dataclasses.dataclass(frozen=True)
class DataFrameInspection:
    """Inspect dataframe annotations in a Python callable signature."""

    signature: signatures.Signature
    classes: tuple[type[object], ...]

    def accepts(
        self, annotation: object, *, nullable: bool = False, allow_none: bool = False
    ) -> bool:
        """Check whether an annotation accepts a declared dataframe contract."""
        return dataframes.accepts_frame_annotation(
            annotation, self.classes, nullable=nullable, allow_none=allow_none
        )

    def recognizes(self, annotation: object, *, allow_none: bool = False) -> bool:
        """Identify a dataframe annotation without inferring from an unknown type."""
        return annotation not in (inspect.Signature.empty, typing.Any, object) and self.accepts(
            annotation, allow_none=allow_none
        )

    @property
    def dataframe_arguments(self) -> list[str]:
        """Return parameter names annotated as registered dataframe types."""
        return [
            name
            for name, parameter in self.signature.parameters.items()
            if self.recognizes(parameter.annotation, allow_none=True)
        ]

    @property
    def returns_dataframe(self) -> bool:
        """Return whether the return annotation identifies a dataframe."""
        return self.recognizes(self.signature.return_annotation)


@dataclasses.dataclass(frozen=True)
class CallableInspection:
    """Metadata loaded from one validated Python entrypoint."""

    source_file: str
    source_origin: origin.SourceOrigin
    raw_signature: inspect.Signature
    display_signature: signatures.DisplaySignature
    docstring: str | None

    @classmethod
    def read(
        cls,
        implementation: address.Entrypoint,
        project_root: pathlib.Path | None,
    ) -> CallableInspection:
        """Inspect an entrypoint's source, origin, signature, and documentation."""
        function = implementation.function.load()
        raw_signature = inspect.signature(function, follow_wrapped=True, eval_str=True)
        return cls(
            source_file=implementation.module.source_file,
            source_origin=origin.OriginReader.read_source(function, project_root),
            raw_signature=raw_signature,
            display_signature=signatures.DisplaySignature.from_signature(raw_signature),
            docstring=inspect.getdoc(function),
        )
