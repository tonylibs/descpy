class ToolError(Exception):
    """Base class for failures locating or running a bundled tool."""


class ToolUnavailableError(ToolError):
    """A tool cannot be located or started."""


class ToolExecutionError(ToolError):
    """A tool started but failed to return a usable result."""


class StorageError(Exception):
    """Stored data cannot be opened, upgraded, read or written."""


class UnknownFeatureError(Exception):
    """There is no such feature, or it has no such option."""


class InvalidChoiceError(Exception):
    """A feature doesn't offer the chosen option or value."""
