"""Atomic operator input, reference, and source scope checks."""

import logging

from uptimely.spec import model as spec_model
from uptimely.spec import selectors
from uptimely.spec.validation import errors

logger = logging.getLogger(__name__)


def validate_feature_only_interfaces(spec: spec_model.Spec) -> None:
    """Keep identifier and relation columns outside feature dependency interfaces."""
    logger.debug("Check operator interfaces contain features, not identifiers or relations")
    for key, operator in spec.operator_items:
        for field in ("inputs", "outputs"):
            for index, reference in enumerate(getattr(operator.interface, field)):
                column = reference.removeprefix(selectors.FEATURE_PREFIX)
                keys = spec.key_ids if field == "inputs" else spec.key_ids_by_profile[key[0]]
                if column in keys:
                    raise errors.SpecError(
                        f"Operator {operator.id} interface {field} must contain only features; "
                        f"{column} is an identifier or relation declared by profile schema",
                        code="interface_key_reference",
                        path=(*spec.declaration_paths[key], "interface", field, index),
                    )


def validate_input_feature(spec: spec_model.Spec) -> None:
    """Require an explicit input feature to be declared."""
    logger.debug("Check operator input feature declarations")
    feature_names = spec.feature_owners.keys()
    for operator in spec.operators:
        for feature in operator.input_features:
            if feature not in feature_names:
                raise ValueError(
                    f"Operator {operator.id} references unknown input feature: {feature}"
                )


def validate_input_scope(spec: spec_model.Spec) -> None:
    """Require target-scoped function inputs to belong to the target profile."""
    logger.debug("Check target-scoped input features belong to the target profile")
    for key, operator in spec.operator_items:
        function = spec.functions.root.get(operator.compute.function)
        if (
            function is None
            or function.returns != "dataframe"
            or key[0] not in spec.dataframe_argument_profiles[key]
        ):
            continue
        for feature in operator.input_features:
            if feature not in spec.local_features[key[0]]:
                raise ValueError(
                    f"Operator {operator.id} cannot read feature {feature} from another profile"
                )


def validate_feature_reference(spec: spec_model.Spec) -> None:
    """Require a structural feature reference to be declared."""
    logger.debug("Check spec operator feature selectors name declared features or current")
    feature_names = spec.feature_owners.keys()
    dimension_keys = {
        resolution.key
        for dimension in spec.dimensions.values()
        for resolution in dimension.resolutions.values()
    }
    for key, operator in spec.operator_items:
        for feature, path in operator.compute.references_by_prefix[selectors.FEATURE_PREFIX]:
            logger.debug(
                "Check feature selector %s for spec operator %s in target profile %s",
                "current feature (@)" if feature == selectors.CURRENT_ID else feature,
                operator.id,
                key[0],
            )
            if feature != selectors.CURRENT_ID and feature not in feature_names:
                if feature in dimension_keys:
                    raise errors.SpecError(
                        f"Operator {operator.id} references dimension key {feature!r} as a "
                        "feature. Use a dimension resolution key selector instead",
                        code="dimension_key_feature_selector",
                        path=(*spec.declaration_paths[key], "compute", "args", *path),
                    )
                raise ValueError(f"Operator {operator.id} references unknown feature: {feature}")


def validate_profile_reference(spec: spec_model.Spec) -> None:
    """Require a structural profile reference to be declared."""
    logger.debug("Check spec operator profile references name declared profiles or current")
    for (target_profile_id, _), operator in spec.operator_items:
        for profile_id in operator.profile_references:
            logger.debug(
                "Check referenced profile %s for spec operator %s in target profile %s",
                "current target profile (@)" if profile_id == selectors.CURRENT_ID else profile_id,
                operator.id,
                target_profile_id,
            )
            if profile_id != selectors.CURRENT_ID and profile_id not in spec.profiles:
                raise ValueError(f"Operator {operator.id} references unknown profile: {profile_id}")


def validate_dimension_reference(spec: spec_model.Spec) -> None:
    """Require a structural dimension reference to be declared."""
    logger.debug("Check spec operator dimension references name declared dimensions")
    for key, operator in spec.operator_items:
        for dimension, path in operator.dimension_reference_paths:
            logger.debug(
                "Check referenced dimension %s for spec operator %s in target profile %s",
                dimension,
                operator.id,
                key[0],
            )
            if dimension not in spec.dimensions:
                raise errors.SpecError(
                    f"Operator {operator.id} references unknown dimension: {dimension}",
                    code="unknown_dimension_reference",
                    path=(*spec.declaration_paths[key], "compute", "args", *path),
                )
