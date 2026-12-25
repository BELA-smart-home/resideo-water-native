"""Offline-only tests of the experimental command path."""
import asyncio
import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from test_protocol import client, valve_row
from resideo_water_native.protocol.errors import CommandError, AuthenticationError, RateLimited


class Response:
    def __init__(self, status, data=None):
        self.status, self.data, self.headers = status, data, {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def text(self):
        return json.dumps(self.data)


class Session:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


class Limit:
    def check(self):
        pass
    def limited(self, duration):
        return RateLimited(duration)


class Auth:
    api_limit = Limit()
    async def access_token(self, **kwargs):
        return "FAKE_TEST_TOKEN"


def state(position="Open", leak="OK", online=True, target="test-stable-id"):
    row = valve_row()
    row["id"] = target
    row["status"]["homes.p.online"] = online
    row["status"]["homes.p.actuatorValve"].update(valveStatus=position, leakStatus=leak)
    return Response(200, [row])


class ValveTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pause = patch.object(client.asyncio, "sleep", new=AsyncMock())
        self.pause.start()
        self.addCleanup(self.pause.stop)

    def setup_client(self, *responses):
        self.session = Session(responses)
        return client.WaterClient(self.session, Auth())

    async def change(self, api, goal, allow_open=False):
        return await api.change_valve("test-location", "test-stable-id", goal, allow_open=allow_open)

    def assert_methods(self, expected):
        self.assertEqual([method for method, _, _ in self.session.calls], expected)

    async def test_close_when_wet_with_readback(self):
        api = self.setup_client(state(leak="Leak"), Response(202), state("Closing", "Leak"), state("Close", "Leak"))
        self.assertEqual((await self.change(api, "closed"))["valve"], "closed")
        self.assert_methods(["GET", "PUT", "GET", "GET"])
        _, url, kw = self.session.calls[1]
        self.assertEqual(url, "https://api.resideo.com/consumerapi/devices/test-stable-id/control")
        self.assertEqual(kw["json"], {"operationId": "homes.o.changeValveState", "parameters": [
            {"id": "homes.p.valveState", "value": "Close"}]})
        self.assertFalse(kw["allow_redirects"])

    async def test_open_disabled_by_default(self):
        api = self.setup_client()
        with self.assertRaises(CommandError):
            await self.change(api, "open")
        self.assert_methods([])

    async def test_dry_explicit_open(self):
        api = self.setup_client(state("Close"), Response(200), state("Open"))
        self.assertEqual((await self.change(api, "open", True))["valve"], "open")
        self.assert_methods(["GET", "PUT", "GET"])
        self.assertEqual(self.session.calls[1][2]["json"]["parameters"][0]["value"], "Open")

    async def test_wet_or_unknown_blocks_open(self):
        for leak in ("Leak", "unrecognized", None):
            with self.subTest(leak=leak):
                api = self.setup_client(state("Close", leak))
                with self.assertRaises(CommandError):
                    await self.change(api, "open", True)
                self.assert_methods(["GET"])

    async def test_offline_or_moving_blocks_command(self):
        for response in (state(online=False), state("Closing"), state("AntiScaleOpening"), state("NotClose")):
            api = self.setup_client(response)
            with self.assertRaises(CommandError):
                await self.change(api, "closed")
            self.assert_methods(["GET"])

    async def test_wrong_device_blocks_command(self):
        api = self.setup_client(state(target="wrong-device"))
        with self.assertRaises(client.InvalidResponse):
            await self.change(api, "closed")
        self.assert_methods(["GET"])

    async def test_noop_already_closed(self):
        api = self.setup_client(state("Close"))
        await self.change(api, "closed")
        self.assert_methods(["GET"])

    async def test_auth_failure_no_replay(self):
        api = self.setup_client(state(), Response(401))
        with self.assertRaises(AuthenticationError):
            await self.change(api, "closed")
        self.assert_methods(["GET", "PUT"])

    async def test_timeout_no_replay(self):
        api = self.setup_client(state(), TimeoutError())
        with self.assertRaises(CommandError):
            await self.change(api, "closed")
        self.assert_methods(["GET", "PUT"])

    async def test_rate_limit_no_replay(self):
        api = self.setup_client(state(), Response(429))
        with self.assertRaises(RateLimited):
            await self.change(api, "closed")
        self.assert_methods(["GET", "PUT"])

    async def test_unconfirmed_movement_no_replay(self):
        api = self.setup_client(state(), Response(202), *[state() for _ in range(4)])
        with self.assertRaises(CommandError):
            await self.change(api, "closed")
        self.assert_methods(["GET", "PUT", "GET", "GET", "GET", "GET"])

    async def test_invalid_goal_no_network(self):
        api = self.setup_client()
        with self.assertRaises(CommandError):
            await self.change(api, "toggle")
        self.assert_methods([])

    async def test_commands_are_serialized(self):
        api = self.setup_client(state(), Response(200), state("Close"), state("Close"))
        await asyncio.gather(self.change(api, "closed"), self.change(api, "closed"))
        self.assert_methods(["GET", "PUT", "GET", "GET"])
