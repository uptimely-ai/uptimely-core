import importlib
import sys

import polars as pl
import pytest

from uptimely import dataframes
from uptimely.codebase.python import dataframes as dataframe_classes
from uptimely.dataframes import backend
from uptimely.spec import feature_types


def test_backend_factory_is_independent_of_engine_configuration() -> None:
    assert isinstance(backend.create_backend("POLARS"), backend.PolarsBackend)
    with pytest.raises(ValueError, match="Unsupported dataframe backend: unknown"):
        backend.create_backend("unknown")


class ExtraEagerFrame:
    pass


class ExtraLazyFrame:
    pass


@pytest.mark.parametrize("lazy", [False, True])
def test_standard_frame_collects_without_replacing_original(lazy: bool) -> None:
    original = pl.DataFrame({"value": [1, 2]})
    frame = original.lazy() if lazy else original
    wrapped = dataframes.StandardFrame(frame)
    assert wrapped.frame is frame
    assert wrapped.class_name == ("polars.LazyFrame" if lazy else "polars.DataFrame")
    assert wrapped.evaluation == ("lazy" if lazy else "eager")
    assert wrapped.to_engineframe() is frame

    collected = wrapped.collect()
    assert collected is not wrapped
    assert collected.evaluation == "eager"
    assert collected.class_name == "polars.DataFrame"
    assert isinstance(collected.frame, pl.DataFrame)
    assert collected.frame.equals(original)
    assert wrapped.frame is frame
    assert wrapped.evaluation == ("lazy" if lazy else "eager")


