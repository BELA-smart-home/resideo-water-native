"""L5 discovery, monitoring, and experimental explicit state commands."""
from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from math import isfinite
from urllib.parse import quote
from uuid import uuid4

import aiohttp

from .protocol.auth import ResideoAuth, TIMEOUT, USER_AGENT, retry_seconds
from .protocol.errors import AuthenticationError, CannotConnect, CommandError, InvalidResponse

APP_SUBSCRIPTION = "8c9485374bab4b1aa4b3555ac2f032c4"

LEGACY = "https://lyric.alarmnet.com/api/v4/locations"
TITAN = "https://api.resideo.com/consumerapi/"
L5 = "homes.d.l5leakprotectionvalve"


def identifier(value):
    if type(value) in (str, int) and str(value).strip():
        return str(value)
    return None


def legacy_choices(payload):
    if not isinstance(payload, list):
        raise InvalidResponse("Unexpected locations response")
    choices = []
    for location in payload:
        if not isinstance(location, dict):
            continue
        lid = identifier(location.get("locationID"))
        rows = location.get("devices")
        if not lid or not isinstance(rows, list):
            continue
        location_name = location.get("name") or location.get("locationName") or "Location"
        for row in rows:
            if not isinstance(row, dict):
                continue
            kind = str(row.get("deviceType", "")).casefold()
            name = row.get("userDefinedDeviceName")
            did = identifier(row.get("deviceID"))
            if "l5" in kind and "valve" in kind and did and isinstance(name, str) and name.strip():
                choices.append({"location_id": lid, "legacy_id": did, "name": name,
                                "label": f"{location_name} / {name}"})
    return choices


def titan_rows(payload):
    if not isinstance(payload, list):
        raise InvalidResponse("Unexpected L5 response")
    return [row for row in payload if isinstance(row, dict)
            and isinstance(row.get("type"), dict) and row["type"].get("id") == L5]


def discover_identity(rows, choice):
    matches = [r for r in rows if identifier(r.get("id")) == choice["legacy_id"]]
    if not matches:
        matches = [r for r in rows if isinstance(r.get("name"), str)
                   and r["name"].strip().casefold() == choice["name"].strip().casefold()]
    if len(matches) != 1 or not identifier(matches[0].get("id")):
        raise InvalidResponse("L5 identity not unique")
    target = identifier(matches[0]["id"])
    if sum(identifier(r.get("id")) == target for r in rows) != 1:
        raise InvalidResponse("L5 identity not unique")
    return target


def read_states(rows, target):
    matches = [r for r in rows if identifier(r.get("id")) == target]
    if len(matches) != 1:
        raise InvalidResponse("Selected L5 unavailable or ambiguous")
    row = matches[0]
    status = row.get("status")
    if not isinstance(status, dict):
        raise InvalidResponse("L5 status missing")
    actuator = status.get("homes.p.actuatorValve")
    actuator = actuator if isinstance(actuator, dict) else {}
    online = status.get("homes.p.online", row.get("homes.p.online"))
    online = online if type(online) is bool else None
    data = {"online": online}
    # Never present cached device values as current while offline or unknown.
    if online is not True:
        return data
    valve = actuator.get("valveStatus")
    leak = actuator.get("leakStatus")
    if isinstance(valve, str):
        valve = valve.casefold()
        if valve in {"open", "closed", "close", "opening", "closing", "notopen",
                     "notclose", "antiscaleopening", "antiscaleclosing", "unknown"}:
            data["valve"] = "closed" if valve == "close" else valve
    if isinstance(leak, str):
        leak = leak.casefold()
        if leak in {"ok", "okay", "normal", "dry", "noleak", "no_leak", "no leak"}:
            data["leak"] = False
        elif leak in {"leak", "wet"}:
            data["leak"] = True
    # Retain exact API numbers without asserting unverified physical units.
    for key in ("deviceTemperature", "motorCurrentAverage", "motorCurrentMax",
                "motorCycles", "runningTime"):
        value = actuator.get(key)
        if type(value) in (int, float) and isfinite(value):
            data[key] = value
    return data


