"""Shared configuration helpers."""
import os
from pathlib import Path


def duckdb_path() -> str:
    """Return the shared database path as an absolute path for all tools."""
    configured = os.getenv("DUCKDB_PATH") or "velos_meteo_pipeline.duckdb"
    absolute = str(Path(configured).expanduser().resolve())
    os.environ["DUCKDB_PATH"] = absolute
    return absolute
