"""Select exactly one L5 from the user's account; no password is retained."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import DOMAIN
from .client import WaterClient, discover_identity, read_states
from .protocol.auth import ResideoAuth
from .protocol.errors import AuthenticationError, InteractionRequired, InvalidCallback, RateLimited, ResideoError

PASSWORD = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


class WaterFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WaterOptions()

    def __init__(self):
        self.auth = None
        self.authorization = None
        self.country = None
        self.choices = []

    def _country(self):
        return self.country or (self.hass.config.country or "LT").upper()

    def _error(self, err):
        if isinstance(err, InvalidCallback):
            return "invalid_callback"
        if isinstance(err, AuthenticationError):
            return "invalid_auth"
        if isinstance(err, RateLimited):
            return "rate_limited"
        return "cannot_connect"

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=["account", "browser"])

    async def async_step_account(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.country = user_input["country"].upper()
            self.auth = ResideoAuth(async_get_clientsession(self.hass))
            try:
                await self.auth.login(user_input["username"].strip(), user_input["password"], self.country)
                return await self._discover()
            except InteractionRequired:
                return await self.async_step_browser()
            except ResideoError as err:
                errors["base"] = self._error(err)
        return self.async_show_form(step_id="account", errors=errors,
            data_schema=vol.Schema({
                vol.Required("username"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
                vol.Required("password"): PASSWORD,
                vol.Required("country", default=self._country()): vol.All(str, vol.Match(r"^[A-Za-z]{2}$")),
            }))

    async def async_step_browser(self, user_input=None):
        errors = {}
        if self.authorization is None:
            self.authorization = ResideoAuth.new_authorization(self._country())
        if user_input is not None:
            self.auth = ResideoAuth(async_get_clientsession(self.hass))
            try:
                await self.auth.exchange_callback(user_input["redirect_url"], self.authorization)
                return await self._discover()
            except ResideoError as err:
                errors["base"] = self._error(err)
                if not isinstance(err, InvalidCallback):
                    self.authorization = ResideoAuth.new_authorization(self._country())
        return self.async_show_form(step_id="browser", errors=errors,
            data_schema=vol.Schema({vol.Required("redirect_url"): PASSWORD}),
            description_placeholders={"login_url": self.authorization["url"]})

    async def _discover(self):
        self.choices = await WaterClient(async_get_clientsession(self.hass), self.auth).choices()
        if not self.choices:
            return self.async_abort(reason="no_l5")
        return await self.async_step_choose()

    async def async_step_choose(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                choice = self.choices[int(user_input["device"])]
                client = WaterClient(async_get_clientsession(self.hass), self.auth)
                rows = await client.rows(choice["location_id"])
                target = discover_identity(rows, choice)
                read_states(rows, target)
                await self.async_set_unique_id(choice["location_id"] + ":" + target)
                data = {"location_id": choice["location_id"], "titan_id": target,
                        "name": choice["name"], "token": self.auth.token.as_dict(),
                        "country": self._country()}
                if self.source == config_entries.SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                    return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates=data)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Resideo L5 — " + choice["name"], data=data)
            except (ValueError, IndexError, KeyError):
                errors["base"] = "cannot_connect"
            except ResideoError as err:
                errors["base"] = self._error(err)
        options = [selector.SelectOptionDict(value=str(i), label=f'{c["label"]} ({i+1})')
                   for i, c in enumerate(self.choices)]
        return self.async_show_form(step_id="choose", errors=errors,
            data_schema=vol.Schema({vol.Required("device"): selector.SelectSelector(selector.SelectSelectorConfig(options=options))}))

    async def async_step_reauth(self, entry_data):
        self.country = entry_data.get("country")
        return await self.async_step_user()


class WaterOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("allow_open", default=self.config_entry.options.get("allow_open", False)): bool,
            }),
        )