@pytest.mark.parametrize("rows", [0, 3])
def test_standard_frame_row_count_without_collecting(
    rows: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = pl.DataFrame({"value": range(rows)})

    def fail_collect(*args: object, **kwargs: object) -> pl.DataFrame:
        raise AssertionError("row_count must not collect lazy frames")

    monkeypatch.setattr(pl.LazyFrame, "collect", fail_collect)
    assert dataframes.StandardFrame(frame).row_count == rows
    assert dataframes.StandardFrame(frame.lazy()).row_count is None


@pytest.mark.parametrize("kind", ["Table", "RecordBatch"])
@pytest.mark.parametrize("rows", [0, 3])
def test_standard_frame_arrow_row_count(kind: str, rows: int) -> None:
    arrow = pytest.importorskip("pyarrow")
    frame = getattr(arrow, kind).from_pydict({"value": list(range(rows))})
    assert dataframes.StandardFrame(frame).row_count == rows


@pytest.mark.parametrize("lazy", [False, True])
@pytest.mark.parametrize("rows", [0, 2, 10])
def test_standard_frame_head_limits_without_collecting(lazy: bool, rows: int) -> None:
    original = pl.DataFrame({"value": [1, 2, 3]})
    frame = original.lazy() if lazy else original
    wrapped = dataframes.StandardFrame(frame)

    limited = wrapped.head(rows)

    assert limited.evaluation == wrapped.evaluation
    assert limited.class_name == wrapped.class_name
    collected = limited.collect().to_engineframe()
    assert isinstance(collected, pl.DataFrame)
    assert collected.to_dicts() == original.head(rows).to_dicts()
    assert wrapped.frame is frame


@pytest.mark.parametrize("kind", ["Table", "RecordBatch"])
@pytest.mark.parametrize("rows", [0, 2, 10])
def test_standard_frame_head_preserves_arrow_type(kind: str, rows: int) -> None:
    arrow = pytest.importorskip("pyarrow")
    frame = getattr(arrow, kind).from_pydict({"value": [1, 2, 3]})
    wrapped = dataframes.StandardFrame(frame)

    limited = wrapped.head(rows)

    assert limited.class_name == wrapped.class_name
    assert type(limited.frame) is type(frame)
    assert limited.frame.to_pylist() == frame.slice(0, rows).to_pylist()
    assert wrapped.frame is frame


@pytest.mark.parametrize("rows", [-1, True, 1.5])
def test_standard_frame_head_rejects_invalid_row_count(rows: int) -> None:
    with pytest.raises(ValueError, match="nonnegative integer"):
        dataframes.StandardFrame(pl.DataFrame({"value": [1]})).head(rows)


@pytest.mark.parametrize(
    ("left_lazy", "right_lazy"), [(False, False), (False, True), (True, False), (True, True)]
)
def test_standard_frame_converts_pairs_with_matching_evaluation(
    left_lazy: bool, right_lazy: bool
) -> None:
    original_left = pl.DataFrame({"value": [1]})
    original_right = pl.DataFrame({"value": [2]})
    left = original_left.lazy() if left_lazy else original_left
    right = original_right.lazy() if right_lazy else original_right
    left_wrapper = dataframes.StandardFrame(left)
    right_wrapper = dataframes.StandardFrame(right)

    left_frame, right_frame = left_wrapper.to_engineframe_pair(right_wrapper)

    if left_lazy or right_lazy:
        assert isinstance(left_frame, pl.LazyFrame)
        assert isinstance(right_frame, pl.LazyFrame)
        assert left_frame.collect().equals(original_left)
        assert right_frame.collect().equals(original_right)
    else:
        assert left_frame is left
        assert right_frame is right
    assert left_wrapper.frame is left
    assert right_wrapper.frame is right


@pytest.mark.parametrize("kind", ["Table", "RecordBatch"])
def test_standard_frame_preserves_arrow_until_engine_conversion(kind: str) -> None:
    arrow = pytest.importorskip("pyarrow")
    frame = getattr(arrow, kind).from_pydict({"value": [1, 2]})
    wrapped = dataframes.StandardFrame(frame)
    assert wrapped.class_name == f"pyarrow.{kind}"
    assert wrapped.evaluation == "eager"
    assert wrapped.collect().frame is frame
    assert wrapped.to_engineframe().to_dicts() == [{"value": 1}, {"value": 2}]
    assert wrapped.frame is frame


def test_standard_frame_uses_configured_classification() -> None:
    classes = dataframe_classes.DataFrameClasses(
        eager=[f"{__name__}.ExtraEagerFrame"], lazy=[f"{__name__}.ExtraLazyFrame"]
    )
    eager = ExtraEagerFrame()
    lazy = ExtraLazyFrame()
    wrapped_eager = dataframes.StandardFrame(eager, classes=classes)
    wrapped_lazy = dataframes.StandardFrame(lazy, classes=classes)
    assert wrapped_eager.evaluation == "eager"
    assert wrapped_eager.class_name == f"{__name__}.ExtraEagerFrame"
    assert wrapped_eager.collect().frame is eager
    assert wrapped_lazy.evaluation == "lazy"
    assert wrapped_lazy.class_name == f"{__name__}.ExtraLazyFrame"
    assert wrapped_lazy.frame is lazy
    assert wrapped_lazy.row_count is None
    with pytest.raises(TypeError, match="Row count is not supported"):
        _ = wrapped_eager.row_count
    with pytest.raises(TypeError, match="Collection is not supported"):
        wrapped_lazy.collect()
    with pytest.raises(TypeError, match="Conversion is not supported"):
        wrapped_eager.to_engineframe()
    with pytest.raises(TypeError, match="Limiting rows is not supported"):
        wrapped_eager.head(1)


def test_standard_frame_reports_unknown_and_conflicting_classes() -> None:
    with pytest.raises(TypeError, match="Unsupported dataframe type"):
        dataframes.StandardFrame(object())
    arrow = pytest.importorskip("pyarrow")
    frame = arrow.table({"value": [1]})
    classes = dataframe_classes.DataFrameClasses(lazy=["pyarrow.Table"])
    with pytest.raises(ValueError, match="conflicting evaluation modes"):
        dataframes.StandardFrame(frame, classes=classes)


def test_polars_works_without_pyarrow_and_configured_arrow_reports_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delitem(sys.modules, "pyarrow", raising=False)
    original_import = importlib.import_module

    def import_module(name: str, package: str | None = None) -> object:
        if name == "pyarrow":
            raise ModuleNotFoundError("No module named 'pyarrow'")
        return original_import(name, package)

    monkeypatch.setattr(importlib, "import_module", import_module)
    frame = pl.DataFrame({"value": [1]})
    adapter = backend.PolarsBackend()
    assert adapter.is_frame(frame)
    assert adapter.to_frame(frame) is frame
    assert "pyarrow" not in sys.modules
    with pytest.raises(ValueError, match="Cannot import dataframe class 'pyarrow.Table'"):
        dataframe_classes.DataFrameClasses(eager=["pyarrow.Table"]).resolve()


@pytest.mark.parametrize("lazy", [False, True])
def test_backend_value_queries(lazy: bool) -> None:
    adapter = backend.PolarsBackend()
    frame = pl.DataFrame({"key": ["A"]})
    value = frame.lazy() if lazy else frame

    assert adapter.row_count(value) == 1
    assert not adapter.is_duplicated(value)
    assert adapter.same_keys(value, value, ["key"])
    assert adapter.same_data(value, value, ["key"])


def test_backend_reports_supported_feature_types() -> None:
    with pytest.raises(ValueError) as error:
        backend.PolarsBackend().validate_types(pl.DataFrame({"value": [1]}), {"value": "floatti"})

    assert str(error.value) == (
        "Unsupported feature type for value: floatti. "
        f"Supported types: {', '.join(feature_types.FEATURE_TYPES)}"
    )


@pytest.mark.parametrize("lazy", [False, True])
def test_backend_same_data_preserves_row_order_and_values(lazy: bool) -> None:
    adapter = backend.PolarsBackend()
    original = pl.DataFrame({"key": ["A", "B"], "value": [1, 2]})
    reordered = original.reverse()
    if lazy:
        original, reordered = original.lazy(), reordered.lazy()

    assert not adapter.same_data(original, reordered, ["key", "value"])


@pytest.mark.parametrize("lazy", [False, True])
def test_backend_snapshot_preserves_dataframe_interface(lazy: bool) -> None:
    adapter = backend.PolarsBackend()
    frame = pl.DataFrame({"value": [1, 2]})
    snapshot = adapter.snapshot(frame.lazy() if lazy else frame)

    if lazy:
        assert isinstance(snapshot, pl.LazyFrame)
        assert snapshot.collect().equals(frame)
    else:
        assert isinstance(snapshot, pl.DataFrame)
        frame.replace_column(0, pl.Series("value", [3, 4]))
        assert snapshot["value"].to_list() == [1, 2]
