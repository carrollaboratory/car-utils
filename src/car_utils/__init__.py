from importlib.metadata import PackageNotFoundError, version

from .file_grabber import open_archive_buffer
from .linkml import (
    LinkMLModelLoader,
    get_model_pk,
    prefixed_name,
    sync_github_file,
    warehouse_metadata,
    warehouse_name,
)
from .log_utils import is_interactive, setup_logging

try:
    __version__ = version("car-utils")
except PackageNotFoundError:
    # Fallback for when the package is imported locally without being installed
    __version__ = "0.0.0-unknown"

__all__ = [
    "LinkMLModelLoader",
    "get_model_pk",
    "is_interactive",
    "open_archive_buffer",
    "prefixed_name",
    "setup_logging",
    "sync_github_file",
    "warehouse_metadata",
    "warehouse_name",
]
