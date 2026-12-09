"""Construct test bundles and engines from hand-authored plans."""

import copy
import pathlib
import typing

from uptimely import application as application_module
from uptimely import engine as engine_module
from uptimely import plan as execution_plan
from uptimely import spec
from uptimely.codebase import packaging
from uptimely.spec import model as spec_model


def _return_contract_from_invocation(
    invocation: execution_plan.Invocation,
) -> typing.Literal["dataframe", "none", "any"]:
    """Derive a minimal function return contract from portable invocation metadata."""
    if invocation.semantics.result != "none":
        return "dataframe"
    return "none" if invocation.semantics.is_sink else "any"


class BundleFactory(typing.Protocol):
    """Create synthetic bundles in test-owned temporary directories."""

    def __call__(
        self,
        execution_plan: execution_plan.ExecutionPlan,
        project_root: pathlib.Path | None = None,
        spec_definition: spec.Spec | None = None,
    ) -> application_module.BuildBundle: ...


class EngineFactory(typing.Protocol):
    """Create engines backed by test-owned synthetic bundles."""

    def __call__(
        self,
        execution_plan: execution_plan.ExecutionPlan,
        parameters: dict[str, object] | None = None,
        project_root: pathlib.Path | None = None,
        spec_definition: spec.Spec | None = None,
        paths: dict[str, str] | None = None,
    ) -> engine_module.Engine: ...


def spec_for_plan(execution_plan: execution_plan.ExecutionPlan) -> spec_model.Spec:
    """Create a minimal runtime spec for tests using hand-authored plans."""
    dimensions: dict[str, typing.Any] = {}
    profiles: dict[str, typing.Any] = {}
    functions: dict[str, typing.Any] = {}

    for invocation in execution_plan.invocations:
        if invocation.semantics.profile_id is None:
            continue
        profile = profiles.setdefault(invocation.semantics.profile_id, {"grain": []})
        if not profile.get("grain") and invocation.semantics.target_identifiers:
            profile["grain"] = []
            for key in invocation.semantics.target_identifiers:
                dimension_id = key
                resolution_id = key
                dimensions.setdefault(
                    dimension_id,
                    {
                        "resolutions": {
                            resolution_id: {
                                "key": key,
                                "type": invocation.semantics.column_types.get(key, "string"),
                            }
                        }
                    },
                )
                profile["grain"].append({"dimension": dimension_id, "resolution": resolution_id})
        function = functions.setdefault(invocation.semantics.function_id, {})
        function.setdefault(
            "returns",
            _return_contract_from_invocation(invocation),
        )
        entrypoint = (
            "uptimely.library.merge.polars:merge_by_grain"
            if invocation.semantics.role == "merge"
            else "test:read"
            if invocation.semantics.function_id == "load"
            else "test:write"
            if invocation.semantics.function_id == "save"
            else f"test:{invocation.semantics.function_id}"
        )
        function.setdefault("entrypoint", entrypoint)
        function.setdefault(
            "args",
            {
                name: {"type": argument_type}
                for name, argument_type in invocation.semantics.argument_types.items()
            },
        )
        profile.setdefault("name", invocation.semantics.profile_id)
        features = profile.setdefault("features", {})
        for feature in invocation.semantics.output_features:
            features.setdefault(
                feature,
                {"type": invocation.semantics.column_types.get(feature)},
            )
        profile.setdefault("operators", {}).setdefault(
            invocation.semantics.operator_id,
            {
                "role": ("publish" if invocation.semantics.is_sink else "assembly"),
                "compute": {"function": invocation.semantics.function_id},
                "interface": {
                    "inputs": [f"$features.{name}" for name in invocation.semantics.input_features],
                    "outputs": [
                        f"$features.{name}" for name in invocation.semantics.output_features
                    ],
                },
            },
        )

    return spec_model.Spec.model_validate(
        {
            "dimensions": dimensions,
            "functions": functions,
            "profiles": profiles,
        }
    )


def bundle_for_plan(
    execution_plan: execution_plan.ExecutionPlan,
    project_root: pathlib.Path | None = None,
    spec_definition: spec.Spec | None = None,
    *,
    build_root: pathlib.Path,
) -> application_module.BuildBundle:
    """Wrap a plan in a test bundle for engine execution."""
    root = (project_root or build_root.parent).resolve()
    build_root.mkdir(parents=True)
    bundle_spec = spec_definition or spec_for_plan(execution_plan)
    if spec_definition is None:
        execution_plan = copy.replace(
            execution_plan,
            invocations=[
                copy.replace(
                    invocation,
                    semantics=copy.replace(
                        invocation.semantics,
                        target_identifiers=(
                            invocation.semantics.target_identifiers
                            or bundle_spec.identifiers_by_profile[invocation.semantics.profile_id]
                        ),
                        column_types={
                            **{
                                key: feature.type
                                for key, feature in bundle_spec.profiles[
                                    invocation.semantics.profile_id
                                ].features.items()
                                if feature.type is not None
                            },
                            **bundle_spec.identifier_types_by_profile[
                                invocation.semantics.profile_id
                            ],
                            **invocation.semantics.column_types,
                        },
                        argument_types={
                            **{
                                key: argument.type
                                for key, argument in bundle_spec.functions[
                                    invocation.semantics.function_id
                                ].args.items()
                            },
                            **invocation.semantics.argument_types,
                        },
                    ),
                )
                for invocation in execution_plan.invocations
            ],
        )
    spec.write_document(bundle_spec, build_root / "spec.json")
    return application_module.BuildBundle(
        project_root=root,
        root=build_root,
        manifest=application_module.BuildManifest(
            build_version=application_module.BUILD_VERSION,
            uptimely_version="test",
            artifacts=application_module.BuildArtifactPaths(
                spec="spec.json",
                execution_plan="execution_plan.json",
                inspection="inspection.json",
                code=packaging.CodeArtifacts(language="python"),
            ),
        ),
        spec_path=build_root / "spec.json",
        spec_definition=bundle_spec,
        execution_plan_path=build_root / "execution_plan.json",
        execution_plan=execution_plan,
    )
