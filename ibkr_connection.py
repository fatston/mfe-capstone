"""Local TWS/Gateway clock probe. Python 3.11+, no third-party dependencies.

Log in manually, enable socket clients, restrict access to localhost and
keep Read-Only API checked. Match --port to the configured socket port.
The port alone cannot establish whether the session is paper or live.
"""

import argparse
import asyncio
from contextlib import closing
from datetime import datetime, timezone


def ping(client):
    """Report whether the client says it is connected."""
    return client.isConnected()


# TWS protobuf message IDs are 200 + the API message number.
# StartApi has just field 1 (a fixed nonzero local client number, 71).
START_API = (200 + 71).to_bytes(4, "big") + b"\x08\x47"
REQUEST_TIME = (200 + 49).to_bytes(4, "big")
READY = 200 + 9  # unsolicited nextValidId, value ignored
CURRENT_TIME = 200 + 49


def _frame(body):
    return len(body).to_bytes(4, "big") + body


async def _length(reader):
    size = int.from_bytes(await reader.readexactly(4), "big")
    if not 4 <= size <= 1024 * 1024:
        raise ValueError
    return size


async def _wait_for(reader, expected):
    while True:
        size = await _length(reader) - 4
        kind = int.from_bytes(await reader.readexactly(4), "big")
        if kind == expected == CURRENT_TIME:
            if not 2 <= size <= 11:
                raise ValueError
            return await reader.readexactly(size)
        # Discard startup notifications without decoding their contents.
        while size:
            chunk = min(size, 4096)
            await reader.readexactly(chunk)
            size -= chunk
        if kind == expected:
            return


def _utc_time(payload):
    # CurrentTime has one protobuf varint field, tag 1.
    if payload[0] != 8:
        raise ValueError
    seconds = 0
    for index, byte in enumerate(payload[1:]):
        seconds |= (byte & 127) << (7 * index)
        if byte < 128:
            if index + 2 != len(payload) or not 0 < seconds <= 253402300799:
                raise ValueError
            return datetime.fromtimestamp(seconds, timezone.utc)
    raise ValueError


async def server_time(port=7497):
    """Use one deadline across the connection, handshake and time reply."""
    if not 1 <= port <= 65535:
        raise ValueError
    async with asyncio.timeout(5):
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        with closing(writer):
            writer.write(b"API\0" + _frame(b"v213..228"))
            await writer.drain()
            size = await _length(reader)
            if size > 256:
                raise ValueError
            hello = await reader.readexactly(size)
            version, _, end = hello.split(b"\0")
            if end or not version.isdigit() or not 213 <= int(version) <= 228:
                raise ValueError
            writer.write(_frame(START_API))
            await writer.drain()
            await _wait_for(reader, READY)
            writer.write(_frame(REQUEST_TIME))
            await writer.drain()
            return _utc_time(await _wait_for(reader, CURRENT_TIME))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7497, help="local socket port (default 7497)")
    try:
        clock = asyncio.run(server_time(parser.parse_args().port))
    except TimeoutError:
        print("IBKR timed out after 5 seconds.")
    except (OSError, EOFError, ValueError):
        print("IBKR unavailable. Check local login, API settings, port and protocol version.")
    else:
        print("IBKR server time (UTC)", clock.isoformat())
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
