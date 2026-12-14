"""A beépített Google Gemini-integráció és a magyar Assist-asszisztens beállítása.

Lépések:
1. A beépített Gemini-integráció bejegyzése ugyanazzal a kulccsal (ha nincs, létrehozzuk).
2. Abban egy beszélgető ügynök (magyar prompt, Assist + saját eszközök) és egy
   beszédfelismerő (magyar leirat-utasítás) — saját, megjelölt albejegyzésként.
3. Egy magyar Assist-asszisztens (pipeline): Gemini-felismerés, az ügynök, a mi
   streamelő felolvasónk; ez lesz az alapértelmezett.
"""

from __future__ import annotations

import asyncio
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigSubentry
from homeassistant.const import CONF_LLM_HASS_API, CONF_PROMPT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, llm

from .const import (
    ALAP_HANG,
    CONF_API_KEY,
    CONF_HANG,
    CONF_KESZ,
    CONF_NEV,
    DOMAIN,
    GEMINI_DOMAIN,
    LLM_API_ID,
    SZUROK,
    LOGGER,
    STT_PROMPT,
)
from .prompts import alap_prompt

UID_UGYNOK = f"{DOMAIN}_ugynok"
UID_STT = f"{DOMAIN}_stt"
CONF_PIPELINE = "pipeline_id"
CONF_SAJAT_GEMINI = "sajat_gemini"  # mi hoztuk létre a Gemini-bejegyzést


def _nev(entry: ConfigEntry) -> str:
    return entry.options.get(CONF_NEV, entry.data.get(CONF_NEV, "Jarvis"))


def _hang(entry: ConfigEntry) -> str:
    return entry.options.get(CONF_HANG, entry.data.get(CONF_HANG, ALAP_HANG))


def gemini_bejegyzes(hass: HomeAssistant, entry: ConfigEntry) -> ConfigEntry | None:
    """A kulcsunkhoz tartozó Gemini-bejegyzés."""
    for e in hass.config_entries.async_entries(GEMINI_DOMAIN):
        if e.data.get(CONF_API_KEY) == entry.data[CONF_API_KEY]:
            return e
    return None


async def _var_betoltesre(hass: HomeAssistant, gem: ConfigEntry, mp: float = 60) -> None:
    for _ in range(int(mp * 4)):
        if gem.state is ConfigEntryState.LOADED:
            return
        if gem.state in (ConfigEntryState.SETUP_ERROR, ConfigEntryState.MIGRATION_ERROR):
            raise HomeAssistantError(f"A Gemini-integráció nem indult el: {gem.reason}")
        await asyncio.sleep(0.25)
    raise HomeAssistantError("A Gemini-integráció nem töltődött be időben")


async def _var_entitasra(
    hass: HomeAssistant, gem: ConfigEntry, subentry_id: str, domain: str, mp: float = 60
) -> str:
    reg = er.async_get(hass)
    for _ in range(int(mp * 4)):
        for bej in er.async_entries_for_config_entry(reg, gem.entry_id):
            if bej.config_subentry_id == subentry_id and bej.domain == domain:
                if hass.states.get(bej.entity_id) is not None:
                    return bej.entity_id
        await asyncio.sleep(0.25)
    raise HomeAssistantError(f"Nem jött létre a {domain} entitás")


async def _gemini_letrehoz(hass: HomeAssistant, entry: ConfigEntry) -> ConfigEntry:
    """A beépített Gemini-integráció felvétele a kulccsal."""
    eredmeny = await hass.config_entries.flow.async_init(
        GEMINI_DOMAIN, context={"source": "user"}
    )
    if eredmeny.get("type") == "form":
        eredmeny = await hass.config_entries.flow.async_configure(
            eredmeny["flow_id"], {CONF_API_KEY: entry.data[CONF_API_KEY]}
        )
    if eredmeny.get("type") != "create_entry":
        raise HomeAssistantError(
            f"A Gemini-integráció felvétele nem sikerült: {eredmeny.get('errors') or eredmeny.get('reason')}"
        )
    gem = eredmeny["result"]
    # A Gemini alapból felvett ügynökei helyett a sajátjainkat használjuk.
    for sub in list(gem.subentries.values()):
        if sub.subentry_type in ("conversation", "stt", "tts", "live"):
            hass.config_entries.async_remove_subentry(gem, sub.subentry_id)
    return gem


def _ugynok_adat(entry: ConfigEntry, prompt: str | None) -> dict[str, Any]:
    return {
        "recommended": True,
        CONF_PROMPT: prompt if prompt is not None else alap_prompt(_nev(entry)),
        CONF_LLM_HASS_API: [llm.LLM_API_ASSIST, LLM_API_ID],
        **SZUROK,
    }


