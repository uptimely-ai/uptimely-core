"""Packaged browser assets for the Analytics Explorer."""

import pathlib


def static_root() -> pathlib.Path:
    """Return the packaged frontend directory.

    Returns:
        Directory containing the Explorer frontend assets.

    Raises:
        FileNotFoundError: The packaged frontend is unavailable.
    """
    root = pathlib.Path(__file__).parent / "static"
    if not (root / "index.html").is_file():
        raise FileNotFoundError(f"Packaged Explorer frontend is missing: {root}")
    return root
