"""Engine-level configuration validation."""

from support import execution as execution_support

from uptimely import plan as execution_plan


def test_engine_uses_matching_backend(
    engine_for_plan: execution_support.EngineFactory,
) -> None:
    plan = execution_plan.ExecutionPlan(
        plan_version=execution_plan.PLAN_VERSION,
        invocations=[],
        stages=[],
        datasets={},
    )
    engine = engine_for_plan(plan)

    assert engine.plan == plan
    assert engine.backend.name == "polars"
