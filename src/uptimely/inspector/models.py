"""Models for inspected Spec functions."""

from __future__ import annotations

import typing

import pydantic

from uptimely.spec import model as spec_model

INSPECTION_VERSION = 1


class FunctionInspection(pydantic.BaseModel):
    """Build-time inspection of one declared function."""

    model_config = pydantic.ConfigDict(extra="forbid", frozen=True, strict=True)

    entrypoint: str
    status: typing.Literal["inspected", "disabled", "unsupported_entrypoint"]
    source_file: str | None = None
    source_origin: typing.Literal["project", "third_party", "unknown"] | None = None
    source_distribution: str | None = None
    signature: str | None = None
    arguments: dict[str, str] = pydantic.Field(default_factory=dict)
    return_type: str | None = None
    docstring: str | None = None

    @pydantic.model_validator(mode="after")
    def validate_status(self) -> typing.Self:
        """Require source metadata only for inspected functions."""
        if self.status == "inspected":
            if self.source_file is None or self.source_origin is None or self.signature is None:
                raise ValueError("Inspected functions require source file, origin, and signature")
        elif (
            self.source_file is not None
            or self.source_origin is not None
            or self.source_distribution is not None
            or self.signature is not None
            or self.arguments
            or self.return_type is not None
            or self.docstring is not None
        ):
            raise ValueError("Uninspected functions cannot contain inspection metadata")
        return self


class Inspection(pydantic.BaseModel):
    """Versioned inspection results indexed by Spec function ID."""

    model_config = pydantic.ConfigDict(extra="forbid", frozen=True, strict=True)

    inspection_version: typing.Literal[1]
    functions: dict[str, FunctionInspection]

    def validate_spec(self, spec_definition: spec_model.Spec) -> None:
        """Require inspection results to match their Spec declarations.

        Args:
            spec_definition: Spec associated with this inspection.

        Raises:
            ValueError: Function IDs, entrypoints, or inspection statuses disagree.
        """
        if self.functions.keys() != spec_definition.functions.root.keys():
            raise ValueError("Inspection function IDs do not match the Spec")
        for function_id, function in spec_definition.functions.root.items():
            result = self.functions[function_id]
            expected_status = (
                "disabled"
                if not function.validate_signature
                else "inspected"
                if ":" in function.entrypoint
                else "unsupported_entrypoint"
            )
            if result.entrypoint != function.entrypoint or result.status != expected_status:
                raise ValueError(f"Inspection does not match Spec function {function_id!r}")
