# Builds and bundles

`FeatureSelection` describes the optional set of output features used to scope
a build. `build_lock` coordinates access to a project's build artifacts.

## Build a project

::: uptimely.build.builder
    options:
      heading_level: 2
      show_root_heading: true
      members: [ProjectBuilder, build]

## Load and store a bundle

::: uptimely.build.bundle
    options:
      heading_level: 2
      show_root_heading: true
      members: [BundleStore, load_build_bundle, read_build_bundle]

## Bundle models and errors

::: uptimely.build.models
    options:
      heading_level: 2
      show_root_heading: true
      members: [BuildArtifactPaths, BuildBundle, BuildManifest, BUILD_VERSION]

::: uptimely.build.errors
    options:
      heading_level: 2
      show_root_heading: true
      members: [BuildError, BuildLockError, ProjectBuildError]

## Function inspection

::: uptimely.inspector.models
    options:
      heading_level: 2
      show_root_heading: true
      members: [Inspection, FunctionInspection]

::: uptimely.inspector.spec
    options:
      heading_level: 2
      show_root_heading: true
      members: [SpecInspector]

## Feature selection

::: uptimely.build.features
    options:
      heading_level: 2
      show_root_heading: true
      members: [FeatureSelection]

## Build locking

::: uptimely.build.locking
    options:
      heading_level: 2
      show_root_heading: true
      members: [build_lock]
