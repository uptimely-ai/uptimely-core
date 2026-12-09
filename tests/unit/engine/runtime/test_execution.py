import pathlib
from collections import abc

import polars as pl
import pytest
from support import execution as execution_support

from uptimely import compiler, engine, plan, run, spec
from uptimely.codebase.python import entrypoint as entrypoint_module
from uptimely.engine.runtime import execution
from uptimely.engine.runtime import state as state_module
from uptimely.library.merge import polars as merge_module
from uptimely.spec import model as spec_model

SPEC_PATH = pathlib.Path(__file__).parents[3] / "fixtures/spec/observation_totals.json"


def _plan(payload: dict) -> plan.ExecutionPlan:
    for invocation in payload["invocations"]:
        result = invocation["returns"]
        is_fragment = result is not None and result.startswith("$fragments.")
        invocation["semantics"] = {
            "role": "merge" if invocation["id"] == "merge" else "compute",
            "result": "fragment" if is_fragment else "target" if result else "none",
            "function_id": invocation["id"],
            "operator_id": invocation["id"],
            "profile_id": "pump",
            **({"fragment_dimensions": "target"} if is_fragment else {}),
            **(
                {"target_identifiers": ["pump"], "fragment_keys": ["pump", "series"]}
                if invocation["id"] == "merge"
                else {}
            ),
        }
    return plan.from_dict(payload)


def _spec(**locations: str) -> spec.Spec:
    return spec.Spec(
        functions={
            name: spec_model.FunctionTemplate(id=name, returns="any", entrypoint=location)
            for name, location in locations.items()
        }
    )


def _patch_entrypoints(
    monkeypatch: pytest.MonkeyPatch, functions: dict[str, abc.Callable[..., object]]
) -> None:
    class TestEntrypoint:
        def __init__(self, location: str) -> None:
            self.location = location

        def load(self) -> abc.Callable[..., object]:
            return functions[self.location]

    monkeypatch.setattr(entrypoint_module, "Entrypoint", TestEntrypoint)


def test_runs_explicit_calls_in_stage_order_with_nested_references(
    monkeypatch: pytest.MonkeyPatch,
    bundle_for_plan: execution_support.BundleFactory,
    tmp_path: pathlib.Path,
) -> None:
    calls: list[str] = []
    raw = pl.DataFrame({"id": [1], "feature": [2], "extra": [3]})

    def read(path: str, label: str) -> pl.DataFrame:
        calls.append("read")
        assert path == str(tmp_path / "input.csv")
        assert label == "literal"
        return raw

    def none() -> None:
        calls.append("none")
        return

    def compute(data: dict[str, object]) -> pl.DataFrame:
        calls.append("compute")
        assert data == {
            "frames": [raw, None],
            "parameter": 7,
            "absolute": str(tmp_path / "absolute.csv"),
        }
        return raw.with_columns((pl.col("feature") * 2).alias("output"))

    def write(dataset: pl.DataFrame) -> None:
        calls.append("write")
        assert dataset.columns == ["id", "feature", "extra", "output"]

    _patch_entrypoints(
        monkeypatch,
        {"test:read": read, "test:none": none, "test:compute": compute, "test:write": write},
    )
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {
                    "id": "write",
                    "arguments": {"dataset": "$dataset.pump.merge"},
                    "returns": None,
                },
                {
                    "id": "compute",
                    "arguments": {
                        "data": {
                            "frames": ["$fragments.pump.read", "$datasets.pump.none"],
                            "parameter": "$params.limit",
                            "absolute": "$paths.absolute",
                        }
                    },
                    "returns": "$dataset.pump.merge",
                },
                {
                    "id": "none",
                    "arguments": {},
                    "returns": "$datasets.pump.none",
                },
                {
                    "id": "read",
                    "arguments": {"path": "$paths.input", "label": "literal"},
                    "returns": "$fragments.pump.read",
                },
            ],
            "stages": [["read", "none"], ["compute", "write"]],
            "datasets": {"pump": "$dataset.pump.merge", "also_pump": "$dataset.pump.merge"},
        }
    )
    instance = engine.Engine(
        bundle_for_plan(
            saved,
            project_root=tmp_path,
            spec_definition=_spec(
                read="test:read", none="test:none", compute="test:compute", write="test:write"
            ),
        ),
        parameters={"limit": 7},
        paths={"input": "input.csv", "absolute": str(tmp_path / "absolute.csv")},
    )

    result = instance.run()

    assert calls == ["read", "none", "compute", "write"]
    assert not result.failures
    assert result.calculated_outputs is None
    assert all(status == "succeeded" for status in result.invocation_statuses.values())
    assert result.datasets["pump"] is result.datasets["also_pump"]
    assert result.datasets["pump"].to_dicts() == [{"id": 1, "feature": 2, "extra": 3, "output": 4}]


