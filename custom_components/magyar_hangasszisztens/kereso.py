"""Entitások keresése név, terület vagy azonosító alapján (ékezetfüggetlenül)."""

from __future__ import annotations

from collections.abc import Iterable
import unicodedata

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar, entity_registry as er


def normal(szoveg: str) -> str:
    """Kisbetűs, ékezet nélküli, írásjel nélküli alak."""
    szoveg = unicodedata.normalize("NFKD", szoveg.casefold())
    szoveg = "".join(c for c in szoveg if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in szoveg).split())


def terulet(hass: HomeAssistant, entity_id: str) -> str | None:
    """Az entitás (vagy eszköze) területének neve."""
    ent_reg = er.async_get(hass)
    bejegyzes = ent_reg.async_get(entity_id)
    if bejegyzes is None:
        return None
    area_id = bejegyzes.area_id
    if area_id is None and bejegyzes.device_id:
        from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

        eszkoz = dr.async_get(hass).async_get(bejegyzes.device_id)
        area_id = eszkoz.area_id if eszkoz else None
    if area_id is None:
        return None
    a = ar.async_get(hass).async_get_area(area_id)
    return a.name if a else None


def _nevek(hass: HomeAssistant, allapot: State) -> list[str]:
    nevek = [allapot.name, allapot.entity_id, allapot.entity_id.split(".", 1)[1]]
    bejegyzes = er.async_get(hass).async_get(allapot.entity_id)
    if bejegyzes is not None:
        nevek.extend(a for a in bejegyzes.aliases if isinstance(a, str))
    if t := terulet(hass, allapot.entity_id):
        nevek.append(f"{t} {allapot.name}")
    return nevek


def pontszam(hass: HomeAssistant, kifejezes: str, allapot: State) -> float:
    """Mennyire illik az entitás a kifejezésre (0 = egyáltalán nem)."""
    k = normal(kifejezes)
    if not k:
        return 0
    if k == allapot.entity_id.casefold():
        return 100
    szavak = k.split()
    legjobb = 0.0
    for nev in _nevek(hass, allapot):
        n = normal(nev)
        if n == k:
            return 90
        if k in n:
            legjobb = max(legjobb, 60 + 10 * len(k) / max(len(n), 1))
            continue
        # Szavanként: minden keresőszó (vagy annak legalább 4 betűs töve) szerepel-e.
        talalt = sum(1 for sz in szavak if sz in n or (len(sz) > 4 and sz[:-2] in n))
        if talalt:
            legjobb = max(legjobb, 50 * talalt / len(szavak))
    return legjobb


def keres(
    hass: HomeAssistant,
    kifejezes: str,
    domainek: Iterable[str] | None = None,
    max_db: int = 10,
) -> list[State]:
    """A kifejezéshez legjobban illő entitások, csökkenő sorrendben."""
    domainek = list(domainek) if domainek else None
    jeloltek: list[tuple[float, State]] = []
    for allapot in hass.states.async_all(domainek):
        p = pontszam(hass, kifejezes, allapot)
        if p >= 25:
            jeloltek.append((p, allapot))
    jeloltek.sort(key=lambda x: x[0], reverse=True)
    if jeloltek and jeloltek[0][0] >= 90:
        # Pontos egyezésnél csak a pontos találatok kellenek.
        return [a for p, a in jeloltek if p >= 90][:max_db]
    return [a for _, a in jeloltek[:max_db]]
