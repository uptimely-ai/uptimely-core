# Logging

## CLI log levels

Use `--log-level LEVEL` on commands such as `build`, `run`, and `test`:

```sh
uptimely build --log-level debug
uptimely run --log-level info
uptimely test --log-level warning
```

| Level | Output |
| --- | --- |
| `debug` | Detailed diagnostics, including command failure tracebacks. |
| `info` | Progress and summaries. This is the default. |
| `warning` | Warnings and more severe messages. |
| `error` | Errors and critical messages. |
| `critical` | Critical messages only. |

Each level includes more severe messages. The setting controls Uptimely
loggers, not third-party loggers. It does not enable analytical validation.

## Run logs in Explorer

Run the project, then open Explorer:

```sh
uptimely run --log-level debug
uptimely explore
```

Open <http://127.0.0.1:8001/> and select **Run results > Log**.
Explorer shows the latest saved run's logs, not a live stream or run history.
Use `debug` when running to include detailed Uptimely messages in the saved log.
