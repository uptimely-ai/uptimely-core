# Run plan invocations as orchestrator tasks

Use an [execution plan](../artifacts/execution-plan.md) to create one
orchestrator task per function call, without using the Uptimely Engine.
This is useful when calls need separate resources, retries, or monitoring.

## How it works

- An **invocation** describes a function call and its arguments.
- A **stage** groups invocations by dependency level.
- Your integration calls the functions, stores results, and loads inputs for
  later tasks.

For tasks running in separate processes, store dataframes in shared storage
and pass their URIs:

```text
Task A → Arrow IPC file in shared storage → URI → Task B
```

Materialize lazy frames before writing them. The plan does not provide storage
or transfer data between workers.

## Minimal Prefect example

This outline runs tasks one at a time in plan order, including calls with no
return value. It does not schedule parallel work.

```python
# example
from prefect import flow, task


@task
def invoke(invocation: dict, inputs: dict[str, str]) -> dict[str, str]:
    arguments = load_arguments(invocation["arguments"], inputs)
    result = load_function(invocation["entrypoint"])(**arguments)
    name = invocation["returns"]
    if name is None:
        return {}
    return {name: persist(name, result)}


@flow
def run_plan(plan: dict) -> dict[str, str]:
    invocations = {item["id"]: item for item in plan["invocations"]}
    values: dict[str, str] = {}
    for stage in plan["stages"]:
        for invocation_id in stage:
            values.update(invoke(invocations[invocation_id], values))
    return values
```

Supply these helpers in your integration. They are not Uptimely APIs:

| Helper | Responsibility |
| --- | --- |
| `load_function` | Import the callable from its entrypoint. |
| `load_arguments` | Resolve argument references, including paths, parameters, and stored results. |
| `persist` | Write a result to shared storage and return its URI. |

Your integration also decides retry policies and how to avoid repeating side
effects when a task is retried.
