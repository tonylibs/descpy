class ToolUnavailableError(Exception):
    """A tool cannot be located or started."""


class ToolExecutionError(Exception):
    """A tool started but failed to return a usable result."""
