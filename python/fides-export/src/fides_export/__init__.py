"""Compatibility import for applications that prefer ``fides_export``."""

from fides.exporter import ExportError, ExportResult, export

__all__ = ["ExportError", "ExportResult", "export"]