def test_merge_receives_explicit_relation_keys(
    monkeypatch: pytest.MonkeyPatch,
    bundle_for_plan: execution_support.BundleFactory,
) -> None:
    target = pl.DataFrame({"pump": ["p1", "p2"], "series": ["s1", "s2"]})
    fragment = pl.DataFrame({"series": ["s1", "s2"], "capacity": [10, 20]})
    _patch_entrypoints(
        monkeypatch,
        {
            "test:target": lambda: target,
            "test:fragment": lambda: fragment,
            "uptimely.library.merge.polars:merge_by_grain": merge_module.merge_by_grain,
        },
    )
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {
                    "id": "target",
                    "arguments": {},
                    "returns": "$datasets.pump.target",
                },
                {
                    "id": "fragment",
                    "arguments": {},
                    "returns": "$fragments.pump.capacity",
                },
                {
                    "id": "merge",
                    "arguments": {
                        "dataset": "$datasets.pump.target",
                        "fragment": "$fragments.pump.capacity",
                        "dataset_identifiers": ["pump"],
                    },
                    "returns": "$dataset.pump.capacity",
                },
            ],
            "stages": [["target", "fragment", "merge"]],
            "datasets": {"pump": "$dataset.pump.capacity"},
        }
    )

    result = engine.Engine(
        bundle_for_plan(
            saved,
            spec_definition=_spec(
                target="test:target",
                fragment="test:fragment",
                merge="uptimely.library.merge.polars:merge_by_grain",
            ),
        )
    ).run()

    assert not result.failures
    frame = result.datasets["pump"]
    assert isinstance(frame, pl.DataFrame)
    assert frame.to_dicts() == [
        {"pump": "p1", "series": "s1", "capacity": 10},
        {"pump": "p2", "series": "s2", "capacity": 20},
    ]


def test_loads_real_entrypoints_and_records_dataframe_preview(
    bundle_for_plan: execution_support.BundleFactory,
) -> None:
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {
                    "id": "read",
                    "arguments": {},
                    "returns": "$datasets.pump.read",
                },
                {
                    "id": "calculate",
                    "arguments": {
                        "dataset": "$datasets.pump.read",
                        "left_feature": "input_1",
                        "right_feature": "input_2",
                        "output": "total",
                    },
                    "returns": "$datasets.pump.total",
                },
            ],
            "stages": [["read"], ["calculate"]],
            "datasets": {"pump": "$datasets.pump.total"},
        }
    )

    result = engine.Engine(
        bundle_for_plan(
            saved,
            spec_definition=_spec(
                read="support.functions:read_observation_totals",
                calculate="support.functions:sum_observation_features",
            ),
        )
    ).run()

    assert not result.failures
    preview = result.preview_frames["pump"]
    assert isinstance(preview, pl.DataFrame)
    assert preview["total"].to_list() == [3, 7]


