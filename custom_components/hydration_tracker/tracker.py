"""Core logic of the Hydration Tracker: log, daily rollover, reminders."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
import math
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ACTION_PREFIX,
    CONF_GLASS_SIZE,
    CONF_GOAL,
    CONF_INTERVAL,
    CONF_NOTIFY_SERVICE,
    CONF_PERSON_NAME,
    CONF_QUICK_DRINKS,
    CONF_STOP_AT_GOAL,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULT_GLASS_SIZE,
    DEFAULT_GOAL,
    DEFAULT_INTERVAL,
    DEFAULT_QUICK_DRINKS,
    DEFAULT_WINDOW_END,
    DEFAULT_WINDOW_START,
    DOMAIN,
    EVENT_DRINK_LOGGED,
    EVENT_REMINDER_SENT,
    HISTORY_DAYS,
    MAX_ENTRIES_PER_DAY,
    NOTIFICATION_TAG,
    WATER_DRINKS,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1

TEXTS: dict[str, dict[str, str]] = {
    "de": {
        "title": "💧 Zeit zu trinken!",
        "message": "Heute bisher {total} von {goal} ml. Was hast du getrunken?",
        "other": "Anderes eintragen …",
        "submit": "Eintragen",
        "placeholder": "z. B. Kaffee 200",
        "ok_title": "✅ Eingetragen",
        "ok_message": "{amount} ml {drink} – heute {total} / {goal} ml",
        "err_title": "⚠️ Nicht verstanden",
        "err_message": "„{text}“ – bitte mit Menge in ml eingeben, z. B. „Tee 300“.",
        "retry": "Nochmal eingeben …",
        "default_drink": "Wasser",
    },
    "en": {
        "title": "💧 Time to drink!",
        "message": "So far today {total} of {goal} ml. What did you drink?",
        "other": "Log something else …",
        "submit": "Log",
        "placeholder": "e.g. Coffee 200",
        "ok_title": "✅ Logged",
        "ok_message": "{amount} ml {drink} – today {total} / {goal} ml",
        "err_title": "⚠️ Not understood",
        "err_message": "“{text}” – please include an amount in ml, e.g. “Tea 300”.",
        "retry": "Try again …",
        "default_drink": "Water",
    },
}

_AMOUNT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ml|l|liter|litre)?\b", re.IGNORECASE)


def parse_quick_drinks(raw: str | None) -> list[dict[str, Any]]:
    """Parse 'Wasser 250, Kaffee 200' into a list of drinks."""
    drinks: list[dict[str, Any]] = []
    for part in (raw or DEFAULT_QUICK_DRINKS).split(","):
        parsed = parse_drink_text(part.strip())
        if parsed and parsed[1] > 0:
            drinks.append({"drink": parsed[0], "amount": parsed[1]})
    return drinks


def parse_drink_text(text: str, default_drink: str = "Wasser") -> tuple[str, int] | None:
    """Parse free text like 'Kaffee 200', '0.5 l Sprudel' or '330ml'.

    Returns (drink, amount_ml) or None when no amount is found.
    """
    if not text:
        return None
    match = _AMOUNT_RE.search(text)
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or "").lower()
    amount = value * 1000 if unit in ("l", "liter", "litre") or (not unit and value < 10) else value
    drink = (text[: match.start()] + " " + text[match.end() :]).strip(" -:")
    drink = re.sub(r"\s+", " ", drink)
    drink = drink[:1].upper() + drink[1:] if drink else default_drink
    return drink[:30], int(round(amount))


def _parse_time(value: str | None, fallback: str) -> time:
    parsed = dt_util.parse_time(value or fallback)
    return parsed or dt_util.parse_time(fallback)  # type: ignore[return-value]


def _by_drink(entries: list[dict[str, Any]]) -> dict[str, int]:
    result: dict[str, int] = {}
    for entry in entries:
        result[entry["drink"]] = result.get(entry["drink"], 0) + int(entry["amount"])
    return dict(sorted(result.items(), key=lambda item: -item[1]))


class HydrationTracker:
    """Holds the drink log of one person and drives the reminders."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self.entity_ids: dict[str, str] = {}
        conf = {**entry.data, **entry.options}
        self.data: dict[str, Any] = {
            "day": dt_util.now().date().isoformat(),
            "entries": [],
            "history": {},
            "days": {},
            "streak": 0,
            "last_drink": None,
            "last_reminder": None,
            "goal": int(conf.get(CONF_GOAL, DEFAULT_GOAL)),
            "interval": int(conf.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
            "window_start": conf.get(CONF_WINDOW_START, DEFAULT_WINDOW_START),
            "window_end": conf.get(CONF_WINDOW_END, DEFAULT_WINDOW_END),
            "enabled": True,
        }

    # ------------------------------------------------------------------ setup

    @property
    def _conf(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    @property
    def name(self) -> str:
        return self._conf.get(CONF_PERSON_NAME) or self.entry.title

    @property
    def notify_service(self) -> str | None:
        service = (self._conf.get(CONF_NOTIFY_SERVICE) or "").strip()
        if not service:
            return None
        return service if "." in service else f"notify.{service}"

    @property
    def stop_at_goal(self) -> bool:
        return bool(self._conf.get(CONF_STOP_AT_GOAL, True))

    @property
    def glass_size(self) -> int:
        return int(self._conf.get(CONF_GLASS_SIZE, DEFAULT_GLASS_SIZE))

    @property
    def quick_drinks(self) -> list[dict[str, Any]]:
        return parse_quick_drinks(self._conf.get(CONF_QUICK_DRINKS))

    @property
    def texts(self) -> dict[str, str]:
        lang = (self.hass.config.language or "en").split("-")[0]
        return TEXTS.get(lang, TEXTS["en"])

    async def async_start(self) -> None:
        """Load stored data and start timers and listeners."""
        stored = await self._store.async_load()
        if stored:
            self.data.update(stored)
        self.data.setdefault("days", {})
        self._rollover()
        self._unsubs.append(
            async_track_time_interval(self.hass, self._async_tick, timedelta(minutes=1))
        )
        self._unsubs.append(
            async_track_time_change(self.hass, self._async_midnight, hour=0, minute=0, second=5)
        )
        self._unsubs.append(
            self.hass.bus.async_listen("mobile_app_notification_action", self._async_handle_action)
        )

    async def async_stop(self) -> None:
        """Stop timers and flush data."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._store.async_save(self.data)

    async def async_remove_store(self) -> None:
        await self._store.async_remove()

    # -------------------------------------------------------------- listeners

    @callback
    def async_add_listener(self, update_callback: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(update_callback)

        @callback
        def remove() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return remove

    @callback
    def _changed(self, save: bool = True) -> None:
        if save:
            self._store.async_delay_save(lambda: self.data, 2)
        for update in list(self._listeners):
            update()

    # ------------------------------------------------------------ properties

    @property
    def entries(self) -> list[dict[str, Any]]:
        return self.data["entries"]

    @property
    def total(self) -> int:
        return sum(int(e["amount"]) for e in self.entries)

    @property
    def goal(self) -> int:
        return int(self.data["goal"])

    @property
    def interval(self) -> int:
        return int(self.data["interval"])

    @property
    def enabled(self) -> bool:
        return bool(self.data["enabled"])

    @property
    def window_start(self) -> time:
        return _parse_time(self.data.get("window_start"), DEFAULT_WINDOW_START)

    @property
    def window_end(self) -> time:
        return _parse_time(self.data.get("window_end"), DEFAULT_WINDOW_END)

    @property
    def streak(self) -> int:
        return int(self.data["streak"])

    @property
    def percent(self) -> int:
        return round(self.total / self.goal * 100) if self.goal else 0

    @property
    def last_drink(self) -> datetime | None:
        return dt_util.parse_datetime(self.data["last_drink"]) if self.data["last_drink"] else None

    @property
    def last_reminder(self) -> datetime | None:
        return (
            dt_util.parse_datetime(self.data["last_reminder"])
            if self.data["last_reminder"]
            else None
        )

    @property
    def day_start(self) -> datetime:
        return dt_util.start_of_local_day()

    def _window_bounds(self, day: date) -> tuple[datetime, datetime]:
        tz = dt_util.get_default_time_zone()
        start = datetime.combine(day, self.window_start, tzinfo=tz)
        end = datetime.combine(day, self.window_end, tzinfo=tz)
        return start, end

    @property
    def target_now(self) -> int:
        """Amount that should have been reached by now (linear over the window)."""
        now = dt_util.now()
        start, end = self._window_bounds(now.date())
        if end <= start:
            return self.goal
        frac = (now - start) / (end - start)
        frac = max(0.0, min(1.0, frac))
        return int(round(frac * self.goal / 50) * 50)

    @property
    def by_drink(self) -> dict[str, int]:
        return _by_drink(self.entries)

    async def async_day_details(self, day: date | None = None) -> dict[str, Any]:
        """Drink log of one day; past days missing details are read from the recorder."""
        today = dt_util.now().date()
        day = day or today
        key = day.isoformat()
        if day < today and key not in self.data.get("days", {}):
            restored = await self._async_restore_day(day)
            if restored is not None:
                self.data["days"][key] = restored
                self.data["history"].setdefault(
                    key, sum(int(e["amount"]) for e in restored["entries"])
                )
                self._changed()
        return self.day_details(day)

    async def _async_restore_day(self, day: date) -> dict[str, Any] | None:
        """Read the last state of the "today" sensor on that day from the recorder."""
        entity_id = self.entity_ids.get("today")
        if not entity_id or "recorder" not in self.hass.config.components:
            return None
        if (dt_util.now().date() - day).days > HISTORY_DAYS:
            return None
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        start = dt_util.start_of_local_day(day)
        end = dt_util.start_of_local_day(day + timedelta(days=1))
        try:
            states = await get_instance(self.hass).async_add_executor_job(
                lambda: history.state_changes_during_period(
                    self.hass, start, end, entity_id,
                    no_attributes=False, descending=True, limit=10,
                    include_start_time_state=False,
                )
            )
        except Exception:  # noqa: BLE001 - recorder problems must not break the card
            _LOGGER.debug("Could not read history for %s", day, exc_info=True)
            return None
        for state in states.get(entity_id, []):
            attrs = state.attributes
            reset = dt_util.parse_datetime(str(attrs.get("last_reset") or ""))
            if reset is None or dt_util.as_local(reset).date() != day:
                continue
            entries = attrs.get("entries")
            if not isinstance(entries, list):
                continue
            clean = [
                {"time": str(e["time"]), "drink": str(e["drink"]), "amount": int(e["amount"])}
                for e in entries
                if isinstance(e, dict) and {"time", "drink", "amount"} <= e.keys()
            ]
            return {"goal": int(attrs.get("goal") or self.goal), "entries": clean}
        return None

    def day_details(self, day: date | None = None) -> dict[str, Any]:
        """Drink log of one day (today or one of the stored past days)."""
        today = dt_util.now().date()
        day = day or today
        key = day.isoformat()
        if day == today:
            entries, goal, total = list(self.entries), self.goal, self.total
        else:
            stored = self.data.get("days", {}).get(key)
            entries = list(stored["entries"]) if stored else []
            goal = int(stored["goal"]) if stored else self.goal
            total = self.data["history"].get(key)
            if total is None and stored:
                total = sum(int(e["amount"]) for e in entries)
        days = sorted({*self.data["history"], *self.data.get("days", {}), today.isoformat()})
        return {
            "date": key,
            "total": total,
            "goal": goal,
            "entries": entries,
            "by_drink": _by_drink(entries),
            "detailed": day == today or key in self.data.get("days", {}),
            "first_day": days[0],
        }

    @property
    def water_share(self) -> int | None:
        if not self.total:
            return None
        water = sum(v for k, v in self.by_drink.items() if k.lower() in WATER_DRINKS)
        return round(water / self.total * 100)

    @property
    def history(self) -> dict[str, int]:
        return dict(sorted(self.data["history"].items()))

    @property
    def next_reminder(self) -> datetime | None:
        """Earliest time the next reminder can be sent (rounded up to the minute)."""
        due = self._due()
        if due is None:
            return None
        return due.replace(second=0, microsecond=0) + (
            timedelta(minutes=1) if due.second or due.microsecond else timedelta()
        )

    def _due(self, now: datetime | None = None) -> datetime | None:
        """Exact (unrounded) time the next reminder is due."""
        if not self.enabled or not self.notify_service:
            return None
        if self.stop_at_goal and self.total >= self.goal:
            return None
        now = now or dt_util.now()
        marks = [m for m in (self.last_drink, self.last_reminder) if m]
        due = max(marks) + timedelta(minutes=self.interval) if marks else now
        due = max(due, now)
        start, end = self._window_bounds(due.date())
        if due < start:
            due = start
        elif due > end:
            due, _ = self._window_bounds(due.date() + timedelta(days=1))
        return due

    # --------------------------------------------------------------- actions

    async def async_add_drink(
        self, drink: str | None, amount: int, notify: bool = False
    ) -> None:
        """Log a drink."""
        self._rollover()
        amount = int(amount)
        if amount <= 0:
            return
        drink = (drink or self.texts["default_drink"]).strip()[:30] or self.texts["default_drink"]
        now = dt_util.now()
        self.entries.append({"time": now.strftime("%H:%M"), "drink": drink, "amount": amount})
        del self.entries[:-MAX_ENTRIES_PER_DAY]
        self.data["last_drink"] = now.isoformat()
        self.hass.bus.async_fire(
            EVENT_DRINK_LOGGED,
            {
                "config_entry_id": self.entry.entry_id,
                "person": self.name,
                "drink": drink,
                "amount": amount,
                "total": self.total,
                "goal": self.goal,
            },
        )
        self._changed()
        if notify:
            await self._async_notify(
                self.texts["ok_title"],
                self.texts["ok_message"].format(
                    amount=amount, drink=drink, total=self.total, goal=self.goal
                ),
                passive=True,
            )

    async def async_undo_last(self) -> None:
        self._rollover()
        if not self.entries:
            return
        self.entries.pop()
        self.data["last_drink"] = None
        if self.entries:
            last = self.entries[-1]
            hour, minute = (int(x) for x in last["time"].split(":"))
            self.data["last_drink"] = self.day_start.replace(hour=hour, minute=minute).isoformat()
        self._changed()

    async def async_reset_today(self) -> None:
        self.data["entries"] = []
        self.data["last_drink"] = None
        self._changed()

    async def async_set(self, key: str, value: Any) -> None:
        """Change a live setting (goal, interval, window, enabled)."""
        if isinstance(value, time):
            value = value.strftime("%H:%M:%S")
        self.data[key] = value
        self._changed()

    # -------------------------------------------------------------- rollover

    @callback
    def _rollover(self) -> bool:
        """Close the stored day if it is not today. Returns True if rolled over."""
        today = dt_util.now().date()
        try:
            stored_day = date.fromisoformat(self.data["day"])
        except (TypeError, ValueError):
            stored_day = today
        if stored_day >= today:
            return False
        total = self.total
        history = self.data["history"]
        history[stored_day.isoformat()] = total
        self.data["days"][stored_day.isoformat()] = {
            "goal": self.goal,
            "entries": list(self.entries),
        }
        if total >= self.goal and (today - stored_day).days == 1:
            self.data["streak"] = self.streak + 1
        else:
            self.data["streak"] = 0
        cutoff = (today - timedelta(days=HISTORY_DAYS)).isoformat()
        self.data["history"] = {k: v for k, v in history.items() if k >= cutoff}
        self.data["days"] = {k: v for k, v in self.data["days"].items() if k >= cutoff}
        self.data["entries"] = []
        self.data["day"] = today.isoformat()
        self._changed()
        return True

    async def _async_midnight(self, _now: datetime) -> None:
        self._rollover()

    # ------------------------------------------------------------- reminders

    async def _async_tick(self, _now: datetime) -> None:
        if self._rollover():
            return
        now = dt_util.now()
        # Compare against the exact due time: the rounded-up value shown in
        # the sensor always lies in the future once a reminder is overdue,
        # which used to block reminders until the next drink was logged.
        due = self._due(now)
        if due is None:
            return
        start, end = self._window_bounds(now.date())
        if start <= now <= end and now >= due:
            await self.async_send_reminder()
        else:
            # keep "next reminder" sensors fresh without writing to disk
            self._changed(save=False)

    def _action_id(self, suffix: str) -> str:
        return f"{ACTION_PREFIX}_{self.entry.entry_id}_{suffix}"

    async def async_send_reminder(self) -> None:
        """Send the actionable reminder notification."""
        t = self.texts
        actions = [
            {"action": self._action_id(f"Q{i}"), "title": f"{d['amount']} ml {d['drink']}"}
            for i, d in enumerate(self.quick_drinks[:2])
        ]
        actions.append(
            {
                "action": self._action_id("TEXT"),
                "title": t["other"],
                "behavior": "textInput",
                "textInputButtonTitle": t["submit"],
                "textInputPlaceholder": t["placeholder"],
            }
        )
        sent = await self._async_notify(
            t["title"], t["message"].format(total=self.total, goal=self.goal), actions=actions
        )
        if sent:
            self.data["last_reminder"] = dt_util.now().isoformat()
            self.hass.bus.async_fire(
                EVENT_REMINDER_SENT,
                {"config_entry_id": self.entry.entry_id, "person": self.name, "total": self.total},
            )
            self._changed()

    async def _async_notify(
        self,
        title: str,
        message: str,
        actions: list[dict[str, Any]] | None = None,
        passive: bool = False,
    ) -> bool:
        service = self.notify_service
        if not service:
            return False
        domain, name = service.split(".", 1)
        if not self.hass.services.has_service(domain, name):
            _LOGGER.warning("Notify service %s not found for %s", service, self.name)
            return False
        payload: dict[str, Any] = {"tag": NOTIFICATION_TAG}
        if actions:
            payload["actions"] = actions
        if passive:
            payload["push"] = {"interruption-level": "passive"}
        try:
            await self.hass.services.async_call(
                domain,
                name,
                {"title": title, "message": message, "data": payload},
                blocking=False,
            )
        except Exception:  # noqa: BLE001 - never let a failing phone break the tracker
            _LOGGER.exception("Sending notification via %s failed", service)
            return False
        return True

    async def _async_handle_action(self, event: Event) -> None:
        action: str = event.data.get("action") or ""
        prefix = self._action_id("")
        if not action.startswith(prefix):
            return
        suffix = action[len(prefix) :]
        t = self.texts
        if suffix.startswith("Q") and suffix[1:].isdigit():
            idx = int(suffix[1:])
            drinks = self.quick_drinks
            if idx < len(drinks):
                await self.async_add_drink(drinks[idx]["drink"], drinks[idx]["amount"], notify=True)
            return
        if suffix == "TEXT":
            text = str(event.data.get("reply_text") or "").strip()
            parsed = parse_drink_text(text, t["default_drink"])
            if parsed:
                await self.async_add_drink(parsed[0], parsed[1], notify=True)
                return
            await self._async_notify(
                t["err_title"],
                t["err_message"].format(text=text),
                actions=[
                    {
                        "action": self._action_id("TEXT"),
                        "title": t["retry"],
                        "behavior": "textInput",
                        "textInputButtonTitle": t["submit"],
                        "textInputPlaceholder": t["placeholder"],
                    }
                ],
            )

    # ------------------------------------------------------------ for UI

    def as_attributes(self) -> dict[str, Any]:
        """Attributes exposed on the main sensor, used by the dashboard card."""
        nxt = self.next_reminder
        return {
            "person": self.name,
            "config_entry_id": self.entry.entry_id,
            "goal": self.goal,
            "percent": self.percent,
            "target_now": self.target_now,
            "remaining": max(0, self.goal - self.total),
            "glass_size": self.glass_size,
            "streak": self.streak,
            "entries": list(self.entries),
            "by_drink": self.by_drink,
            "water_share": self.water_share,
            "last_drink": self.data["last_drink"],
            "last_reminder": self.data["last_reminder"],
            "next_reminder": nxt.isoformat() if nxt else None,
            "reminders_enabled": self.enabled,
            "notify_service": self.notify_service,
            "window_start": self.window_start.strftime("%H:%M"),
            "window_end": self.window_end.strftime("%H:%M"),
            "interval": self.interval,
            "quick_drinks": self.quick_drinks,
            "history": dict(list(self.history.items())[-14:]),
            "entities": dict(self.entity_ids),
        }

    @staticmethod
    def ceil_minutes(minutes: float) -> int:
        return int(math.ceil(minutes))
