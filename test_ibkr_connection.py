import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from ibkr_connection import ping, server_time


class TestIBKRPing(unittest.TestCase):
    def test_ping_reports_connected_status(self):
        client = Mock()
        client.isConnected.return_value = True

        self.assertTrue(ping(client))
        client.isConnected.assert_called_once_with()


HELLO = b"\x00\x00\x00\x09226\0test\0"
READY = bytes.fromhex("00000006 000000d1 0801")
NOTICE = bytes.fromhex("00000006 000000d7 0a00")
CLOCK = bytes.fromhex("0000000a 000000f9 0880e2cfaa06")


class TestClock(unittest.IsolatedAsyncioTestCase):
    async def test_loopback_exchange_and_disconnect(self):
        done = asyncio.get_running_loop().create_future()

        async def simulate(reader, writer):
            try:
                for request, response in [
                    (b"API\0\x00\x00\x00\x09v213..228", HELLO),
                    (bytes.fromhex("00000006 0000010f 0847"), NOTICE + READY),
                    (bytes.fromhex("00000004 000000f9"), CLOCK),
                ]:
                    self.assertEqual(await reader.readexactly(len(request)), request)
                    writer.write(response)
                    await writer.drain()
                self.assertEqual(await reader.read(), b"")
                done.set_result(None)
            except Exception as exc:
                done.set_exception(exc)
            finally:
                writer.close()

        async with await asyncio.start_server(simulate, "127.0.0.1", 0) as listener:
            port = listener.sockets[0].getsockname()[1]
            async with asyncio.timeout(2):
                clock = await server_time(port)
                await done
            self.assertEqual(clock.timestamp(), 1700000000)

    async def test_failed_exchanges_close_without_extra_requests(self):
        for data, error, writes in [
            (b"\xff" * 4, ValueError, 1),
            (HELLO + NOTICE, EOFError, 2),
            (HELLO + READY + CLOCK[:-1], EOFError, 3),
            (HELLO + READY + CLOCK[:-1] + b"\xff", ValueError, 3),
        ]:
            with self.subTest(writes=writes):
                reader = asyncio.StreamReader()
                reader.feed_data(data)
                reader.feed_eof()
                writer = Mock(drain=AsyncMock())
                with patch("asyncio.open_connection", return_value=(reader, writer)) as connect:
                    with self.assertRaises(error):
                        await server_time()
                    connect.assert_awaited_once_with("127.0.0.1", 7497)
                writer.close.assert_called_once()
                self.assertEqual(writer.write.call_count, writes)

    async def test_silent_peer_times_out_and_closes(self):
        writer = Mock(drain=AsyncMock())
        reader = asyncio.StreamReader()
        with patch("asyncio.open_connection", return_value=(reader, writer)):
            with self.assertRaises(TimeoutError):
                await asyncio.wait_for(server_time(), 7)
            self.assertLess(asyncio.get_running_loop().time() - self.start, 6.5)
        writer.close.assert_called_once()

    async def asyncSetUp(self):
        self.start = asyncio.get_running_loop().time()

    async def test_invalid_port_never_connects(self):
        with patch("asyncio.open_connection") as connect:
            for port in (0, 65536):
                with self.assertRaises(ValueError):
                    await server_time(port)
            connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