def test_executes_serialized_compiled_plan_without_inspection(
    bundle_for_plan: execution_support.BundleFactory,
) -> None:
    definition = spec.load_spec(SPEC_PATH)
    compiled = compiler.Compiler().compile(definition)
    saved = plan.from_dict(plan.to_dict(compiled))
    bundle = bundle_for_plan(saved, spec_definition=definition)
    assert bundle.inspection is None

    result = engine.Engine(bundle).run()

    assert not result.failures
    assert all(status == "succeeded" for status in result.invocation_statuses.values())
    assert result.preview_frames["observations"].to_dicts() == [
        {"id": 1, "input_1": 1, "input_2": 2, "total": 3},
        {"id": 2, "input_1": 3, "input_2": 4, "total": 7},
    ]


@pytest.mark.parametrize(
    ("function_id", "location", "message"),
    [
        (
            "read_observations",
            "uptimely_test_missing_implementation:read",
            "Could not resolve callable uptimely_test_missing_implementation:read",
        ),
        (
            "sum_features",
            "support.functions:read_observation_totals",
            "unexpected keyword argument",
        ),
    ],
)
def test_compiled_plan_reports_implementation_failures_without_inspection(
    bundle_for_plan: execution_support.BundleFactory,
    function_id: str,
    location: str,
    message: str,
) -> None:
    definition = spec.load_spec(SPEC_PATH)
    definition.functions[function_id].entrypoint = location
    saved = plan.from_dict(plan.to_dict(compiler.Compiler().compile(definition)))
    bundle = bundle_for_plan(saved, spec_definition=definition)
    assert bundle.inspection is None
    failing = next(
        invocation
        for invocation in saved.execution_invocations
        if invocation.semantics.function_id == function_id
    )

    result = engine.Engine(bundle).run()

    assert message in result.failures[failing.id]
    ordered = list(saved.execution_invocations)
    failing_index = next(i for i, invocation in enumerate(ordered) if invocation.id == failing.id)
    assert [result.invocation_statuses[item.id] for item in ordered] == (
        ["succeeded"] * failing_index
        + ["failed"]
        + ["skipped"] * (len(ordered) - failing_index - 1)
    )
    manifest = run.RunStore(bundle.project_root).read_manifest()
    assert manifest.status == "failed"
    assert manifest.invocations[failing.id].error == result.failures[failing.id]


def test_failure_stops_execution_and_preserves_completed_aliases(
    monkeypatch: pytest.MonkeyPatch,
    bundle_for_plan: execution_support.BundleFactory,
) -> None:
    calls: list[str] = []

    def fail(value: object) -> object:
        calls.append("fail")
        raise ValueError("broken call")

    def after() -> None:
        calls.append("after")

    _patch_entrypoints(
        monkeypatch, {"test:read": lambda: 5, "test:fail": fail, "test:after": after}
    )
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {
                    "id": "read",
                    "arguments": {},
                    "returns": "$datasets.pump.read",
                },
                {
                    "id": "fail",
                    "arguments": {"value": "$datasets.pump.read"},
                    "returns": "$dataset.pump.fail",
                },
                {
                    "id": "after",
                    "arguments": {},
                    "returns": None,
                },
            ],
            "stages": [["read", "fail", "after"]],
            "datasets": {"complete": "$datasets.pump.read", "incomplete": "$dataset.pump.fail"},
        }
    )

    result = engine.Engine(
        bundle_for_plan(
            saved, spec_definition=_spec(read="test:read", fail="test:fail", after="test:after")
        )
    ).run()

    assert calls == ["fail"]
    assert result.datasets == {"complete": 5}
    assert result.invocation_statuses == {"read": "succeeded", "fail": "failed", "after": "skipped"}
    assert result.failures == {"fail": "broken call"}
    assert "complete" in result.preview_failures


