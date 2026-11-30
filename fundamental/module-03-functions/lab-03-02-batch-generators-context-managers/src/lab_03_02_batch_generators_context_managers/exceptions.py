"""Exceptions exposed by the batch processing lab."""


class LabError(Exception):
    """Base error for the lab."""


class ConfigurationError(LabError):
    """A configuration value is invalid."""


class InvalidBatchSizeError(ConfigurationError):
    """The batch size is invalid."""


class ProcessingError(LabError):
    """An order cannot be processed or a benchmark cannot run."""
