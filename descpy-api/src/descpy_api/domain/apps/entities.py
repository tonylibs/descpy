from dataclasses import dataclass
from enum import StrEnum

# In `--start-app`, scrcpy gives a leading `+` or `?` a meaning of its own, so no other
# characters may pass.
PACKAGE_PATTERN = r"^[A-Za-z0-9_.]+$"
MAX_PACKAGE_LENGTH = 255


class AppKind(StrEnum):
    USER = "user"
    SYSTEM = "system"


@dataclass(frozen=True)
class DeviceApp:
    """An app on a device that can be opened."""

    name: str
    package: str
    kind: AppKind
    # The phone disabled it until it is opened again, and it has its package as its name.
    asleep: bool = False
