"""Streamelő Gemini-felolvasó magyar hanggal.

A Home Assistant a beszélgető ügynök válaszát már írás közben átadja ennek az
entitásnak (`async_stream_tts_audio`). Mondatokra bontjuk, és mondatonként a
Gemini streamelő TTS-ét hívjuk, így a hang a teljes válasz elkészülte előtt
megszólal (a keresés előtti „Utánanézek…” mondat is).
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
import asyncio
import re
import struct
import time
from typing import Any

from homeassistant.components.tts import (
    TextToSpeechEntity,
    TtsAudioType,
    Voice,
)
from homeassistant.components.tts.entity import TTSAudioRequest, TTSAudioResponse
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ALAP_HANG,
    ALAP_STILUS,
    CONF_HANG,
    CONF_NEV,
    CONF_STILUS,
    DOMAIN,
    HANGOK,
    LOGGER,
    TTS_MINTAVETEL,
    TTS_MODELLEK,
)

OPT_VOICE = "voice"
OPT_STYLE = "style"

# Mondatvég: . ! ? … után szóköz vagy sortörés. A „3.” és „kb.” típusú
# rövidítéseknél is darabolhat, az csak egy rövid szünetet jelent.
_MONDATVEG = re.compile(r"(?<=[.!?…])\s+")
_ELSO_DARAB_MIN = 12  # az első mondat külön kérés: gyorsan szólaljon meg
# A többi szöveg egyben megy (a Gemini TTS napi kérésszáma korlátos, Tier 1-en
# modellenként 100), kivéve, ha a szöveg közben megakad (pl. webkeresés alatt).
_SZUNET_MP = 1.0
_MONDATVEG_A_VEGEN = re.compile(r"[.!?…:]\s*$")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """A felolvasó entitás létrehozása."""
    async_add_entities([MagyarGeminiTTS(entry)])


def _tisztit(szoveg: str) -> str:
    """Markdown és felolvashatatlan jelek eltávolítása."""
    szoveg = re.sub(r"[*_`#>|]+", "", szoveg)
    szoveg = re.sub(r"^\s*[-•]\s+", "", szoveg, flags=re.MULTILINE)
    szoveg = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", szoveg)  # [szöveg](link)
    szoveg = re.sub(r"https?://\S+", "", szoveg)
    return szoveg.strip()


_VISSZATART = 32768  # bájt (~0,7 s): a hang végén érkező C2PA-blokk miatt


def _c2pa_levag(adat: bytes | bytearray) -> bytes:
    """A Gemini a hang végére C2PA-tartalomhitelesítő (JUMBF) blokkot fűz; ezt
    hangként lejátszva rövid zúgás hallatszik, ezért levágjuk.

    A blokk egy `jumb` doboz (4 bájt hossz + `jumb` + `jumd` + `c2pa` címke),
    amely a hang végéig tart; a legelső ilyen dobozt keressük.
    """
    adat = bytes(adat)
    honnan = 0
    while (j := adat.find(b"jumb", honnan)) >= 0:
        if j >= 4:
            hossz = int.from_bytes(adat[j - 4 : j], "big")
            if j - 4 + hossz == len(adat) and adat[j + 8 : j + 12] == b"jumd":
                eleje = j - 4
                # Előtte „C2PA” jelölő + 4 bájtos hossz (little-endian) áll.
                if adat[eleje - 8 : eleje - 4] == b"C2PA":
                    eleje -= 8
                return adat[: eleje - eleje % 2]
        honnan = j + 1
    return adat


def _wav_fejlec_streamhez() -> bytes:
    """WAV-fejléc ismeretlen hosszra (a HA ezt streamként kezeli)."""
    csatorna, bitek = 1, 16
    bajt_s = TTS_MINTAVETEL * csatorna * bitek // 8
    return (
        b"RIFF"
        + struct.pack("<I", 0xFFFFFFFF)
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, csatorna, TTS_MINTAVETEL, bajt_s, csatorna * bitek // 8, bitek)
        + b"data"
        + struct.pack("<I", 0xFFFFFFFF)
    )


def _wav(pcm: bytes) -> bytes:
    """Teljes WAV-fájl ismert hosszal."""
    csatorna, bitek = 1, 16
    bajt_s = TTS_MINTAVETEL * csatorna * bitek // 8
    return (
        b"RIFF"
        + struct.pack("<I", 36 + len(pcm))
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, csatorna, TTS_MINTAVETEL, bajt_s, csatorna * bitek // 8, bitek)
        + b"data"
        + struct.pack("<I", len(pcm))
        + pcm
    )


async def _darabolo(uzenet: AsyncGenerator[str]) -> AsyncGenerator[str]:
    """A beérkező szövegfolyamból felolvasható darabokat készít.

    Az első mondat külön darab (hamar megszólal), a többi egyben. Ha a szöveg
    mondatvégen megakad (például az ügynök épp keres), a meglévőt kiadjuk, hogy
    az „Utánanézek…” a keresés alatt elhangozzon.
    """
    puffer = ""
    elso = True
    it = uzenet.__aiter__()
    kovetkezo: asyncio.Future | None = None
    while True:
        if kovetkezo is None:
            kovetkezo = asyncio.ensure_future(it.__anext__())
        kesz, _ = await asyncio.wait(
            {kovetkezo}, timeout=_SZUNET_MP if puffer.strip() else None
        )
        if not kesz:
            if _MONDATVEG_A_VEGEN.search(puffer) and len(puffer.strip()) >= 2:
                yield puffer.strip()
                puffer, elso = "", False
            continue
        try:
            resz = kovetkezo.result()
        except StopAsyncIteration:
            break
        kovetkezo = None
        puffer += resz
        if elso:
            for m in _MONDATVEG.finditer(puffer):
                if len(puffer[: m.start()].strip()) >= _ELSO_DARAB_MIN:
                    darab, puffer = puffer[: m.end()], puffer[m.end() :]
                    yield darab.strip()
                    elso = False
                    break
    if puffer.strip():
        yield puffer.strip()


class MagyarGeminiTTS(TextToSpeechEntity):
    """Gemini TTS, streamelve."""

    _attr_has_entity_name = True
    _attr_supported_languages = ["hu-HU"]
    _attr_default_language = "hu-HU"
    _attr_supported_options = [OPT_VOICE, OPT_STYLE]

    def __init__(self, entry: ConfigEntry) -> None:
        """Inicializálás."""
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_tts"
        self._attr_name = "Felolvasó"
        self._pihen: dict[str, float] = {}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.options.get(CONF_NEV, entry.data.get(CONF_NEV, "Jarvis")),
            manufacturer="Google Gemini",
            model="Magyar hangasszisztens",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def default_options(self) -> Mapping[str, Any]:
        """Alapértelmezett hang és stílus."""
        return {
            OPT_VOICE: self._entry.options.get(
                CONF_HANG, self._entry.data.get(CONF_HANG, ALAP_HANG)
            ),
            OPT_STYLE: self._entry.options.get(CONF_STILUS, ALAP_STILUS),
        }

    def async_get_supported_voices(self, language: str) -> list[Voice]:
        """A választható hangok."""
        return [Voice(hang_id, nev) for hang_id, nev in HANGOK.items()]

    async def _szintetizal(
        self, szoveg: str, options: Mapping[str, Any]
    ) -> AsyncGenerator[bytes]:
        """Egy darab szöveg felolvasása, a PCM-darabokat azonnal továbbadva.

        Sorrend: a Gemini TTS-modellek (ha az egyik kerete elfogyott vagy hibázik,
        a másik), végül a Home Assistant Google Fordító-hangja.
        """
        for modell in TTS_MODELLEK:
            if self._pihen.get(modell, 0) > time.monotonic():
                continue
            kiadott = 0
            async for pcm in self._gemini(modell, szoveg, options):
                kiadott += len(pcm)
                yield pcm
            if kiadott:
                return
        LOGGER.warning("Gemini-felolvasás nem elérhető, a Google Fordító-hang szól")
        async for pcm in self._tartalek(szoveg):
            yield pcm

    async def _gemini(
        self, modell: str, szoveg: str, options: Mapping[str, Any]
    ) -> AsyncGenerator[bytes]:
        from google.genai import types  # noqa: PLC0415

        kliens = self._entry.runtime_data.kliens
        hang = options.get(OPT_VOICE) or ALAP_HANG
        stilus = options.get(OPT_STYLE)
        tartalom: Any = szoveg
        if stilus:
            tartalom = types.Part(
                text=szoveg, speech_metadata=types.SpeechMetadata(style=stilus)
            )
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=hang)
                ),
                language_code="hu-HU",
            ),
        )
        for probalkozas in range(2):
            kiadott = 0
            # A hang végét visszatartjuk, hogy a záró C2PA-blokkot le tudjuk vágni.
            puffer = bytearray()
            try:
                async for valasz in await kliens.aio.models.generate_content_stream(
                    model=modell, contents=tartalom, config=config
                ):
                    for jelolt in valasz.candidates or []:
                        if not jelolt.content or not jelolt.content.parts:
                            continue
                        for resz in jelolt.content.parts:
                            if resz.inline_data and resz.inline_data.data:
                                puffer.extend(resz.inline_data.data)
                                kiad = len(puffer) - _VISSZATART
                                kiad -= kiad % 2
                                if kiad > 0:
                                    kiadott += kiad
                                    yield bytes(puffer[:kiad])
                                    del puffer[:kiad]
                if puffer:
                    maradek = _c2pa_levag(puffer)
                    if maradek:
                        kiadott += len(maradek)
                        yield maradek
                    puffer.clear()
            except Exception as err:  # noqa: BLE001
                hiba = str(err)
                if kiadott:
                    LOGGER.warning("Felolvasás közben megszakadt (%s): %s", modell, hiba[:200])
                    return
                if "429" in hiba or "RESOURCE_EXHAUSTED" in hiba:
                    # Napi keret: a csendes-óceáni éjfélig (kb. 9:00 magyar idő) pihen.
                    napi = "per day" in hiba.lower() or "PerDay" in hiba
                    self._pihen[modell] = time.monotonic() + (3600 if napi else 60)
                    LOGGER.warning(
                        "A(z) %s felolvasó kerete elfogyott (%s), átváltok",
                        modell, "napi" if napi else "percenkénti",
                    )
                    return
                LOGGER.warning("Felolvasási hiba (%s): %s", modell, hiba[:200])
                if probalkozas == 0:
                    await asyncio.sleep(0.3)
                    continue
                return
            if kiadott:
                return
            LOGGER.debug("Üres hang jött (%s), újrapróbálom", modell)

    async def _tartalek(self, szoveg: str) -> AsyncGenerator[bytes]:
        """Google Fordító-hang (a HA alapból felveszi), 24 kHz-es PCM-ként."""
        from homeassistant.components import tts  # noqa: PLC0415
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

        motor = next(
            (
                b.entity_id
                for b in er.async_get(self.hass).entities.values()
                if b.domain == "tts" and b.platform == "google_translate"
            ),
            None,
        )
        if motor is None:
            LOGGER.error("Nincs tartalék felolvasó (Google Fordító)")
            return
        try:
            stream = tts.async_create_stream(
                self.hass,
                motor,
                language="hu",
                options={
                    "preferred_format": "wav",
                    "preferred_sample_rate": TTS_MINTAVETEL,
                    "preferred_sample_channels": 1,
                    "preferred_sample_bytes": 2,
                },
            )
            stream.async_set_message(szoveg)
            adat = b"".join([d async for d in stream.async_stream_result()])
        except Exception as err:  # noqa: BLE001
            LOGGER.error("A tartalék felolvasó is hibázott: %s", err)
            return
        if (i := adat.find(b"data")) >= 0:
            adat = adat[i + 8 :]
        yield adat

    async def async_stream_tts_audio(
        self, request: TTSAudioRequest
    ) -> TTSAudioResponse:
        """Streamelt felolvasás: szöveg be darabonként, hang ki darabonként."""
        options = {**self.default_options, **(request.options or {})}

        async def hang_gen() -> AsyncGenerator[bytes]:
            yield _wav_fejlec_streamhez()
            maradek = b""
            async for darab in _darabolo(request.message_gen):
                szoveg = _tisztit(darab)
                if not re.search(r"\w", szoveg):
                    continue
                async for pcm in self._szintetizal(szoveg, options):
                    # 16 bites minták: páros hosszt adunk tovább.
                    pcm = maradek + pcm
                    if len(pcm) % 2:
                        maradek, pcm = pcm[-1:], pcm[:-1]
                    else:
                        maradek = b""
                    if pcm:
                        yield pcm

        return TTSAudioResponse("wav", hang_gen())

    async def async_get_tts_audio(
        self, message: str, language: str, options: dict[str, Any]
    ) -> TtsAudioType:
        """Nem streamelt felolvasás (pl. tts.speak, bemondás)."""
        options = {**self.default_options, **(options or {})}

        async def egyben() -> AsyncGenerator[str]:
            yield message

        pcm = bytearray()
        async for darab in _darabolo(egyben()):
            szoveg = _tisztit(darab)
            if not re.search(r"\w", szoveg):
                continue
            async for resz in self._szintetizal(szoveg, options):
                pcm.extend(resz)
        if not pcm:
            raise HomeAssistantError("A Gemini nem adott vissza hangot")
        if len(pcm) % 2:
            pcm = pcm[:-1]
        return "wav", _wav(bytes(pcm))
