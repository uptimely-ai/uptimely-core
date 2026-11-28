"""Python dataframe classes recognized by implementation inspection."""

from __future__ import annotations

import importlib
import inspect
import types
import typing

import pydantic

from uptimely.dataframes import types as frame_types

DEFAULT_EAGER_CLASSES = ("polars.DataFrame",)
DEFAULT_LAZY_CLASSES = ("polars.LazyFrame",)


class DataFrameClasses(pydantic.BaseModel):
    """Additional eager and lazy Python classes, addressed by dotted import paths."""

    model_config = pydantic.ConfigDict(extra="forbid", frozen=True, strict=True)

    eager: list[str] = pydantic.Field(default_factory=list)
    lazy: list[str] = pydantic.Field(default_factory=list)

    @pydantic.field_validator("eager", "lazy")
    @classmethod
    def validate_paths(cls, paths: list[str]) -> list[str]:
        """Require dotted module and class names."""
        for path in paths:
            parts = path.split(".")
            if len(parts) < 2 or not all(part.isidentifier() for part in parts):
                raise ValueError(f"Dataframe class must be a dotted Python path: {path!r}")
        return paths

    def resolve(self) -> tuple[type[object], ...]:
        """Import configured classes and reject conflicting classifications."""
        return tuple(self.classifications())

    def classifications(self) -> dict[type[object], tuple[str, frame_types.Evaluation]]:
        """Resolve class paths and their eager or lazy classifications."""
        categories: dict[type[object], tuple[str, frame_types.Evaluation]] = {}
        for category, paths in (
            (frame_types.EAGER, (*DEFAULT_EAGER_CLASSES, *self.eager)),
            (frame_types.LAZY, (*DEFAULT_LAZY_CLASSES, *self.lazy)),
        ):
            for path in paths:
                module, _, name = path.rpartition(".")
                try:
                    value = getattr(importlib.import_module(module), name)
                except (ImportError, AttributeError) as error:
                    raise ValueError(f"Cannot import dataframe class {path!r}: {error}") from error
                if not isinstance(value, type):
                    raise ValueError(f"Dataframe class {path!r} is not a class")
                if value in categories and categories[value][1] != category:
                    raise ValueError(f"Dataframe class {path!r} is both eager and lazy")
                if value not in categories:
                    categories[value] = (path, category)
        return categories


def accepts_frame_annotation(
    annotation: object,
    classes: tuple[type[object], ...],
    *,
    nullable: bool = False,
    allow_none: bool = False,
) -> bool:
    """Check a resolved annotation against registered dataframe classes."""
    if annotation in (typing.Any, object, inspect.Signature.empty):
        return True
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return accepts_frame_annotation(
            typing.get_args(annotation)[0], classes, nullable=nullable, allow_none=allow_none
        )
    if origin in (typing.Union, types.UnionType):
        members = typing.get_args(annotation)
        has_none = type(None) in members
        return (
            (not nullable or has_none)
            and (allow_none or not has_none)
            and all(
                member is type(None) or accepts_frame_annotation(member, classes)
                for member in members
            )
            and any(member is not type(None) for member in members)
        )
    if nullable:
        return False
    return isinstance(annotation, type) and annotation in classes
