"""Inspect implementations declared by a Spec."""

from __future__ import annotations

import pathlib

from uptimely.codebase.python import entrypoint as entrypoint_module
from uptimely.codebase.python import inspection as python_inspection
from uptimely.spec import model as spec_model

from . import models


class SpecInspector:
    """Collect implementation metadata for the functions in a Spec."""

    @staticmethod
    def inspect(
        spec_definition: spec_model.Spec, project_root: pathlib.Path | None
    ) -> models.Inspection:
        """Inspect declared Python functions without calling them.

        Importing their modules can execute module-level code.

        Args:
            spec_definition: Spec containing function declarations.
            project_root: Project directory used to identify source origins.

        Returns:
            Inspection results for every declared function.
        """
        functions: dict[str, models.FunctionInspection] = {}
        inspected: dict[str, models.FunctionInspection] = {}
        for function_id, function in spec_definition.functions.root.items():
            location = function.entrypoint
            if not function.validate_signature:
                result = models.FunctionInspection(entrypoint=location, status="disabled")
            elif ":" not in location:
                result = models.FunctionInspection(
                    entrypoint=location, status="unsupported_entrypoint"
                )
            else:
                result = inspected.get(location)
                if result is None:
                    implementation = entrypoint_module.Entrypoint(location)
                    details = python_inspection.CallableInspection.read(
                        implementation, project_root
                    )
                    result = models.FunctionInspection(
                        entrypoint=location,
                        status="inspected",
                        source_file=pathlib.Path(details.source_file).resolve().as_uri(),
                        source_origin=details.source_origin.kind,
                        source_distribution=details.source_origin.distribution,
                        signature=str(details.raw_signature),
                        arguments=details.display_signature.args,
                        return_type=details.display_signature.returns,
                        docstring=details.docstring,
                    )
                    inspected[location] = result
            functions[function_id] = result
        return models.Inspection(inspection_version=models.INSPECTION_VERSION, functions=functions)
