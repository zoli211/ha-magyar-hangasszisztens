"""Az asszisztens emlékei teendőlistaként (a HA felületén szerkeszthető)."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.storage import Store
from homeassistant.util import ulid as ulid_util

from .const import CONF_NEV, DOMAIN, LOGGER

TAROLO_VERZIO = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Az emléklista létrehozása."""
    lista = EmlekLista(hass, entry)
    await lista.async_betolt()
    entry.runtime_data.emlekek = lista
    async_add_entities([lista])


class EmlekLista(TodoListEntity):
    """Tartós emlékek: amit a felhasználó megjegyeztetett az asszisztenssel."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Inicializálás."""
        self.hass = hass
        # Állandó kulcs (nem a bejegyzés azonosítója): az integráció törlése és
        # újbóli felvétele után is megmaradnak az emlékek.
        self._store: Store[list[dict]] = Store(hass, TAROLO_VERZIO, f"{DOMAIN}.emlekek")
        self._attr_unique_id = f"{entry.entry_id}_emlekek"
        self._attr_name = "emlékei"
        self._attr_icon = "mdi:brain"
        self._attr_todo_items = []
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.options.get(CONF_NEV, entry.data.get(CONF_NEV, "Jarvis")),
            manufacturer="Google Gemini",
            model="Magyar hangasszisztens",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_betolt(self) -> None:
        """Mentett emlékek betöltése."""
        adat = await self._store.async_load()
        if adat is None:
            adat = await self.hass.async_add_executor_job(self._regi_emlekek)
            if adat:
                LOGGER.info("%d emlék átvéve a korábbi tárolóból", len(adat))
                await self._store.async_save(adat)
        self._attr_todo_items = [
            TodoItem(
                uid=e["uid"],
                summary=e["summary"],
                description=e.get("description"),
                status=TodoItemStatus.NEEDS_ACTION,
            )
            for e in adat
        ]

    def _regi_emlekek(self) -> list[dict]:
        """A 0.2-es és korábbi, bejegyzésenkénti tárolók emlékei (a legújabb elöl)."""
        mappa = Path(self.hass.config.path(".storage"))
        fajlok = sorted(
            mappa.glob(f"{DOMAIN}.*.emlekek"),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        emlekek: list[dict] = []
        latott: set[str] = set()
        for f in fajlok:
            try:
                adat = json.loads(f.read_text(encoding="utf-8")).get("data") or []
            except (OSError, ValueError):
                continue
            for e in adat:
                if e.get("summary") and e.get("uid") not in latott:
                    latott.add(e.get("uid"))
                    emlekek.append(e)
        return emlekek

    async def _ment(self) -> None:
        await self._store.async_save(
            [
                {"uid": t.uid, "summary": t.summary, "description": t.description}
                for t in self._attr_todo_items or []
            ]
        )
        self.async_write_ha_state()

    # --- az asszisztens eszközei ezt hívják ---

    def szovegek(self) -> list[str]:
        """Az emlékek szövege (a rögzítés napjával)."""
        return [
            f"{t.summary} ({t.description})" if t.description else str(t.summary)
            for t in self._attr_todo_items or []
        ]

    async def hozzaad(self, teny: str) -> None:
        """Új emlék."""
        self._attr_todo_items = [
            *(self._attr_todo_items or []),
            TodoItem(
                uid=ulid_util.ulid_now(),
                summary=teny.strip(),
                description=date.today().isoformat(),
                status=TodoItemStatus.NEEDS_ACTION,
            ),
        ]
        await self._ment()

    async def torol_szoveg(self, teny: str) -> str | None:
        """A szöveghez leginkább illő emlék törlése; a törölt szöveget adja vissza."""
        keresett = teny.casefold().strip()
        jelolt = None
        for t in self._attr_todo_items or []:
            s = (t.summary or "").casefold()
            if s == keresett:
                jelolt = t
                break
            if keresett in s or s in keresett:
                jelolt = jelolt or t
        if jelolt is None:
            szavak = set(keresett.split())
            legjobb = 0
            for t in self._attr_todo_items or []:
                kozos = len(szavak & set((t.summary or "").casefold().split()))
                if kozos > legjobb:
                    legjobb, jelolt = kozos, t
            if legjobb < 2:
                jelolt = None
        if jelolt is None:
            return None
        self._attr_todo_items = [
            t for t in self._attr_todo_items or [] if t.uid != jelolt.uid
        ]
        await self._ment()
        return jelolt.summary

    # --- a HA felületéről szerkesztés ---

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Kézzel felvett emlék."""
        await self.hozzaad(item.summary or "")

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Kézzel módosított emlék. A kipipált emléket töröljük."""
        if item.status == TodoItemStatus.COMPLETED:
            await self.async_delete_todo_items([item.uid or ""])
            return
        self._attr_todo_items = [
            TodoItem(
                uid=t.uid,
                summary=item.summary if item.summary is not None else t.summary,
                description=item.description,
                status=TodoItemStatus.NEEDS_ACTION,
            )
            if t.uid == item.uid
            else t
            for t in self._attr_todo_items or []
        ]
        await self._ment()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Kézzel törölt emlékek."""
        self._attr_todo_items = [
            t for t in self._attr_todo_items or [] if t.uid not in uids
        ]
        await self._ment()
