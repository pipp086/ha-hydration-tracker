"""Tests for the Hydration Tracker integration."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.hydration_tracker.const import DOMAIN
from custom_components.hydration_tracker.tracker import parse_drink_text, parse_quick_drinks

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture(autouse=True)
def _no_card(hass):
    """The test harness has no frontend; skip card registration."""
    with patch("custom_components.hydration_tracker._async_register_card"):
        yield


async def _setup(hass: HomeAssistant, name: str = "Anna", notify: str = "notify.mobile_app_test"):
    calls: list[ServiceCall] = []

    async def _notify(call: ServiceCall) -> None:
        calls.append(call)

    if not hass.services.has_service("notify", "mobile_app_test"):
        hass.services.async_register("notify", "mobile_app_test", _notify)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "person_name": name,
            "goal": 2000,
            "interval": 90,
            "window_start": "08:00:00",
            "window_end": "21:00:00",
            "notify_service": notify,
            "stop_at_goal": True,
            "quick_drinks": "Wasser 250, Wasser 500, Kaffee 200",
            "glass_size": 250,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"], calls


def test_parsers() -> None:
    assert parse_drink_text("Kaffee 200") == ("Kaffee", 200)
    assert parse_drink_text("330 ml Sprudel") == ("Sprudel", 330)
    assert parse_drink_text("0,5 l Wasser") == ("Wasser", 500)
    assert parse_drink_text("tee 0.3l") == ("Tee", 300)
    assert parse_drink_text("Tee") is None
    assert parse_drink_text("250") == ("Wasser", 250)
    assert [d["amount"] for d in parse_quick_drinks("Wasser 250, Kaffee 200")] == [250, 200]


async def test_setup_and_log(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 10:00:00+01:00")
    entry, _ = await _setup(hass)
    state = hass.states.get("sensor.anna_drunk_today")
    assert state is not None, [s.entity_id for s in hass.states.async_all()]
    assert state.state == "0"
    assert state.attributes["config_entry_id"] == entry.entry_id
    assert state.attributes["entities"]["goal"] == "number.anna_daily_goal"

    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": entry.entry_id, "drink": "Tee", "amount": 300}, blocking=True)
    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": entry.entry_id, "amount": 250}, blocking=True)
    state = hass.states.get("sensor.anna_drunk_today")
    assert state.state == "550"
    assert state.attributes["by_drink"] == {"Tee": 300, "Water": 250} or state.attributes["by_drink"] == {"Tee": 300, "Wasser": 250}
    assert len(state.attributes["entries"]) == 2

    await hass.services.async_call(DOMAIN, "undo_last", {"config_entry_id": entry.entry_id}, blocking=True)
    assert hass.states.get("sensor.anna_drunk_today").state == "300"

    await hass.services.async_call("number", "set_value", {"entity_id": "number.anna_daily_goal", "value": 2500}, blocking=True)
    assert hass.states.get("sensor.anna_drunk_today").attributes["goal"] == 2500

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.anna_reminders"}, blocking=True)
    assert hass.states.get("sensor.anna_next_reminder").state == "unknown"


async def test_reminder_and_actions(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 10:00:00+01:00")
    entry, calls = await _setup(hass)

    # first tick inside the window sends a reminder right away (nothing logged yet)
    freezer.tick(timedelta(minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == 1
    data = calls[0].data
    actions = data["data"]["actions"]
    assert actions[0]["action"] == f"HYDRATION_{entry.entry_id}_Q0"
    assert actions[-1]["behavior"] == "textInput"

    # no second reminder within the interval
    freezer.tick(timedelta(minutes=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == 1

    # tap "250 ml Wasser" on the phone
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"HYDRATION_{entry.entry_id}_Q0"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anna_drunk_today").state == "250"
    assert len(calls) == 2  # silent confirmation

    # free text
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"HYDRATION_{entry.entry_id}_TEXT", "reply_text": "0,5 l Sprudel"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anna_drunk_today").state == "750"

    # garbage text -> retry notification, nothing logged
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"HYDRATION_{entry.entry_id}_TEXT", "reply_text": "Tee"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anna_drunk_today").state == "750"
    assert "Tee" in calls[-1].data["message"]

    # action for another person is ignored
    hass.bus.async_fire("mobile_app_notification_action", {"action": "HYDRATION_other_Q0"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anna_drunk_today").state == "750"

    # outside the window no reminder
    before = len(calls)
    freezer.move_to("2026-11-28 22:30:00+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == before
    nxt = dt_util.parse_datetime(hass.states.get("sensor.anna_next_reminder").state)
    assert nxt is not None and dt_util.as_local(nxt).hour == 8


async def test_reminder_fires_off_the_full_minute(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Real ticks never hit second 0 exactly; due reminders must still be sent."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 10:00:07.300000+01:00")
    entry, calls = await _setup(hass)

    async def tick(minutes: int) -> None:
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # nothing logged yet: the first tick inside the window reminds right away
    await tick(1)
    assert len(calls) == 1

    # quiet during the 90 minute interval, then exactly one more reminder
    await tick(89)
    assert len(calls) == 1
    await tick(3)
    assert len(calls) == 2

    # a logged drink restarts the interval
    await hass.services.async_call(
        DOMAIN, "add_drink", {"config_entry_id": entry.entry_id, "amount": 250}, blocking=True
    )
    await tick(89)
    assert len(calls) == 2
    await tick(3)
    assert len(calls) == 3


async def test_rollover_and_streak(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 20:00:00+01:00")
    entry, _ = await _setup(hass)
    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": entry.entry_id, "drink": "Wasser", "amount": 2100}, blocking=True)
    assert hass.states.get("sensor.anna_drunk_today").attributes["remaining"] == 0

    freezer.move_to("2026-11-29 00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.anna_drunk_today")
    assert state.state == "0"
    assert state.attributes["history"] == {"2026-11-28": 2100}
    assert hass.states.get("sensor.anna_goal_streak").state == "1"

    # missed day resets the streak
    freezer.move_to("2026-11-30 00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anna_goal_streak").state == "0"


async def test_two_people_and_options(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 10:00:00+01:00")
    k, _ = await _setup(hass, "Anna")
    j, _ = await _setup(hass, "Max")
    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": j.entry_id, "drink": "Kaffee", "amount": 200}, blocking=True)
    assert hass.states.get("sensor.max_drunk_today").state == "200"
    assert hass.states.get("sensor.anna_drunk_today").state == "0"

    # duplicate person is rejected
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"person_name": "Max", "goal": 2000, "interval": 90, "window_start": "08:00:00", "window_end": "21:00:00",
         "stop_at_goal": True, "quick_drinks": "Wasser 250", "glass_size": 250},
    )
    assert result["type"] is FlowResultType.ABORT

    # options: change quick drinks, data survives the reload
    result = await hass.config_entries.options.async_init(j.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"notify_service": "notify.mobile_app_test", "stop_at_goal": False, "quick_drinks": "Cola 330, Wasser 500", "glass_size": 300},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get("sensor.max_drunk_today")
    assert state.state == "200"
    assert state.attributes["quick_drinks"][0] == {"drink": "Cola", "amount": 330}
    assert state.attributes["glass_size"] == 300

    # invalid quick drinks
    result = await hass.config_entries.options.async_init(j.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"stop_at_goal": True, "quick_drinks": "nur text", "glass_size": 250}
    )
    assert result["errors"] == {"quick_drinks": "invalid_quick_drinks"}

    # unload works
    assert await hass.config_entries.async_unload(k.entry_id)


async def test_get_day(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-28 09:15:00+01:00")
    entry, _ = await _setup(hass)
    eid = entry.entry_id
    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": eid, "drink": "Kaffee", "amount": 200}, blocking=True)
    freezer.move_to("2026-11-28 14:40:00+01:00")
    await hass.services.async_call(DOMAIN, "add_drink", {"config_entry_id": eid, "drink": "Wasser", "amount": 500}, blocking=True)

    today = await hass.services.async_call(DOMAIN, "get_day", {"config_entry_id": eid}, blocking=True, return_response=True)
    assert today["total"] == 700 and today["detailed"] is True
    assert [e["time"] for e in today["entries"]] == ["09:15", "14:40"]

    freezer.move_to("2026-11-29 00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    past = await hass.services.async_call(DOMAIN, "get_day", {"config_entry_id": eid, "date": "2026-11-28"}, blocking=True, return_response=True)
    assert past["total"] == 700
    assert past["goal"] == 2000
    assert past["by_drink"] == {"Wasser": 500, "Kaffee": 200}
    assert past["entries"][0] == {"time": "09:15", "drink": "Kaffee", "amount": 200} or past["entries"][0]["time"] == "09:15"

    empty = await hass.services.async_call(DOMAIN, "get_day", {"config_entry_id": eid, "date": "2026-11-20"}, blocking=True, return_response=True)
    assert empty["total"] is None and empty["detailed"] is False


async def test_get_day_restores_from_recorder(hass: HomeAssistant) -> None:
    """Days logged before v1.1 get their details from the recorder."""
    from homeassistant.core import State  # noqa: PLC0415

    await hass.config.async_set_time_zone("Europe/Berlin")
    entry, _ = await _setup(hass)
    tracker = hass.data[DOMAIN][entry.entry_id]
    today = dt_util.now().date()
    day = today - timedelta(days=1)
    key = day.isoformat()
    tracker.data["history"][key] = 450
    tracker.data["days"].pop(key, None)
    sensor_id = tracker.entity_ids["today"]
    old_state = State(
        sensor_id,
        "450",
        {
            "last_reset": dt_util.start_of_local_day(day).isoformat(),
            "goal": 2200,
            "entries": [
                {"time": "08:05", "drink": "Kaffee", "amount": 200},
                {"time": "12:10", "drink": "Wasser", "amount": 250},
            ],
        },
    )
    hass.config.components.add("recorder")

    class _Rec:
        async def async_add_executor_job(self, func):
            return func()

    with (
        patch("homeassistant.components.recorder.get_instance", return_value=_Rec()),
        patch(
            "homeassistant.components.recorder.history.state_changes_during_period",
            return_value={sensor_id: [old_state]},
        ) as mock_hist,
    ):
        res = await hass.services.async_call(DOMAIN, "get_day", {"config_entry_id": entry.entry_id, "date": key}, blocking=True, return_response=True)
        assert res["detailed"] is True
        assert res["goal"] == 2200
        assert [e["drink"] for e in res["entries"]] == ["Kaffee", "Wasser"]
        # second call is served from the store
        await hass.services.async_call(DOMAIN, "get_day", {"config_entry_id": entry.entry_id, "date": key}, blocking=True, return_response=True)
        assert mock_hist.call_count == 1
