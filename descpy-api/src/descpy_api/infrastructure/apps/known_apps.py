from collections.abc import Iterable


class InMemoryKnownApps:
    """Forgets everything when the sidecar stops, so that no outdated list is kept."""

    def __init__(self) -> None:
        self._packages: dict[str, frozenset[str]] = {}

    def replace(self, serial: str, packages: Iterable[str]) -> None:
        self._packages[serial] = frozenset(packages)

    def has(self, serial: str, package: str) -> bool:
        return package in self._packages.get(serial, frozenset())
