"""Offline regression tests. All identifiers and data are fictional."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "resideo_water_native"
# Avoid importing HA-specific package setup for pure protocol unit tests.
package = types.ModuleType("resideo_water_native")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
client = importlib.import_module("resideo_water_native.client")


def valve_row():
    return {
        "id": "test-stable-id", "name": "Test room",
        "type": {"id": client.L5},
        "status": {"homes.p.online": True, "homes.p.actuatorValve": {
            "valveStatus": "Open", "leakStatus": "OK",
            "deviceTemperature": 12.3, "motorCycles": 3,
        }},
    }


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.row = valve_row()
        self.choice = {"location_id": "test-location", "legacy_id": "legacy-test-id", "name": "Test room"}

    def test_select_multiple_homes(self):
        locations = [
            {"locationID": idx, "name": label, "devices": [
                {"deviceID": "legacy-" + str(idx), "deviceType": "L5LeakProtectionValve",
                 "userDefinedDeviceName": "Test room"},
                {"deviceID": "other", "deviceType": "thermostat", "userDefinedDeviceName": "Ignored"},
            ]} for idx, label in [(1, "Test home A"), (2, "Test home B")]
        ]
        rows = client.legacy_choices(locations)
        self.assertEqual([r["location_id"] for r in rows], ["1", "2"])

    def test_discovery_uses_exact_unique_name_when_ids_differ(self):
        self.assertEqual(client.discover_identity([self.row], self.choice), "test-stable-id")

    def test_ambiguous_identity_rejected(self):
        duplicate = {**self.row, "id": "other-id"}
        with self.assertRaises(client.InvalidResponse):
            client.discover_identity([self.row, duplicate], self.choice)

    def test_wrong_stable_id_rejected(self):
        with self.assertRaises(client.InvalidResponse):
            client.read_states([self.row], "wrong-id")

    def test_open_dry(self):
        self.assertEqual(client.read_states([self.row], "test-stable-id"),
                         {"online": True, "valve": "open", "leak": False,
                          "deviceTemperature": 12.3, "motorCycles": 3})

    def test_wet_and_closed(self):
        self.row["status"]["homes.p.actuatorValve"].update(valveStatus="Closed", leakStatus="Leak")
        data = client.read_states([self.row], "test-stable-id")
        self.assertTrue(data["leak"])
        self.assertEqual(data["valve"], "closed")

    def test_unrecognized_leak_not_safe(self):
        self.row["status"]["homes.p.actuatorValve"]["leakStatus"] = "ERROR"
        self.assertNotIn("leak", client.read_states([self.row], "test-stable-id"))

    def test_offline_only_connectivity(self):
        self.row["status"]["homes.p.online"] = False
        self.assertEqual(client.read_states([self.row], "test-stable-id"), {"online": False})

    def test_unknown_connectivity(self):
        del self.row["status"]["homes.p.online"]
        self.assertEqual(client.read_states([self.row], "test-stable-id"), {"online": None})

    def test_only_l5_type(self):
        self.assertEqual(client.titan_rows([self.row, {"type": {"id": "other"}, "id": "ignored"}]), [self.row])

    def test_fixed_get_endpoint(self):
        import json
        test = self
        row = self.row

        class Response:
            status = 200
            headers = {}
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                return False
            async def text(self):
                return json.dumps([row])

        class Session:
            def request(self, method, url, **kwargs):
                test.assertEqual(method, "GET")
                test.assertEqual(url, "https://api.resideo.com/consumerapi/locations/test-location/devices/info?supportedtypes=%5Bl5leakprotectionvalve%5D")
                test.assertFalse(kwargs["allow_redirects"])
                return Response()

        class Limit:
            def check(self):
                pass

        class Auth:
            api_limit = Limit()
            async def access_token(self, **kwargs):
                return "FAKE_TEST_TOKEN"

        data = asyncio.run(client.WaterClient(Session(), Auth()).poll("test-location", "test-stable-id"))
        self.assertFalse(data["leak"])


if __name__ == "__main__":
    unittest.main()
