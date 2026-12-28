class ToolError(Exception):
    """Base class for failures locating or running a bundled tool."""


class ToolUnavailableError(ToolError):
    """A tool cannot be located or started."""


class ToolExecutionError(ToolError):
    """A tool started but failed to return a usable result."""


class UnsupportedDeviceError(Exception):
    """A device can't do what was asked, however often it is tried."""


class AudioOffError(Exception):
    """A media button was pressed while the sound of the phone isn't on."""


class StorageError(Exception):
    """Stored data cannot be opened, upgraded, read or written."""


class AppNotFoundError(Exception):
    """The device doesn't have the app that should be opened."""


class TemplateNotFoundError(Exception):
    """There is no template with this id."""


class TemplateNameTakenError(Exception):
    """Another template already has this name."""
