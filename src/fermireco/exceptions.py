"""Base error classes for the Fermi monitoring pipeline."""


class FermiMonitorError(Exception):
    """Base class for all package errors."""


class ConfigurationError(FermiMonitorError):
    """Invalid CLi or settings."""


class SourceNameError(FermiMonitorError):
    """Not formattable 4FGL name."""


class DataError(FermiMonitorError):
    """Data not found."""


class CatalogError(FermiMonitorError):
    """Source not found in catalog."""


class AnalysisError(FermiMonitorError):
    """Fermipy analysis could not finish."""


class AlertError(FermiMonitorError):
    """A Fink alert lacks what is needed to act on it."""
