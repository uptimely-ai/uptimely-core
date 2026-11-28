"""Dataframe metadata and conversion for Polars operations."""

from __future__ import annotations

import sys

import polars as pl

from . import types as frame_types


def is_arrow(value: object) -> bool:
    """Return whether an already-imported PyArrow value is a supported frame."""
    arrow = sys.modules.get("pyarrow")
    return arrow is not None and isinstance(value, (arrow.Table, arrow.RecordBatch))


class StandardFrame:
    """Describe a dataframe without changing the value passed between functions.

    Args:
        frame: A Polars, PyArrow, or configured dataframe instance.
        classes: Additional dataframe classes and their evaluation modes.
    """

    def __init__(self, frame: object, *, classes: frame_types.ClassRegistry | None = None) -> None:
        self._frame = frame
        self._classes = classes
        known: tuple[str, frame_types.Evaluation] | None = None
        if isinstance(frame, pl.LazyFrame):
            known = ("polars.LazyFrame", frame_types.LAZY)
        elif isinstance(frame, pl.DataFrame):
            known = ("polars.DataFrame", frame_types.EAGER)
        elif is_arrow(frame):
            arrow = sys.modules["pyarrow"]
            name = "Table" if isinstance(frame, arrow.Table) else "RecordBatch"
            known = (f"pyarrow.{name}", frame_types.EAGER)

        configured = classes.classifications().get(type(frame)) if classes is not None else None
        if known is not None and configured is not None and known[1] != configured[1]:
            raise ValueError(f"Dataframe class {configured[0]!r} has conflicting evaluation modes")
        classification = configured or known
        if classification is None:
            raise TypeError(f"Unsupported dataframe type: {type(frame).__name__}")
        self._class_name, self._evaluation = classification

    @property
    def frame(self) -> object:
        """Return the original dataframe object."""
        return self._frame

    @property
    def evaluation(self) -> frame_types.Evaluation:
        """Return whether the dataframe is eager or lazy."""
        return self._evaluation

    @property
    def class_name(self) -> str:
        """Return the registered import path for the dataframe class."""
        return self._class_name

    @property
    def row_count(self) -> int | None:
        """Return the eager row count, or None without collecting a lazy frame.

        Raises:
            TypeError: The eager dataframe class does not support row counts.
        """
        if self.evaluation == frame_types.LAZY:
            return None
        if isinstance(self.frame, pl.DataFrame):
            return self.frame.height
        if is_arrow(self.frame):
            return self.frame.num_rows
        raise TypeError(f"Row count is not supported for dataframe class {self.class_name}")

    @staticmethod
    def supports_engineframe(value: object) -> bool:
        """Return whether the built-in engine can convert the dataframe."""
        return isinstance(value, (pl.DataFrame, pl.LazyFrame)) or is_arrow(value)

    def head(self, rows: int) -> StandardFrame:
        """Return a new wrapper containing at most the requested number of rows.

        Args:
            rows: Nonnegative maximum row count.

        Raises:
            ValueError: The row count is not a nonnegative integer.
            TypeError: Limiting rows is not supported for the dataframe class.
        """
        if isinstance(rows, bool) or not isinstance(rows, int) or rows < 0:
            raise ValueError("rows must be a nonnegative integer")
        if isinstance(self.frame, (pl.DataFrame, pl.LazyFrame)):
            frame = self.frame.head(rows)
        elif is_arrow(self.frame):
            frame = self.frame.slice(0, rows)
        else:
            raise TypeError(f"Limiting rows is not supported for dataframe class {self.class_name}")
        return StandardFrame(frame, classes=self._classes)

    def collect(self) -> StandardFrame:
        """Return a new wrapper containing the eager dataframe.

        Raises:
            TypeError: Collection is not supported for the lazy dataframe class.
        """
        if self.evaluation == frame_types.EAGER:
            return StandardFrame(self.frame, classes=self._classes)
        if isinstance(self.frame, pl.LazyFrame):
            return StandardFrame(self.frame.collect(), classes=self._classes)
        raise TypeError(f"Collection is not supported for dataframe class {self.class_name}")

    def to_engineframe(self) -> frame_types.PolarsFrame:
        """Return a Polars dataframe without modifying the wrapped value.

        Raises:
            TypeError: Conversion is not supported for the dataframe class.
        """
        if isinstance(self.frame, (pl.DataFrame, pl.LazyFrame)):
            return self.frame
        if is_arrow(self.frame):
            frame = pl.from_arrow(self.frame)
            if isinstance(frame, pl.DataFrame):
                return frame
        raise TypeError(f"Conversion is not supported for dataframe class {self.class_name}")

    def to_engineframe_pair(
        self, other: StandardFrame
    ) -> tuple[frame_types.PolarsFrame, frame_types.PolarsFrame]:
        """Return compatible Polars frames, keeping both lazy when either is lazy.

        Args:
            other: The second dataframe.

        Returns:
            Two Polars dataframes with compatible evaluation modes.

        Raises:
            TypeError: Either dataframe cannot be converted to the engine format.
        """
        left, right = self.to_engineframe(), other.to_engineframe()
        if type(left) is not type(right):
            return left.lazy(), right.lazy()
        return left, right
