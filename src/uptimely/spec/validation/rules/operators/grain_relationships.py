"""Checks for inferred source-to-target grain relationships."""

import logging

from uptimely.spec import model as spec_model
from uptimely.spec.validation import errors

logger = logging.getLogger(__name__)

EXPAND_INPUT_ERROR = (
    "Expand operator must reference a declared feature from a lower-dimensional foreign profile"
)


def has_dataframe_grain_relationship(
    spec: spec_model.Spec, key: spec_model.OperatorKey, relationship: str
) -> bool:
    """Return whether a dataframe argument has the selected source-to-target grain relation."""
    operator = spec.operators_by_key[key]
    relationships = operator.grain_relationships(spec, key)
    return any(
        relationships.get(source) == relationship
        for source in spec.dataframe_argument_profiles[key]
    )


def _is_collapse_compute(
    spec: spec_model.Spec,
    key: spec_model.OperatorKey,
    function: spec_model.FunctionTemplate | None,
) -> bool:
    """Return whether a dataframe compute consumes a finer-grain source."""
    return (
        function is not None
        and function.returns == "dataframe"
        and bool(spec.dataframe_argument_profiles[key])
        and has_dataframe_grain_relationship(spec, key, "collapse")
    )


def validate_source_feature(spec: spec_model.Spec) -> None:
    """Require collapse to reference a source feature."""
    logger.debug("Check collapse operator reference source features")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if _is_collapse_compute(spec, key, function) and not (spec.input_candidates[key]):
            raise ValueError(f"Collapse {operator.id} must reference a source feature")


def validate_feature_owner(spec: spec_model.Spec) -> None:
    """Require a collapse source feature to have exactly one owner."""
    logger.debug("Check collapse source features have exactly one owner")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if not _is_collapse_compute(spec, key, function):
            continue
        for feature, owners in spec.input_candidates[key]:
            if not owners:
                raise ValueError(
                    f"Collapse {operator.id} references unknown input feature: {feature}"
                )
            if len(owners) != 1:
                raise ValueError(f"Collapse {operator.id} has ambiguous input feature: {feature}")


def validate_source_count(spec: spec_model.Spec) -> None:
    """Require all collapse source features to belong to one profile."""
    logger.debug("Check collapse source features belong to one profile")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if not _is_collapse_compute(spec, key, function):
            continue
        source_ids = {owners[0] for _, owners in spec.input_candidates[key] if len(owners) == 1}
        if len(source_ids) != 1:
            raise ValueError(
                f"Collapse {operator.id} input features must belong to one "
                "profile; use expand to combine inputs from different profiles"
            )


def validate_source_target(spec: spec_model.Spec) -> None:
    """Reject the target profile as a collapse source."""
    logger.debug("Check collapse sources differ from their target profiles")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        source = spec.input_sources[key]
        if _is_collapse_compute(spec, key, function) and source == key[0]:
            raise ValueError(f"Collapse {operator.id} cannot use its target profile as source")


def validate_grouping_dimensions(spec: spec_model.Spec) -> None:
    """Require target grouping keys and dimensions to exist in the collapse source."""
    logger.debug("Check collapse grouping dimensions exist in the source")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if not _is_collapse_compute(spec, key, function):
            continue
        source = spec.input_sources[key]
        if source is None:
            continue
        target_profile = spec.profiles_by_key[key[0]]
        dataset_identifiers = set(spec.identifiers_by_profile[key[0]])
        target_dimensions = {reference.dimension for reference in target_profile.grain}
        source_keys = spec.local_features[source]
        source_dimensions = spec.dimensions_by_profile[source]
        if not dataset_identifiers <= source_keys or not target_dimensions <= source_dimensions:
            raise ValueError(f"Collapse {operator.id} grouping keys must exist in source {source}")


def validate_source_features(spec: spec_model.Spec) -> None:
    """Require collapse input features to belong to its source."""
    logger.debug("Check collapse input features belong to the source profile")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if not _is_collapse_compute(spec, key, function):
            continue
        source = spec.input_sources[key]
        if source is not None:
            unknown = sorted(set(operator.input_features) - spec.local_features[source])
            if unknown:
                raise ValueError(
                    f"Collapse {operator.id} references features outside source "
                    f"{source}: " + ", ".join(unknown)
                )


def validate_source_dimensions(spec: spec_model.Spec) -> None:
    """Require structural dimension references to belong to the source."""
    logger.debug("Check collapse dimension references belong to the source profile")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if not _is_collapse_compute(spec, key, function):
            continue
        source = spec.input_sources[key]
        referenced = set(operator.dimensions_references)
        unknown = sorted(
            (referenced & spec.dimensions.keys())
            - (spec.dimensions_by_profile[source] if source is not None else frozenset())
        )
        if unknown:
            raise ValueError(
                f"Collapse {operator.id} references unknown source dimensions: {', '.join(unknown)}"
            )


def validate_collapse_output(spec: spec_model.Spec) -> None:
    """Require collapse to produce a non-dimension feature."""
    logger.debug("Check collapse operator produce non-dimension features")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if (
            function is not None
            and function.returns == "dataframe"
            and has_dataframe_grain_relationship(spec, key, "collapse")
            and not (set(operator.output_features) - set(spec.identifiers_by_profile[key[0]]))
        ):
            raise ValueError(f"Collapse operator {key[1]} must produce a non-dimension feature")


def validate_dimension_change(spec: spec_model.Spec) -> None:
    """Reject dataframe sources with unresolved or unrelated target grains."""
    logger.debug("Check dataframe source and target grain relationships")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if function is None or function.returns != "dataframe":
            continue
        relationships = operator.grain_relationships(spec, key)
        for source_key in spec.dataframe_argument_profiles[key]:
            relationship = relationships.get(source_key)
            if relationship in {"same", "expand", "collapse"}:
                continue
            raise errors.SpecError(
                f"Operator {key[1]} source profile {source_key} has an "
                f"{relationship or 'unresolved'} grain relationship to target {key[0]}",
                code="invalid_mapping_dimensions",
                path=(*spec.operator_paths[key], "compute", "args"),
            )


def validate_dimension_expansion_input(spec: spec_model.Spec) -> None:
    """Require dimensional expansion to use a feature from a lower-dimensional source."""
    logger.debug("Check dimensional expansion inputs come from lower-dimensional sources")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if function is None or function.returns != "dataframe":
            continue
        relationships = operator.grain_relationships(spec, key)
        lower = {
            source
            for source in spec.dataframe_argument_profiles[key]
            if relationships.get(source) == "expand"
        }
        if not lower:
            continue
        if not any(
            owner in lower
            for feature in operator.input_features
            for owner in spec.feature_owners.get(feature, [])
        ):
            raise errors.SpecError(
                EXPAND_INPUT_ERROR,
                code="invalid_mapping_feature_inputs",
                path=(*spec.operator_paths[key], "interface", "inputs"),
            )
