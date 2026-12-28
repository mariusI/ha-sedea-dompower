"""Exercise the actual integration client offline, without importing HA."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import FrozenInstanceError
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import aiohttp

PATH = Path(__file__).resolve().parents[1] / "custom_components/sedea_dompower/client.py"
SPEC = importlib.util.spec_from_file_location("dompower_client_under_test", PATH)
client = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = client
SPEC.loader.exec_module(client)

HOST = "10.24.37.42"  # Fictional test fixture, never contacted.
READ = f"http://{HOST}/?cmd=511"
ACK = {"response": 200, "code": 200}


def status():
    return {
        "response": 511,
        "code": 200,
        "data": {
            "switch": [1, 0, "0", "1", 0, 1],
            "watt": ["1.25", 0, "0", 2.75, "0.00", "4.00"],
            "amp": ["0.1", "0", 0, 0.2, 0, "0.3"],
        },
    }


class Reply:
    def __init__(self, value, http_status=200):
        self.status = http_status
        self.content = self
        self.body = value if isinstance(value, bytes) else json.dumps(value).encode()

    async def iter_chunked(self, size):
        for i in range(0, len(self.body), size):
            yield self.body[i : i + size]


class Session:
    """Return queued replies and record request arguments for assertions."""

    def __init__(self, *items):
        self.items = list(items)
        self.requests = []

    @asynccontextmanager
    async def get(self, url, **kwargs):
        self.requests.append((str(url), kwargs))
        value = self.items.pop(0)
        if isinstance(value, BaseException):
            raise value
        yield value if isinstance(value, Reply) else Reply(value)


class ClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(client, "_SETTLE", 0))

    def test_literal_private_hosts(self):
        for host in (HOST, "172.16.0.4", "172.31.254.254", "192.168.53.11"):
            self.assertEqual(client.validate_host(host), host)
            self.assertEqual(client.DompowerClient(Session(), host).host, host)
        for host in (
            "", None, 42, "::1", "localhost", "127.0.0.1", "169.254.8.9",
            "192.0.2.1", "172.15.0.4", "172.32.0.4", "10.0.0.0", "10.0.0.255",
            HOST + ":80", HOST + "/path", HOST + "@example.org", HOST + "\n",
        ):
            with self.subTest(host=host), self.assertRaises(ValueError):
                client.DompowerClient(Session(), host)

    async def test_complete_read(self):
        session = Session(status())
        snapshot = await client.DompowerClient(session, HOST).async_read()
        self.assertEqual(len(session.requests), 1)
        url, options = session.requests[0]
        self.assertEqual(url, READ)
        self.assertIs(options["allow_redirects"], False)
        self.assertIs(options["auto_decompress"], False)
        self.assertEqual(snapshot.relays, (True, False, False, True, False, True))
        self.assertEqual(snapshot.watts, (1.25, 0, 0, 2.75, 0, 4))
        self.assertEqual(snapshot.amps, (0.1, 0, 0, 0.2, 0, 0.3))
        with self.assertRaises(FrozenInstanceError):
            snapshot.watts = ()

    async def test_bad_reply(self):
        invalid = [
            b"", b"not-json", b"\xff", [], None, {}, dict(status(), code=500),
            dict(status(), response=200), dict(status(), data=None),
            Reply(status(), 302), Reply(status(), 500),
            b" " * 9000 + json.dumps(status()).encode(),
        ]
        for field in ("amp", "watt", "switch"):
            for value in (None, {}, "000000", [0] * 5, [0] * 7,
                          [None] * 6, [True] * 6, [-1] * 6, ["NaN"] * 6,
                          ["inf"] * 6, ["unknown"] * 6):
                packet = status()
                packet["data"][field] = value
                invalid.append(packet)
        for relay in (2, "off", "1.0", 0.5):
            packet = status()
            packet["data"]["switch"][0] = relay
            invalid.append(packet)
        for item in invalid:
            with self.subTest(item=str(item)[:100]):
                with self.assertRaises(client.DompowerProtocolError):
                    await client.DompowerClient(Session(item), HOST).async_read()

    async def test_bad_command_never_sent(self):
        session = Session()
        api = client.DompowerClient(session, HOST)
        for port in (-1, 0, 7, None, "1", 1.0, True):
            with self.assertRaises(ValueError):
                await api.async_set(port, True)
        for state in (-1, 0, 1, None, "off"):
            with self.assertRaises(ValueError):
                await api.async_set(1, state)
        self.assertEqual(session.requests, [])

    async def test_each_outlet_in_both_directions(self):
        for port in range(1, 7):
            for enabled in (False, True):
                packet = status()
                packet["data"]["switch"][port - 1] = int(enabled)
                session = Session(ACK, packet)
                api = client.DompowerClient(session, HOST)
                snapshot = await api.async_set(port, enabled)
                self.assertIs(snapshot.relays[port - 1], enabled)
                write = (
                    f"http://{HOST}/?cmd=200&json=%7B%22port%22%3A{port}"
                    f"%2C%22state%22%3A{int(enabled)}%7D"
                )
                self.assertEqual([url for url, _ in session.requests], [write, READ])

    async def test_ack_and_readback_both_required(self):
        for ack in (ACK, b""):
            api = client.DompowerClient(Session(ack, status()), HOST)
            self.assertTrue((await api.async_set(6, True)).relays[5])
            api = client.DompowerClient(Session(ack, status()), HOST)
            with self.assertRaises(client.DompowerProtocolError):
                await api.async_set(6, False)
        for bad in (b"?", {}, status(), dict(ACK, code=500), Reply(b"", 403)):
            session = Session(bad)
            with self.assertRaises(client.DompowerProtocolError):
                await client.DompowerClient(session, HOST).async_set(6, True)
            self.assertEqual(len(session.requests), 1)

    async def test_errors_cancellation_and_recovery(self):
        session = Session(
            aiohttp.ClientConnectionError(), ACK, TimeoutError(),
            asyncio.CancelledError(), status(),
        )
        api = client.DompowerClient(session, HOST)
        with self.assertRaises(client.DompowerConnectionError):
            await api.async_read()
        with self.assertRaises(client.DompowerConnectionError):
            await api.async_set(1, False)
        with self.assertRaises(asyncio.CancelledError):
            await api.async_read()
        self.assertTrue((await api.async_read()).relays[0])
        self.assertEqual(len(session.requests), 5)

    async def test_poll_cannot_interleave_write_and_readback(self):
        changed = status()
        changed["data"]["switch"][0] = 0
        api = client.DompowerClient(Session(ACK, changed, status()), HOST)
        write, poll = await asyncio.gather(api.async_set(1, False), api.async_read())
        self.assertFalse(write.relays[0])
        self.assertTrue(poll.relays[0])


if __name__ == "__main__":
    unittest.main()
