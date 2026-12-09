# Engine

An Engine executes a plan in a validated build bundle. It calls the Python
functions declared in the Spec for the plan's invocations, supplies their
resolved arguments and runtime data, and returns dataset aliases and execution
details.

Analytical validation is optional.

Engine does not compile or change the plan, it just runs it.

The same bundle can run with different runtime parameters and environment-specific resources.

## Engine's run environment

The Engine runs inside the Python process that starts it, using that process's
active Python environment. It does not start a separate runtime for each
operator. All invocations share the process and its available CPU, memory, and
storage.

## Plan argument resolving

Compiler has already resolved binding arguments for feature and dimensions references.

Engine still needs to resolve dataframe arguments, because those are available only during the execution.

## Plan execution

The plan groups function invocations into dependency-ordered stages. The
current Engine processes stages and invocations sequentially.

An invocation runs only after its prerequisites succeed. If one fails, execution stops,
remaining invocations are marked skipped, and the result includes the failure.

Plan invocations carry explicit function arguments, named returns and
semantics identifying the declared function. The Engine resolves each
implementation from the Spec as it executes the invocation. See the
[execution plan](../artifacts/execution-plan.md) for the format.

Configured read and write functions are ordinary function calls and may have
external side effects.

The Engine passes function returns unchanged to subsequent calls. Producers
must return the intended columns, and merge bindings must explicitly supply
any relation keys their merge functions need. The built-in default merge
receives relation keys derived from invocation semantics at runtime.

## Dataset lineage

In the picture below, direct dataset computations are yellow and
fragment-producing calls are gray, except for the write invocation.

![Engine dataset accumulation across function invocations](../assets/img/engine-dataset-accumulation.png)

## Dataframe backend

The built-in Engine supports the `polars` backend. Named
returns can hold any value, but saved dataframe previews require supported
Polars or PyArrow frames. See [Dataframe](dataframe.md).

## Engine configuration

Uptimely supplies the Engine with runtime configuration separately from the
Spec. A directly constructed Engine uses explicit settings and does not read
configuration files. For preview settings, paths, and parameters, see
[Configure a project](../guides/configuration.md).
