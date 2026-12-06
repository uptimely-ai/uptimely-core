# Explorer

The Explorer displays a project Spec, its build provenance, and its execution
plan. The functions below prepare and check the data used by the static
Explorer. They do not build the project or run calculations.

The live API and static export derive individual build sections from saved
artifacts.

For user workflows, see the [Explorer guide](../concepts/explorer.md) and
[`uptimely explore` CLI reference](../cli/explorer.md).

::: uptimely.explorer.build.presentation
    options:
      heading_level: 2
      show_root_heading: true
      members:
        - EXPLORER_FORMAT_VERSION
        - ExplorerBuildData
        - ExplorerPresentationData
        - build_presentation_data
        - validate_presentation_data
        - serialize_presentation_data

## Serving and exporting

::: uptimely.explorer_frontend
    options:
      heading_level: 2
      show_root_heading: true
      members: [static_root]

::: uptimely.explorer.server
    options:
      heading_level: 2
      show_root_heading: true
      members: [create_app, serve_explorer]

::: uptimely.explorer.export.static
    options:
      heading_level: 2
      show_root_heading: true
      members: [export_static]
