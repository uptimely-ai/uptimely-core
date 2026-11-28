"""Shared dataframe evaluation and engine frame types."""

import typing

import polars as pl

EAGER: typing.Literal["eager"] = "eager"
LAZY: typing.Literal["lazy"] = "lazy"
Evaluation = typing.Literal["eager", "lazy"]
PolarsFrame = pl.DataFrame | pl.LazyFrame


class ClassRegistry(typing.Protocol):
    """Provide import paths and evaluation modes for dataframe classes."""

    def classifications(self) -> dict[type[object], tuple[str, Evaluation]]: ...
