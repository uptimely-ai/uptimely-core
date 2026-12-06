# Inspector

The inspector compares each function template in the validated Spec with its bound Python implementation.

It checks function arguments and annotations against the declarations. It runs during the build, before the Compiler creates the execution plan.

When a Spec and Python implementation reside in the same repository, the Spec
declarations and Python codebase are integrated. Inspector also supports Specs
and source code defined in isolation.
