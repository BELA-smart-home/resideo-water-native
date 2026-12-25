"""Resideo L5 companion integration — cloud monitoring with opt-in experimental control."""
from datetime import timedelta
import logging
from weakref import WeakValueDictionary, ref

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import WaterClient
from .protocol.auth import ResideoAuth, Token
from .protocol.errors import AuthenticationError, ResideoError

DOMAIN = "resideo_water_native"
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.VALVE]
_LOGGER = logging.getLogger(__name__)


class WaterCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(minutes=2))
        self.client = client
        self.entry = entry

    async def _async_update_data(self):
        try:
            return await self.client.poll(self.entry.data["location_id"], self.entry.data["titan_id"])
        except AuthenticationError:
            raise ConfigEntryAuthFailed("Resideo sign-in required") from None
        except ResideoError:
            raise UpdateFailed("Resideo L5 read temporarily unavailable") from None


async def async_setup_entry(hass, entry):
    try:
        token = Token.from_storage(entry.data.get("token", {}))
    except AuthenticationError:
        raise ConfigEntryAuthFailed("Resideo sign-in required") from None
    session = async_get_clientsession(hass)
    owners = hass.data.setdefault(DOMAIN, {}).setdefault("owners", WeakValueDictionary())
    auth = owners.get(entry.entry_id)
    if auth is None or auth.token != token:
        expected = entry.data["token"]
        auth = ResideoAuth(session, token)
        owner = ref(auth)

        def save_token(updated):
            nonlocal expected
            if (hass.config_entries.async_get_entry(entry.entry_id) is entry
                and owners.get(entry.entry_id) is owner()
                and entry.data.get("token") == expected):
                expected = updated.as_dict()
                hass.config_entries.async_update_entry(entry, data={**entry.data, "token": expected})

        auth.on_token = save_token
        owners[entry.entry_id] = auth

    # Persist rate-limit windows even across restarts.
    for clock, key in ((auth.api_limit, "api_limit_until"), (auth.auth_limit, "auth_limit_until")):
        clock.read = lambda key=key: entry.data.get(key)
        def save_limit(until, key=key):
            if hass.config_entries.async_get_entry(entry.entry_id) is entry:
                hass.config_entries.async_update_entry(entry, data={**entry.data, key: max(entry.data.get(key, 0), until)})
        clock.save = save_limit

    coordinator = WaterCoordinator(hass, entry, WaterClient(session, auth))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