async def async_beallit(hass: HomeAssistant, entry: ConfigEntry, *, prompt_ujra: bool = False) -> None:
    """Minden beállítása; többször is futtatható (a meglévőt frissíti)."""
    from homeassistant.components.assist_pipeline.pipeline import (  # noqa: PLC0415
        KEY_ASSIST_PIPELINE,
        async_get_pipelines,
    )

    nev = _nev(entry)
    adat = dict(entry.data)

    gem = gemini_bejegyzes(hass, entry)
    if gem is None:
        LOGGER.info("A Google Gemini-integráció felvétele")
        gem = await _gemini_letrehoz(hass, entry)
        adat[CONF_SAJAT_GEMINI] = True
    await _var_betoltesre(hass, gem)

    # Beszélgető ügynök
    ugynok = next((s for s in gem.subentries.values() if s.unique_id == UID_UGYNOK), None)
    if ugynok is None:
        hass.config_entries.async_add_subentry(
            gem,
            ConfigSubentry(
                data=MappingProxyType(_ugynok_adat(entry, None)),
                subentry_type="conversation",
                title=nev,
                unique_id=UID_UGYNOK,
            ),
        )
    else:
        uj = dict(ugynok.data)
        if prompt_ujra:
            uj[CONF_PROMPT] = alap_prompt(nev)
        elif ugynok.title != nev and isinstance(uj.get(CONF_PROMPT), str):
            # Névváltás: a prompt első mondatában is átírjuk.
            uj[CONF_PROMPT] = uj[CONF_PROMPT].replace(
                f"A neved: {ugynok.title}.", f"A neved: {nev}.", 1
            )
        apik = list(uj.get(CONF_LLM_HASS_API) or [])
        if LLM_API_ID not in apik:
            uj[CONF_LLM_HASS_API] = [*apik, LLM_API_ID]
        uj.update(SZUROK)
        if uj != dict(ugynok.data) or ugynok.title != nev:
            hass.config_entries.async_update_subentry(gem, ugynok, data=uj, title=nev)

    # Beszédfelismerés
    if not any(s.unique_id == UID_STT for s in gem.subentries.values()):
        hass.config_entries.async_add_subentry(
            gem,
            ConfigSubentry(
                data=MappingProxyType({"recommended": True, CONF_PROMPT: STT_PROMPT}),
                subentry_type="stt",
                title=f"{nev} beszédfelismerés",
                unique_id=UID_STT,
            ),
        )

    # Az albejegyzések változása újratölti a Gemini-integrációt; megvárjuk az entitásokat.
    await asyncio.sleep(1)
    await _var_betoltesre(hass, gem)
    ugynok = next(s for s in gem.subentries.values() if s.unique_id == UID_UGYNOK)
    stt_sub = next(s for s in gem.subentries.values() if s.unique_id == UID_STT)
    ugynok_id = await _var_entitasra(hass, gem, ugynok.subentry_id, "conversation")
    stt_id = await _var_entitasra(hass, gem, stt_sub.subentry_id, "stt")
    tts_id = entry.runtime_data.tts_entity_id
    if tts_id is None:
        raise HomeAssistantError("A felolvasó entitás nem jött létre")

    # Assist-asszisztens
    beallitas = {
        "conversation_engine": ugynok_id,
        "conversation_language": "hu",
        "language": "hu",
        "name": nev,
        "stt_engine": stt_id,
        "stt_language": "hu-HU",
        "tts_engine": tts_id,
        "tts_language": "hu-HU",
        "tts_voice": _hang(entry),
        "wake_word_entity": None,
        "wake_word_id": None,
        "prefer_local_intents": False,
    }
    tar = hass.data[KEY_ASSIST_PIPELINE].pipeline_store
    pipeline_id = adat.get(CONF_PIPELINE)
    letezo = next((p for p in async_get_pipelines(hass) if p.id == pipeline_id), None)
    if letezo is None:
        p = await tar.async_create_item(beallitas)
        pipeline_id = p.id
        tar.async_set_preferred_item(pipeline_id)
        LOGGER.info("Létrejött a(z) %s asszisztens, ez az alapértelmezett", nev)
    else:
        frissit = letezo.to_json()
        frissit.pop("id", None)
        frissit.update(
            {k: v for k, v in beallitas.items() if not k.startswith("wake_word")}
        )
        await tar.async_update_item(pipeline_id, frissit)
    adat[CONF_PIPELINE] = pipeline_id
    adat[CONF_KESZ] = True
    hass.config_entries.async_update_entry(entry, data=adat)


async def async_szurok_javitasa(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Régebbi telepítés: a biztonsági szűrők beállítása a meglévő ügynökön.

    Minden induláskor lefut, de csak akkor módosít, ha a szűrők eltérnek.
    """
    gem = gemini_bejegyzes(hass, entry)
    if gem is None:
        return
    ugynok = next((s for s in gem.subentries.values() if s.unique_id == UID_UGYNOK), None)
    if ugynok is None:
        return
    if all(ugynok.data.get(k) == v for k, v in SZUROK.items()):
        return
    LOGGER.info("A beszélgető ügynök biztonsági szűrőinek beállítása")
    hass.config_entries.async_update_subentry(
        gem, ugynok, data={**ugynok.data, **SZUROK}
    )


async def async_eltavolit(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Az integráció törlésekor: az asszisztens és a saját Gemini-albejegyzések törlése."""
    from homeassistant.components.assist_pipeline.pipeline import (  # noqa: PLC0415
        KEY_ASSIST_PIPELINE,
    )

    tar = hass.data[KEY_ASSIST_PIPELINE].pipeline_store
    if (pid := entry.data.get(CONF_PIPELINE)) and pid in tar.data:
        if tar.async_get_preferred_item() == pid:
            masik = next((i for i in tar.data if i != pid), None)
            if masik:
                tar.async_set_preferred_item(masik)
        try:
            await tar.async_delete_item(pid)
        except Exception as err:  # noqa: BLE001
            LOGGER.debug("Az asszisztens nem törölhető: %s", err)
    gem = gemini_bejegyzes(hass, entry)
    if gem is None:
        return
    if entry.data.get(CONF_SAJAT_GEMINI):
        await hass.config_entries.async_remove(gem.entry_id)
        return
    for sub in list(gem.subentries.values()):
        if sub.unique_id in (UID_UGYNOK, UID_STT):
            hass.config_entries.async_remove_subentry(gem, sub.subentry_id)
