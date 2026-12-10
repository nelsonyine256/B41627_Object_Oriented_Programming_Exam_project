"""Custom exception classes.

Having our own exception types lets the rest of the code catch exactly the
problems we expect (for example a failed download) without hiding real bugs.
"""


class JobMarketError(Exception):
    """Base class for every error raised on purpose by this project."""


class InvalidJobError(JobMarketError, ValueError):
    """A job posting is missing required data or contains impossible values."""


class SourceError(JobMarketError):
    """A job source could not be fetched or understood (network, format, ...)."""


class StorageError(JobMarketError):
    """The database refused or failed an operation."""


class AnalysisError(JobMarketError):
    """An analysis could not run (for example, missing columns)."""
