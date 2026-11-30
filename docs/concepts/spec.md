# Specification

A Spec is a validated document that defines an analytical workflow. Its main
resources are:

- **Dimensions and resolutions** define the keys and levels used to identify
  observations.
- **Function templates** declare function entrypoints, arguments, and return
  contracts.
- **Profiles** define a grain, features, and operators with bindings to
  functions.

A Spec can be authored in YAML, JSON, or Python. YAML supports splitting
declarations across files, while Python can dynamically compose them.