@pytest.mark.parametrize("location", [None, "", "invalid-entrypoint", "missing_module:read"])
def test_implementation_errors_are_reported_on_the_invocation(
    monkeypatch: pytest.MonkeyPatch,
    bundle_for_plan: execution_support.BundleFactory,
    location: str | None,
) -> None:
    calls: list[str] = []
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {"id": "read", "arguments": {}, "returns": "$datasets.pump.read"},
                {"id": "fail", "arguments": {}, "returns": None},
                {"id": "after", "arguments": {}, "returns": None},
            ],
            "stages": [["read", "fail", "after"]],
            "datasets": {"pump": "$datasets.pump.read"},
        }
    )
    definition = _spec(
        read="support.functions:read_observation_totals",
        fail=location or "",
        after="support.functions:read_observation_totals",
    )
    if location is None:
        del definition.functions.root["fail"]
    original = entrypoint_module.Entrypoint.load

    def load(implementation: entrypoint_module.Entrypoint) -> abc.Callable[..., object]:
        calls.append(implementation.function.name)
        return original(implementation)

    monkeypatch.setattr(entrypoint_module.Entrypoint, "load", load)
    result = engine.Engine(bundle_for_plan(saved, spec_definition=definition)).run()

    assert result.invocation_statuses == {
        "read": "succeeded",
        "fail": "failed",
        "after": "skipped",
    }
    assert result.datasets["pump"] is not None
    assert result.failures["fail"]
    assert calls == ["read_observation_totals"] + (
        ["read"] if location is not None and location.startswith("missing_") else []
    )


def test_executor_reuses_entrypoint_for_distinct_functions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {"id": "first", "arguments": {}, "returns": None},
                {"id": "second", "arguments": {}, "returns": None},
            ],
            "stages": [["first", "second"]],
            "datasets": {},
        }
    )
    constructed: list[str] = []

    class TestEntrypoint:
        def __init__(self, location: str) -> None:
            constructed.append(location)

        def load(self) -> abc.Callable[..., object]:
            return lambda: 42

    monkeypatch.setattr(entrypoint_module, "Entrypoint", TestEntrypoint)
    executor = execution.InvocationExecutor(_spec(first="test:shared", second="test:shared"))

    assert [executor.execute(invocation, {}) for invocation in saved.invocations] == [42, 42]
    assert constructed == ["test:shared"]


@pytest.mark.parametrize(
    ("argument", "error"),
    [
        ("$params.missing", "Unresolved parameter: missing"),
        ("$paths.missing", "Unresolved path: missing"),
    ],
)
def test_missing_resources_fail_before_call(
    monkeypatch: pytest.MonkeyPatch,
    bundle_for_plan: execution_support.BundleFactory,
    argument: str,
    error: str,
) -> None:
    calls: list[object] = []
    _patch_entrypoints(monkeypatch, {"test:call": lambda value: calls.append(value)})
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [
                {
                    "id": "call",
                    "arguments": {"value": argument},
                    "returns": None,
                }
            ],
            "stages": [["call"]],
            "datasets": {},
        }
    )

    result = engine.Engine(bundle_for_plan(saved, spec_definition=_spec(call="test:call"))).run()

    assert calls == []
    assert result.failures == {"call": error}


def test_state_distinguishes_none_from_missing_and_prevents_overwrite() -> None:
    state = state_module.RuntimeState()
    state.store("$datasets.pump.read", None)
    assert state.resolve("$datasets.pump.read") is None
    with pytest.raises(ValueError, match="Return is unavailable"):
        state.resolve("$datasets.pump.missing")
    with pytest.raises(ValueError, match="assigned more than once"):
        state.store("$datasets.pump.read", 1)


def test_targeted_execution_fails_before_execution(
    bundle_for_plan: execution_support.BundleFactory,
) -> None:
    saved = _plan(
        {
            "plan_version": plan.PLAN_VERSION,
            "invocations": [],
            "stages": [],
            "datasets": {},
        }
    )
    instance = engine.Engine(bundle_for_plan(saved, spec_definition=spec.Spec()))

    with pytest.raises(NotImplementedError, match="Targeted"):
        instance.run(operator=("pump", "read"))
