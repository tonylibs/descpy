"""Stand-ins for the process that plays the sound of a phone."""

import asyncio


class FakePlayer:
    def __init__(self, heard: bool = True) -> None:
        self.running = True
        self.heard = heard
        self.code: int | None = None

    def is_running(self) -> bool:
        return self.running

    def exit_code(self) -> int | None:
        return None if self.running else self.code

    def stop(self) -> None:
        self.end(-1)

    def end(self, code: int) -> None:
        self.running = False
        self.code = code

    async def is_heard(self) -> bool:
        return self.heard


class Starter:
    """Starts fake players, once `may_start` is set."""

    def __init__(self, heard: bool = True) -> None:
        self.players: list[FakePlayer] = []
        self.heard = heard
        self.may_start = asyncio.Event()
        self.may_start.set()

    async def __call__(self) -> FakePlayer:
        await self.may_start.wait()
        self.players.append(FakePlayer(self.heard))
        return self.players[-1]

    @property
    def running(self) -> list[bool]:
        return [player.running for player in self.players]
