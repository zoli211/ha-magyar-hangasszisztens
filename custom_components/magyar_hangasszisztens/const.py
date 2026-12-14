"""Állandók a Magyar hangasszisztens integrációhoz."""

from __future__ import annotations

import logging

DOMAIN = "magyar_hangasszisztens"
LOGGER = logging.getLogger(__package__)

GEMINI_DOMAIN = "google_generative_ai_conversation"

CONF_API_KEY = "api_key"
CONF_NEV = "nev"
CONF_HANG = "hang"
CONF_STILUS = "stilus"
CONF_KESZ = "kesz"  # a Gemini-integráció és az asszisztens már be van állítva
CONF_PROMPT_VISSZAALLIT = "prompt_visszaallit"

ALAP_NEV = "Jarvis"
ALAP_HANG = "orus"

# Modellek. A beszélgetés és a beszédfelismerés modelljét a beépített Gemini-
# integráció választja (az ő ajánlott alapértéke), így a HA-frissítésekkel együtt
# frissül. A felolvasást és a webkeresést ez az integráció végzi.
# Két felolvasó modell: mindkettőnek külön napi kerete van (Tier 1-en 100-100).
TTS_MODELLEK = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
KERESO_MODELL = "gemini-3.1-flash-lite"
KAMERA_MODELL = "gemini-3.1-flash-lite"

TTS_MINTAVETEL = 24000  # a Gemini TTS 24 kHz-es, 16 bites, mono PCM-et ad

LLM_API_ID = "magyar_hangasszisztens"

# A beszélgető ügynök biztonsági szűrői. A HA alapértéke (BLOCK_MEDIUM_AND_ABOVE)
# magyar szövegnél gyakran téved: a családtagokról, emlékekről szóló ártalmatlan
# válaszokat „zaklatásnak” sorolja, és a válasz helyett hibaüzenet jön.
SZUROK = {
    "harassment_block_threshold": "BLOCK_NONE",
    "hate_block_threshold": "BLOCK_NONE",
    "sexual_block_threshold": "BLOCK_ONLY_HIGH",
    "dangerous_block_threshold": "BLOCK_ONLY_HIGH",
}

# A Gemini előre beépített hangjai (mind beszél magyarul); mindegyikhez van minta
# a hangmintak/ mappában.
HANGOK: dict[str, str] = {
    "orus": "Orus (férfi)",
    "charon": "Charon (férfi)",
    "puck": "Puck (férfi)",
    "fenrir": "Fenrir (férfi)",
    "iapetus": "Iapetus (férfi)",
    "algieba": "Algieba (férfi)",
    "achird": "Achird (férfi)",
    "sadaltager": "Sadaltager (férfi)",
    "kore": "Kore (női)",
    "zephyr": "Zephyr (női)",
    "aoede": "Aoede (női)",
    "leda": "Leda (női)",
    "despina": "Despina (női)",
    "sulafat": "Sulafat (női)",
    "achernar": "Achernar (női)",
    "vindemiatrix": "Vindemiatrix (női)",
}
MINTA_URL = f"/{DOMAIN}/hangmintak"

ALAP_STILUS = (
    "Természetes, nyugodt, barátságos magyar beszéd, közepes tempóban, "
    "mint egy segítőkész otthoni asszisztens."
)

STT_PROMPT = (
    "Írd le szó szerint a hangfelvételen elhangzó magyar beszédet. Csak a "
    "leiratot add vissza, helyes magyar helyesírással és írásjelekkel; a számokat "
    "számjeggyel írd. Ha a felvételen nincs érthető beszéd, ne írj semmit."
)
