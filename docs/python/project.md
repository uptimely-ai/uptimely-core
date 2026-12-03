# Project paths and Spec sources

The project API resolves conventional project paths and Spec sources without
loading build or runtime configuration.

## Spec sources

Use `SpecSourceResolver.resolve` to select a source, then `load_spec_source` to
load it.

::: uptimely.project.spec_source
    options:
      heading_level: 3
      show_root_heading: true
      members:
        - JsonSpecSource
        - YamlSpecSource
        - ResolvedSpecSource
        - SpecSourceResolver
        - load_spec_source

## Standard project paths

These constants identify project configuration, source, build, run, and test
locations. The same values are re-exported from `uptimely.application`.

::: uptimely.project.paths
    options:
      heading_level: 3
      show_root_heading: true
      members:
        - ARTIFACTS_DIR
        - BUILD_EXECUTION_PLAN_FILE
        - BUILD_MANIFEST_FILE
        - BUILD_OUTPUT_DIR
        - BUILD_SPEC_FILE
        - COMPILER_CONFIG_FILE
        - CONFIG_DIR
        - CONFIG_FILE
        - DATA_DIR
        - DEFAULT_PROJECT_ROOT
        - DEFAULT_SRC_PATH
        - EXPLORER_DATA_FILE
        - FUNCTIONS_DIR
        - RUN_MANIFEST_FILE
        - RUN_OUTPUT_DIR
        - SPEC_JSON_ENTRY_FILE
        - SPEC_SOURCE_DIR
        - TEST_REPORT_FILE

## Code settings

::: uptimely.project.config
    options:
      heading_level: 3
      show_root_heading: true
      members: [CodeSettings]

## Python imports

::: uptimely.project.python_imports
    options:
      heading_level: 3
      show_root_heading: true
      members:
        - expose

::: uptimely.codebase.python.imports
    options:
      heading_level: 3
      show_root_heading: true
      members:
        - PythonModuleImportManager
