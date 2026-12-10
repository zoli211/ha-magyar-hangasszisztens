"""Beállítási folyamat: API-kulcs, név, hang."""

from __future__ import annotations

from functools import partial
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    ALAP_HANG,
    ALAP_NEV,
    ALAP_STILUS,
    CONF_API_KEY,
    CONF_HANG,
    CONF_NEV,
    CONF_PROMPT_VISSZAALLIT,
    CONF_STILUS,
    DOMAIN,
    HANGOK,
    LOGGER,
)
from .hangmintak import async_regisztral, lejatszok

try:
    import probatio as vol
except ImportError:  # régebbi HA
    import voluptuous as vol  # type: ignore[no-redef]

HANG_VALASZTO = SelectSelector(
    SelectSelectorConfig(
        options=[SelectOptionDict(value=k, label=v) for k, v in HANGOK.items()],
        mode=SelectSelectorMode.DROPDOWN,
    )
)


async def _kulcs_ellenorzes(hass: Any, kulcs: str) -> str | None:
    """None, ha jó a kulcs; különben a hiba kulcsa."""
    from google import genai  # noqa: PLC0415

    kliens = await hass.async_add_executor_job(partial(genai.Client, api_key=kulcs))
    try:
        await kliens.aio.models.get(model="gemini-3.1-flash-lite")
    except Exception as err:  # noqa: BLE001
        LOGGER.debug("Kulcsellenőrzés: %s", err)
        szoveg = str(err)
        if "API_KEY_INVALID" in szoveg or "API key not valid" in szoveg or "401" in szoveg or "403" in szoveg:
            return "invalid_auth"
        return "cannot_connect"
    finally:
        await kliens.aio.aclose()
    return None


class MagyarHangasszisztensFlow(ConfigFlow, domain=DOMAIN):
    """Az integráció felvétele."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Első és egyetlen lépés."""
        hibak: dict[str, str] = {}
        if user_input is not None:
            kulcs = user_input[CONF_API_KEY].strip()
            if hiba := await _kulcs_ellenorzes(self.hass, kulcs):
                hibak["base"] = hiba
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NEV].strip() or ALAP_NEV,
                    data={
                        CONF_API_KEY: kulcs,
                        CONF_NEV: user_input[CONF_NEV].strip() or ALAP_NEV,
                        CONF_HANG: user_input[CONF_HANG],
                    },
                )
        sema = vol.Schema(
            {
                vol.Required(CONF_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Required(CONF_NEV, default=ALAP_NEV): str,
                vol.Required(CONF_HANG, default=ALAP_HANG): HANG_VALASZTO,
            }
        )
        await async_regisztral(self.hass)
        return self.async_show_form(
            step_id="user",
            data_schema=sema,
            errors=hibak,
            description_placeholders={
                "kulcs_url": "https://aistudio.google.com/app/apikey",
                "mintak": lejatszok(),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Beállítások módosítása."""
        return MagyarOpciok()


class MagyarOpciok(OptionsFlow):
    """Név, hang, beszédstílus, prompt visszaállítása."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Egyetlen lépés."""
        e = self.config_entry
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        sema = vol.Schema(
            {
                vol.Required(
                    CONF_NEV, default=e.options.get(CONF_NEV, e.data.get(CONF_NEV, ALAP_NEV))
                ): str,
                vol.Required(
                    CONF_HANG, default=e.options.get(CONF_HANG, e.data.get(CONF_HANG, ALAP_HANG))
                ): HANG_VALASZTO,
                vol.Optional(
                    CONF_STILUS, default=e.options.get(CONF_STILUS, ALAP_STILUS)
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Required(CONF_PROMPT_VISSZAALLIT, default=False): BooleanSelector(),
            }
        )
        await async_regisztral(self.hass)
        return self.async_show_form(
            step_id="init",
            data_schema=sema,
            description_placeholders={
                "mintak": lejatszok(e.options.get(CONF_HANG, e.data.get(CONF_HANG, ALAP_HANG)))
            },
        )
