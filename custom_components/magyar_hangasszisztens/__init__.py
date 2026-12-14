"""Magyar hangasszisztens Google Geminivel.

Egyetlen Google AI Studio API-kulccsal beállít egy magyar hangasszisztenst:
beszédfelismerés, házvezérlés, webkeresés és streamelt felolvasás — mind Geminivel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import CoreState, Event, HomeAssistant
from homeassistant.helpers import entity_registry as er, llm

from .beallitas import async_beallit, async_eltavolit, async_szurok_javitasa
from .const import CONF_API_KEY, CONF_KESZ, CONF_PROMPT_VISSZAALLIT, DOMAIN, LOGGER
from .llm_api import MagyarAsszisztensAPI

PLATFORMS = [Platform.TODO, Platform.TTS]


@dataclass
class Futasi:
    """Futási adatok."""

    kliens: Any
    emlekek: Any = None
    tts_entity_id: str | None = None
    opciok: dict[str, Any] = field(default_factory=dict)


type MagyarConfigEntry = ConfigEntry[Futasi]


async def async_setup_entry(hass: HomeAssistant, entry: MagyarConfigEntry) -> bool:
    """Beállítás."""
    from google import genai  # noqa: PLC0415

    kliens = await hass.async_add_executor_job(
        partial(genai.Client, api_key=entry.data[CONF_API_KEY])
    )
    entry.runtime_data = Futasi(kliens=kliens, opciok=dict(entry.options))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.runtime_data.tts_entity_id = er.async_get(hass).async_get_entity_id(
        "tts", DOMAIN, f"{entry.entry_id}_tts"
    )
    entry.async_on_unload(llm.async_register_api(hass, MagyarAsszisztensAPI(hass, entry)))
    entry.async_on_unload(entry.add_update_listener(_opciok_valtoztak))

    if not entry.data.get(CONF_KESZ):
        _beallitas_inditasa(hass, entry)
    else:
        _indulas_utan(hass, entry, partial(async_szurok_javitasa, hass, entry), "szurok")
    return True


def _indulas_utan(hass: HomeAssistant, entry: MagyarConfigEntry, fuggveny: Any, nev: str) -> None:
    """Egy korutin futtatása, amint a Home Assistant elindult."""

    async def futtat(_: Event | None = None) -> None:
        try:
            await fuggveny()
        except Exception:
            LOGGER.exception("Hiba: %s", nev)

    if hass.state is CoreState.running:
        entry.async_create_background_task(hass, futtat(), f"{DOMAIN}_{nev}")
    else:
        entry.async_on_unload(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, futtat)
        )


def _beallitas_inditasa(hass: HomeAssistant, entry: MagyarConfigEntry, **kw: Any) -> None:
    async def futtat(_: Event | None = None) -> None:
        try:
            await async_beallit(hass, entry, **kw)
        except Exception as err:
            LOGGER.exception("A hangasszisztens beállítása nem sikerült")
            persistent_notification.async_create(
                hass,
                f"A hangasszisztens beállítása nem sikerült: {err}\n\n"
                "Indítsd újra a Home Assistantot; ha a hiba megmarad, töröld és vedd fel "
                "újra az integrációt.",
                title="Magyar hangasszisztens",
                notification_id=f"{DOMAIN}_hiba",
            )
        else:
            persistent_notification.async_dismiss(hass, f"{DOMAIN}_hiba")

    if hass.state is CoreState.running:
        entry.async_create_background_task(hass, futtat(), f"{DOMAIN}_beallitas")
    else:
        entry.async_on_unload(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, futtat)
        )


async def _opciok_valtoztak(hass: HomeAssistant, entry: MagyarConfigEntry) -> None:
    """Név, hang vagy prompt változott: az asszisztens frissítése."""
    if dict(entry.options) == entry.runtime_data.opciok:
        return  # csak az adatok változtak (pl. a beállítás eredménye)
    entry.runtime_data.opciok = dict(entry.options)
    prompt_ujra = bool(entry.options.get(CONF_PROMPT_VISSZAALLIT))
    if prompt_ujra:
        opciok = dict(entry.options)
        opciok[CONF_PROMPT_VISSZAALLIT] = False
        entry.runtime_data.opciok = opciok
        hass.config_entries.async_update_entry(entry, options=opciok)
    _beallitas_inditasa(hass, entry, prompt_ujra=prompt_ujra)


async def async_unload_entry(hass: HomeAssistant, entry: MagyarConfigEntry) -> bool:
    """Leállítás."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Törlés: a létrehozott asszisztens eltávolítása."""
    await async_eltavolit(hass, entry)
