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
ALAP_HANG = "charon"

# Modellek. A beszélgetés és a beszédfelismerés modelljét a beépített Gemini-
# integráció választja (az ő ajánlott alapértéke), így a HA-frissítésekkel együtt
# frissül. A felolvasást és a webkeresést ez az integráció végzi.
# Két felolvasó modell: mindkettőnek külön napi kerete van (Tier 1-en 100-100).
TTS_MODELLEK = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
KERESO_MODELL = "gemini-3.1-flash-lite"
KAMERA_MODELL = "gemini-3.1-flash-lite"

TTS_MINTAVETEL = 24000  # a Gemini TTS 24 kHz-es, 16 bites, mono PCM-et ad

LLM_API_ID = "magyar_hangasszisztens"

# A Gemini előre beépített hangjai (mind beszél magyarul).
HANGOK: dict[str, str] = {
    "charon": "Charon (férfi, tárgyilagos)",
    "orus": "Orus (férfi, határozott)",
    "puck": "Puck (férfi, vidám)",
    "fenrir": "Fenrir (férfi, élénk)",
    "iapetus": "Iapetus (férfi, tiszta)",
    "algieba": "Algieba (férfi, lágy)",
    "achird": "Achird (férfi, barátságos)",
    "sadaltager": "Sadaltager (férfi, tájékozott)",
    "kore": "Kore (női, határozott)",
    "zephyr": "Zephyr (női, világos)",
    "aoede": "Aoede (női, könnyed)",
    "leda": "Leda (női, fiatalos)",
    "despina": "Despina (női, lágy)",
    "sulafat": "Sulafat (női, meleg)",
    "achernar": "Achernar (női, halk)",
    "vindemiatrix": "Vindemiatrix (női, szelíd)",
}

ALAP_STILUS = (
    "Természetes, nyugodt, barátságos magyar beszéd, közepes tempóban, "
    "mint egy segítőkész otthoni asszisztens."
)

STT_PROMPT = (
    "Írd le szó szerint a hangfelvételen elhangzó magyar beszédet. Csak a "
    "leiratot add vissza, helyes magyar helyesírással és írásjelekkel; a számokat "
    "számjeggyel írd. Ha a felvételen nincs érthető beszéd, ne írj semmit."
)
