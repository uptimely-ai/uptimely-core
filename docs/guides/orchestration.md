# Orchestrate production runs

Run an Uptimely build as a job in Prefect, Dagster, a Kubernetes Job, or a
scheduled script. Start with one job for the whole build.

The orchestrator starts the job and handles scheduling, retries, and monitoring.
Uptimely runs the analytical steps and saves their results. No deployment
adapter is required.

## Prepare the environment

The job needs:

- The project and its saved build.
- Python, Uptimely, and the packages used by your functions.
- Configuration, credentials, and access to input and output storage.

Use a virtual environment, a Docker image, or your platform's runtime.
Uptimely does not provide a separate worker service.

## Build, then run

Build the project before deploying it:

```console
uptimely build
```

In the deployed project directory, start the saved build:

```console
uptimely run
```

Add `--config production` to both commands if you use
`config/production.toml`. See [project configuration](configuration.md).

The Engine runs the plan in one Python process. The orchestrator does not need
to understand the individual function calls or manage dataframes between them.

## Example with Prefect

With Prefect and the project dependencies installed, a flow can call the CLI:

```python
# example
import subprocess

from prefect import flow


@flow
def run_uptimely(project_root: str) -> None:
    subprocess.run(["uptimely", "run"], cwd=project_root, check=True)


if __name__ == "__main__":
    run_uptimely(".")
```

`check=True` makes a failed CLI command fail the flow. Configure scheduling
and retries in Prefect, and make sure the project is available where the flow
runs. Other orchestrators can launch the same command.

## Keep the run details

The orchestrator tracks the overall job. Uptimely records which function calls
succeeded, failed, or were skipped in its
[run artifacts](../artifacts/run.md).

Copy those artifacts to persistent storage after each run, including failed
runs. Store the orchestrator's run ID alongside them to make troubleshooting
easier.

Keep the whole build in one job unless individual calls need separate
resources or scheduling. For that approach, see
[Run plan invocations as orchestrator tasks](orchestration-invocations.md).
