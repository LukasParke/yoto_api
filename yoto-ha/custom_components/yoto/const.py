"""Constants for the Yoto integration."""

from datetime import timedelta

DOMAIN = "yoto"

PLATFORMS = (
    "media_player",
    "sensor",
    "binary_sensor",
    "number",
    "time",
)

# Default scan intervals (in seconds for coordinator use)
REST_SCAN_INTERVAL = 300
MQTT_STATUS_INTERVAL = 60
REST_STATUS_INTERVAL = 600
LIBRARY_SCAN_INTERVAL = 1800

# Config/option keys
CONF_CLIENT_ID = "client_id"
CONF_ENABLE_MQTT = "enable_mqtt"
DEFAULT_ENABLE_MQTT = True

# Service names
SERVICE_PLAY_CARD = "play_card"
SERVICE_PLAY_PRESET = "play_preset"
SERVICE_SET_VOLUME_LIMITS = "set_volume_limits"
SERVICE_SET_SLEEP_TIMER = "set_sleep_timer"
SERVICE_REQUEST_STATUS = "request_status"
