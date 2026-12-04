"""Constants for the Hydration Tracker integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "hydration_tracker"
MANUFACTURER: Final = "Hydration Tracker"

CONF_PERSON_NAME: Final = "person_name"
CONF_NOTIFY_SERVICE: Final = "notify_service"
CONF_GOAL: Final = "goal"
CONF_INTERVAL: Final = "interval"
CONF_WINDOW_START: Final = "window_start"
CONF_WINDOW_END: Final = "window_end"
CONF_STOP_AT_GOAL: Final = "stop_at_goal"
CONF_QUICK_DRINKS: Final = "quick_drinks"
CONF_GLASS_SIZE: Final = "glass_size"

DEFAULT_GOAL: Final = 2000
DEFAULT_INTERVAL: Final = 90
DEFAULT_WINDOW_START: Final = "08:00:00"
DEFAULT_WINDOW_END: Final = "21:00:00"
DEFAULT_GLASS_SIZE: Final = 250
DEFAULT_QUICK_DRINKS: Final = "Wasser 250, Wasser 500, Sprudel 330, Kaffee 200, Tee 250, Saftschorle 300"

# Drinks that count as "water" for the water share statistic.
WATER_DRINKS: Final = ("wasser", "sprudel", "mineralwasser", "water", "sparkling water")

HISTORY_DAYS: Final = 60
MAX_ENTRIES_PER_DAY: Final = 100

ACTION_PREFIX: Final = "HYDRATION"
NOTIFICATION_TAG: Final = "hydration_tracker"

SERVICE_ADD_DRINK: Final = "add_drink"
SERVICE_UNDO_LAST: Final = "undo_last"
SERVICE_RESET_TODAY: Final = "reset_today"
SERVICE_SEND_REMINDER: Final = "send_reminder"
SERVICE_GET_DAY: Final = "get_day"

ATTR_DRINK: Final = "drink"
ATTR_AMOUNT: Final = "amount"
ATTR_CONFIG_ENTRY: Final = "config_entry_id"
ATTR_NOTIFY: Final = "notify"
ATTR_DATE: Final = "date"

EVENT_DRINK_LOGGED: Final = "hydration_tracker_drink_logged"
EVENT_REMINDER_SENT: Final = "hydration_tracker_reminder_sent"

CARD_URL: Final = "/hydration_tracker/hydration-tracker-card.js"
CARD_FILENAME: Final = "hydration-tracker-card.js"
VERSION: Final = "1.1.1"
