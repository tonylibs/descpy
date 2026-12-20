class ToolError(Exception):
    """Base class for failures locating or running a bundled tool."""


class ToolUnavailableError(ToolError):
    """A tool cannot be located or started."""


class ToolExecutionError(ToolError):
    """A tool started but failed to return a usable result."""


class StorageError(Exception):
    """Stored data cannot be opened, upgraded, read or written."""
