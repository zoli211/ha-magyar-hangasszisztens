"""A hangminták kiszolgálása, hogy a beállításnál meghallgathatók legyenek."""

from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN, HANGOK, MINTA_URL

_KULCS = f"{DOMAIN}_mintak_kesz"


async def async_regisztral(hass: HomeAssistant) -> None:
    """A hangmintak/ mappa kiszolgálása (egyszer)."""
    if hass.data.get(_KULCS):
        return
    from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

    await hass.http.async_register_static_paths(
        [StaticPathConfig(MINTA_URL, str(Path(__file__).parent / "hangmintak"), True)]
    )
    hass.data[_KULCS] = True


def lejatszok(valasztott: str | None = None) -> str:
    """Markdown a beállítóablakba: hangonként egy lejátszó."""
    sorok = []
    for hang_id, nev in HANGOK.items():
        jel = " (most ez van kiválasztva)" if hang_id == valasztott else ""
        sorok.append(
            f"{nev}{jel}:\n\n"
            f'<audio controls preload="none"><source src="{MINTA_URL}/{hang_id}.mp3" '
            f'type="audio/mpeg"></audio>'
        )
    return (
        "<details><summary>Hangminták meghallgatása (mindegyik ugyanazt mondja)</summary>\n\n"
        + "\n\n".join(sorok)
        + "\n\n</details>"
    )
