"""PyTorch-to-Fides export.

Typical use::

    import fides
    result = fides.export(module, (sample_input,), "model/")
"""

from .exporter import ExportError, ExportResult, export

__all__ = ["ExportError", "ExportResult", "export"]