class WaterClient:
    def __init__(self, session, auth: ResideoAuth):
        self.session = session
        self.auth = auth
        self._command_lock = asyncio.Lock()

    @staticmethod
    def _headers(token):
        return {
            "Authorization": f"Bearer {token}",
            "Ocp-Apim-Subscription-Key": APP_SUBSCRIPTION,
            "ActivityId": str(uuid4()),
            "AppVer": "6.21.2",
            "User-Agent": USER_AGENT,
            "MobileClientTime": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
        }

    async def _get(self, url):
        self.auth.api_limit.check()
        token = await self.auth.access_token()
        for attempt in range(2):
            self.auth.api_limit.check()
            headers = self._headers(token)
            try:
                async with self.session.request("GET", url, headers=headers,
                                                timeout=TIMEOUT, allow_redirects=False) as response:
                    if response.status == 429:
                        raise self.auth.api_limit.limited(retry_seconds(response.headers.get("Retry-After")))
                    if response.status == 401 and attempt == 0:
                        pass
                    elif response.status in (401, 403):
                        raise AuthenticationError("Resideo rejected authorization")
                    elif response.status != 200:
                        raise CannotConnect("Resideo read failed")
                    else:
                        try:
                            return json.loads(await response.text())
                        except (ValueError, UnicodeError, RecursionError):
                            raise InvalidResponse("Invalid Resideo JSON") from None
            except (TimeoutError, aiohttp.ClientError):
                raise CannotConnect("Cannot reach Resideo") from None
            token = await self.auth.access_token(rejected_token=token)
        raise AuthenticationError("Resideo rejected authorization")

    async def choices(self):
        return legacy_choices(await self._get(LEGACY))

    async def rows(self, location_id):
        # Only the selected location and fixed read-only type-list route.
        url = TITAN + "locations/" + quote(location_id, safe="") + "/devices/info?supportedtypes=%5Bl5leakprotectionvalve%5D"
        return titan_rows(await self._get(url))

    async def poll(self, location_id, target):
        return read_states(await self.rows(location_id), target)


    async def _send_valve_command(self, target, goal):
        # The consumer mobile API uses a fixed operation and parameter, not a
        # generic user-supplied command. Never follow redirects or replay on 401.
        self.auth.api_limit.check()
        token = await self.auth.access_token()
        self.auth.api_limit.check()
        url = TITAN + "devices/" + quote(target, safe="") + "/control"
        body = {
            "operationId": "homes.o.changeValveState",
            "parameters": [{"id": "homes.p.valveState",
                            "value": {"open": "Open", "closed": "Close"}[goal]}],
        }
        try:
            async with self.session.request(
                    "PUT", url, headers=self._headers(token), json=body,
                    timeout=TIMEOUT, allow_redirects=False) as response:
                if response.status == 429:
                    raise self.auth.api_limit.limited(
                        retry_seconds(response.headers.get("Retry-After")))
                if response.status in (401, 403):
                    raise AuthenticationError("Resideo rejected valve command authorization")
                if not 200 <= response.status < 300:
                    raise CommandError("Valve command not confirmed; inspect the official app")
        except (TimeoutError, aiohttp.ClientError):
            raise CommandError("Valve command outcome unknown; inspect the official app") from None

    async def change_valve(self, location_id, target, goal, *, allow_open=False):
        """Perform an explicitly requested command; confirm by read-back.

        An API response is not proof of physical movement. Do not retry writes,
        override leak protection, or open automatically after a close.
        """
        if goal not in ("open", "closed"):
            raise CommandError("Unsupported valve command")
        if goal == "open" and not allow_open:
            raise CommandError("Opening is not enabled; use the official app")
        async with self._command_lock:
            before = await self.poll(location_id, target)
            if before.get("online") is not True:
                raise CommandError("L5 connectivity is not confirmed")
            if before.get("valve") not in ("open", "closed"):
                raise CommandError("L5 position is not confirmed stable")
            if goal == "open" and before.get("leak") is not False:
                raise CommandError("Opening blocked: a dry L5 state is not confirmed")
            if before["valve"] == goal:
                return before
            await self._send_valve_command(target, goal)
            for _ in range(4):
                await asyncio.sleep(3)
                after = await self.poll(location_id, target)
                if after.get("online") is not True:
                    break
                if after.get("valve") == goal:
                    return after
            raise CommandError("Requested position not confirmed; inspect the official app")
