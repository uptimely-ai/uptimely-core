"""Execution engine and runtime adapters for portable plans."""

from uptimely.dataframes.backend import DataFrameBackend, PolarsBackend

from .config import EngineConfig
from .engine import Engine
from .runtime.result import ExecutionResult

__all__ = [
    "Engine",
    "EngineConfig",
    "ExecutionResult",
    "DataFrameBackend",
    "PolarsBackend",
]
