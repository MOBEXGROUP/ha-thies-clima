"""A stand-in for a station behind a network serial port."""

from __future__ import annotations

import asyncio
from contextlib import suppress


class FakeStation:
    """Send telegrams to whoever connects, as a ser2net port would."""

    def __init__(self) -> None:
        """Start without connections."""
        self.connections = 0
        self._server: asyncio.Server | None = None
        self._writers: list[asyncio.StreamWriter] = []
        self._connected = asyncio.Event()
        self._port = 0

    async def start(self) -> None:
        """Listen, on the port used before if there was one."""
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", self._port)
        self._port = self._server.sockets[0].getsockname()[1]

    @property
    def url(self) -> str:
        """Return the address of the serial port."""
        return f"socket://127.0.0.1:{self._port}"

    async def connected(self) -> None:
        """Wait until a reader is connected."""
        async with asyncio.timeout(5):
            await self._connected.wait()

    def send(self, data: bytes) -> None:
        """Send bytes to every reader."""
        for writer in self._writers:
            writer.write(data)

    def drop_connections(self) -> None:
        """Cut every connection."""
        for writer in self._writers:
            writer.transport.abort()
        self._writers.clear()
        self._connected.clear()

    async def stop(self) -> None:
        """Stop listening and cut the connections."""
        self.drop_connections()
        if self._server is not None:
            self._server.close()
            with suppress(OSError, TimeoutError):
                async with asyncio.timeout(2):
                    await self._server.wait_closed()
            self._server = None

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        if self._server is None:
            writer.transport.abort()
            return
        self.connections += 1
        self._writers.append(writer)
        self._connected.set()
        with suppress(OSError):
            while await reader.read(1024):
                pass
        writer.close()
