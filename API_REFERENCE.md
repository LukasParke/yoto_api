# Yoto API — Complete Enumeration & Fingerprint

> **Project:** `cdnninja/yoto_api`  
> **Version:** 3.2.0  
> **Language:** Python 3.10+  
> **License:** MIT  
> **Async:** Yes (`aiohttp` + `aiomqtt`)  
> **Last audited:** 2026-06-06

---

## 1. Project Fingerprint

| Attribute | Value |
|-----------|-------|
| **Package name** | `yoto_api` |
| **PyPI** | `yoto_api` |
| **Repository** | https://github.com/cdnninja/yoto_api |
| **Runtime dependencies** | `aiohttp`, `aiomqtt` |
| **Dev dependencies** | `pytest`, `pytest-asyncio`, `pytz`, `python-dotenv`, `rich` |
| **Entry point class** | `YotoClient` |
| **Auth provider** | Auth0 (`login.yotoplay.com`) |
| **REST base URL** | `https://api.yotoplay.com` |
| **MQTT broker** | `aqrphjqbp3u2z-ats.iot.eu-west-2.amazonaws.com:443` (WebSocket/TLS) |
| **MQTT auth** | AWS IoT custom authorizer `PublicJWTAuthorizer` |
| **Official docs** | https://yoto.dev |

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      Consumer / HA Core                      │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                      YotoClient (facade)                     │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────────┐ │
│  │   Auth      │  │  RestClient  │  │   YotoMqttClient    │ │
│  │  (Auth0)    │  │ (aiohttp)    │  │   (aiomqtt)         │ │
│  └─────────────┘  └──────────────┘  └─────────────────────┘ │
└──────────────────────────┬──────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
   REST API           MQTT Broker         Auth0
  api.yotoplay.com   AWS IoT Core      login.yotoplay.com
```

**Design principles:**
- **Immutability for identity:** `Device` is frozen; online state lives on `PlayerStatus.is_online`.
- **Layered data model:** `YotoPlayer` aggregates four sub-objects by data source (`device`, `info`, `status`, `last_event`).
- **MQTT for commands:** All player control (play/pause/volume/etc.) goes through MQTT for ~50ms latency.
- **REST for settings:** Config changes (`PUT /config`) and inventory go through REST.
- **Graceful degradation:** If `/status` returns 403, the lib falls back to parsing `device.status` from `/config`.

---

## 3. Package Structure

```
yoto_api/
├── __init__.py          # Public exports
├── client.py            # YotoClient — high-level facade
├── auth.py              # Auth0 device-code + refresh flows
├── account.py           # JWT claim helpers (get_account_id, has_scope)
├── capabilities.py      # Device-family capability matrix
├── const.py             # Color mappings, volume table, power source
├── exceptions.py        # YotoError hierarchy
├── utils.py             # Nested dict lookups, datetime parsing, volume math
├── _coerce.py           # Type coercion helpers for Yoto's loose wire types
├── status_adapter.py    # Fallback parser for /config's device.status block
├── Token.py             # OAuth token dataclass
├── Card.py              # Card, Chapter, Track dataclasses
├── Group.py             # Library group dataclass
├── models/
│   ├── __init__.py
│   ├── device.py        # Device identity
│   ├── info.py          # PlayerInfo (settings + hardware)
│   ├── config.py        # PlayerConfig + Alarm
│   ├── status.py        # PlayerStatus telemetry + enums
│   ├── event.py         # PlaybackEvent + patches
│   └── player.py        # YotoPlayer aggregate
├── rest/
│   ├── __init__.py
│   ├── client.py        # RestClient — REST API wrapper
│   ├── endpoints.py     # URL constants
│   └── requests.py      # Alarm encoding helpers
└── mqtt/
    ├── __init__.py
    ├── client.py        # YotoMqttClient — AWS IoT broker
    └── parser.py        # MQTT payload → typed patches
```

---

## 4. Authentication

### 4.1 OAuth Device Code Flow (interactive)

```python
async with YotoClient(client_id="...") as client:
    auth = await client.device_code_flow_start()
    print(auth["verification_uri_complete"])
    await client.device_code_flow_complete(auth)
```

**Endpoints:**
- `POST https://login.yotoplay.com/oauth/device/code`
  - Body: `client_id`, `audience=https://api.yotoplay.com`, `scope=offline_access`
- `POST https://login.yotoplay.com/oauth/token`
  - Body: `grant_type=urn:ietf:params:oauth:grant-type:device_code`, `device_code`, `client_id`, `audience`

**Polling behavior:**
- Default interval: 5s
- `slow_down`: interval += 5s
- `expired_token`: raises `AuthenticationError`
- Deadline: `expires_in` seconds (default 300)

### 4.2 Token Refresh

```python
client.set_refresh_token("...")
await client.check_and_refresh_token()  # auto-refreshes if < 1h remaining
```

**Token fields:**
| Field | Type | Notes |
|-------|------|-------|
| `access_token` | `str` | JWT from Auth0 |
| `refresh_token` | `str` | Long-lived |
| `id_token` | `str` | OIDC identity |
| `scope` | `str` | e.g. `openid profile offline_access` |
| `token_type` | `str` | `Bearer` |
| `valid_until` | `datetime` | UTC expiry |

### 4.3 JWT Helpers (no API call)

```python
from yoto_api import get_account_id, has_scope

account_id = get_account_id(token.access_token)          # Auth0 `sub` claim
can_status = has_scope(token.access_token, "family:device-status:view")
```

**Known scopes:**
- `family:device-status:view` — required for `GET /device-v2/{id}/status` (documented endpoint). Without it, the lib falls back to `/config`'s `device.status` block.

---

## 5. REST API Endpoints

Base URL: `https://api.yotoplay.com`

### 5.1 Inventory

| Method | Endpoint | Method | Description |
|--------|----------|--------|-------------|
| `list_devices` | `GET /device-v2/devices/mine` | `YotoClient.update_player_list()` | Returns `(Device, online)` pairs |

**Sample response shape:**
```json
{
  "devices": [
    {
      "deviceId": "abc123",
      "name": "Bedroom Player",
      "online": true,
      "deviceType": "v3e",
      "deviceFamily": "v3",
      "deviceGroup": "...",
      "generation": "gen3",
      "formFactor": "standard",
      "releaseChannel": "general",
      "hasUserGivenName": true
    }
  ]
}
```

### 5.2 Player Config

| Method | Endpoint | Method | Description |
|--------|----------|--------|-------------|
| `get_player_info` | `GET /device-v2/{id}/config` | `YotoClient.update_player_info(id)` | Settings + identity + `device.status` fallback |
| `update_settings` | `PUT /device-v2/{id}/config` | `YotoClient.set_player_config(id, **fields)` | Settings write |

**Config response shape:**
```json
{
  "device": {
    "deviceId": "...",
    "name": "...",
    "online": true,
    "releaseChannelVersion": "4.2.1",
    "popCode": "...",
    "activationPopCode": "...",
    "releaseChannelId": "...",
    "deviceType": "...",
    "deviceFamily": "v3",
    "deviceGroup": "...",
    "mac": "...",
    "geoTimezone": "Europe/London",
    "errorCode": null,
    "config": {
      "dayTime": "07:30",
      "dayDisplayBrightness": "100",
      "ambientColour": "#40bfd9",
      "maxVolumeLimit": "8",
      "dayYotoDaily": "...",
      "dayYotoRadio": "...",
      "daySoundsOff": "0",
      "nightTime": "19:00",
      "nightDisplayBrightness": "auto",
      "nightAmbientColour": "#194a55",
      "nightMaxVolumeLimit": "16",
      "nightYotoDaily": "...",
      "nightYotoRadio": "...",
      "nightSoundsOff": "1",
      "clockFace": "digital-sun",
      "hourFormat": "24",
      "bluetoothEnabled": "1",
      "btHeadphonesEnabled": true,
      "headphonesVolumeLimited": false,
      "repeatAll": true,
      "shutdownTimeout": "3600",
      "displayDimTimeout": "180",
      "displayDimBrightness": "10",
      "locale": "en",
      "timezone": "Europe/London",
      "systemVolume": "100",
      "volumeLevel": "safe",
      "logLevel": "error",
      "showDiagnostics": false,
      "pauseVolumeDown": true,
      "pausePowerButton": true,
      "alarms": ["1111100,07:30,s1,,,8,1"]
    },
    "status": {
      "activeCard": "none",
      "ssid": "MyWiFi",
      "wifiStrength": -45,
      "nightlightMode": "off",
      "batteryLevel": 85,
      "volume": 100,
      "userVolume": 50,
      "als": 120,
      "freeDisk": 1234567890,
      "totalDisk": 16000000000,
      "upTime": 3600,
      "utcTime": 1717699200,
      "utcOffset": 3600,
      "charging": 0,
      "headphones": 0,
      "bluetoothHp": 0,
      "bgDownload": 1,
      "powerSrc": 0,
      "cardInserted": 0,
      "day": 1,
      "temp": "24:18",
      "updatedAt": "2024-06-06T17:15:00Z"
    }
  }
}
```

### 5.3 Player Status

| Method | Endpoint | Method | Description |
|--------|----------|--------|-------------|
| `get_player_status` | `GET /device-v2/{id}/status` | `YotoClient.update_player_status(id)` | Fresh telemetry snapshot |

**Note:** This endpoint requires `family:device-status:view` scope. If unavailable, the library transparently falls back to parsing `device.status` from `/config`.

**Documented `/status` response shape:**
```json
{
  "deviceId": "...",
  "isOnline": true,
  "updatedAt": "2024-06-06T17:15:00Z",
  "uptime": 3600,
  "utcTime": 1717699200,
  "utcOffsetSeconds": 3600,
  "batteryLevelPercentage": 85,
  "isCharging": false,
  "powerSource": 0,
  "networkSsid": "MyWiFi",
  "wifiStrength": -45,
  "averageDownloadSpeedBytesSecond": 102400,
  "isBackgroundDownloadActive": true,
  "freeDiskSpaceBytes": 1234567890,
  "totalDiskSpaceBytes": 16000000000,
  "activeCard": "iYIMF",
  "cardInsertionState": 1,
  "systemVolumePercentage": 100,
  "userVolumePercentage": 50,
  "isAudioDeviceConnected": false,
  "isBluetoothAudioConnected": false,
  "nightlightMode": "off",
  "dayMode": 1,
  "ambientLightSensorReading": 120,
  "temperatureCelcius": "24"
}
```

### 5.4 Status Push Command

| Method | Endpoint | Method | Description |
|--------|----------|--------|-------------|
| `request_status_push` | `POST /device-v2/{id}/command/status` | `RestClient.request_status_push` | Acked but **does NOT trigger MQTT push** |

**Important:** The documented REST endpoint is acknowledged but does not cause the player to publish fresh status. Use `YotoClient.request_status_push(id)` (which routes through MQTT `command/status/request`) instead.

### 5.5 Card Library

| Method | Endpoint | Method | Description |
|--------|----------|--------|-------------|
| `get_card_library` | `GET /card/family/library` | `YotoClient.update_library()` | Card metadata list |
| `get_card_detail` | `GET /card/{cardId}` | `YotoClient.update_card_detail(id)` | Chapters + tracks |
| `get_card_groups` | `GET /card/family/library/groups` | `YotoClient.update_groups()` | User-defined groups (top-level JSON array) |

**Library response shape:**
```json
{
  "cards": [
    {
      "cardId": "iYIMF",
      "card": {
        "title": "Ladybird Audio Adventures - Outer Space",
        "metadata": {
          "description": "...",
          "author": "Ladybird Audio Adventures",
          "stories": "stories",
          "cover": {
            "imageL": "https://card-content.yotoplay.com/yoto/pub/...",
            "seriesorder": 4,
            "seriestitle": "Ladybird Audio Adventures Volume 1"
          }
        }
      }
    }
  ]
}
```

**Card detail shape:**
```json
{
  "card": {
    "content": {
      "chapters": [
        {
          "key": "01-INT",
          "display": { "icon16x16": "https://..." },
          "title": "Introduction",
          "duration": 349,
          "tracks": [
            {
              "key": "01-INT",
              "display": { "icon16x16": "https://..." },
              "title": "Introduction",
              "duration": 349,
              "format": "aac",
              "channels": "mono",
              "type": "audio",
              "trackUrl": "https://secure-media.yotoplay.com/yoto/..."
            }
          ]
        }
      ]
    }
  }
}
```

**Groups response shape:**
```json
[
  {
    "id": "g1",
    "name": "Bedtime",
    "familyId": "fam1",
    "imageId": "img1",
    "imageUrl": "https://example/img.png",
    "createdAt": "2024-01-02T03:04:05Z",
    "lastModifiedAt": "2024-02-03T04:05:06Z",
    "items": [
      { "contentId": "cardA", "addedAt": "2024-01-02T03:04:05Z" },
      { "contentId": "cardB", "addedAt": "2024-01-03T03:04:05Z" }
    ]
  }
]
```

---

## 6. MQTT Topics & Commands

**Broker:** `aqrphjqbp3u2z-ats.iot.eu-west-2.amazonaws.com:443`  
**Transport:** WebSocket + TLS  
**Auth:** Username=`_?x-amz-customauthorizer-name=PublicJWTAuthorizer`, Password=access_token  
**Keepalive:** 60s  
**Client ID prefix:** `YOTOAPI{uuid}`

### 6.1 Subscribed Topics

For each player, the library subscribes to:
- `device/{id}/data/events` — real-time playback events (pushed spontaneously)
- `device/{id}/data/status` — **never** pushed spontaneously; only after `command/status/request`

### 6.2 Command Topics (publish)

| Command | Topic | Payload |
|---------|-------|---------|
| Play card | `device/{id}/command/card/start` | `{"uri":"https://yoto.io/{card_id}","chapterKey":"...","trackKey":"...","secondsIn":N,"cutOff":N}` |
| Pause | `device/{id}/command/card/pause` | *(empty)* |
| Resume | `device/{id}/command/card/resume` | *(empty)* |
| Stop | `device/{id}/command/card/stop` | *(empty)* |
| Set volume | `device/{id}/command/volume/set` | `{"volume":N}` (0-16 raw, mapped from 0-100%) |
| Sleep timer | `device/{id}/command/sleep-timer/set` | `{"seconds":N}` |
| Set ambients | `device/{id}/command/ambients/set` | `{"r":N,"g":N,"b":N}` |
| Restart | `device/{id}/command/reboot` | *(empty)* |
| Request events | `device/{id}/command/events/request` | *(empty)* |
| Request status | `device/{id}/command/status/request` | *(empty)* |

### 6.3 Event Payload (`data/events`)

```json
{
  "eventUtc": 1717699200,
  "cardId": "iYIMF",
  "chapterKey": "01-INT",
  "chapterTitle": "Introduction",
  "trackKey": "01-INT",
  "trackTitle": "Introduction",
  "trackLength": 349,
  "position": 42,
  "source": "remote",
  "playbackStatus": "playing",
  "repeatAll": false,
  "streaming": false,
  "volume": 8,
  "volumeMax": 16,
  "sleepTimerSeconds": 600,
  "sleepTimerActive": true,
  "playbackWait": false,
  "requestId": "..."
}
```

**Mapped fields → `PlaybackEvent`:**
| Raw key | Model field | Coercer |
|---------|-------------|---------|
| `eventUtc` | `event_utc` | `int` |
| `cardId` | `card_id` | `str` ( `"none"` → `None`) |
| `chapterKey` | `chapter_key` | `str` |
| `chapterTitle` | `chapter_title` | `str` |
| `trackKey` | `track_key` | `str` |
| `trackTitle` | `track_title` | `str` |
| `trackLength` | `track_length` | `int` |
| `position` | `position` | `int` |
| `source` | `source` | `str` |
| `playbackStatus` | `playback_status` | `PlaybackStatus` enum |
| `repeatAll` | `repeat_all` | `bool` |
| `streaming` | `streaming` | `bool` |
| `volume` | `volume` | `int` (raw 0-16) |
| `volumeMax` | `volume_max` | `int` |
| `sleepTimerSeconds` | `sleep_timer_seconds` | `int` |
| `sleepTimerActive` | `sleep_timer_active` | `bool` |
| `playbackWait` | `playback_wait` | `bool` |
| `requestId` | `request_id` | `str` |

### 6.4 Status Payload (`data/status`)

```json
{
  "status": {
    "activeCard": "none",
    "ssid": "MyWiFi",
    "wifiStrength": -45,
    "nightlightMode": "off",
    "batteryLevel": 85,
    "volume": 100,
    "userVolume": 50,
    "als": 120,
    "freeDisk": 1234567890,
    "totalDisk": 16000000000,
    "upTime": 3600,
    "utcTime": 1717699200,
    "utcOffset": 3600,
    "dnowBrightness": 80,
    "charging": 0,
    "headphones": 0,
    "bluetoothHp": 0,
    "bgDownload": 1,
    "powerSrc": 0,
    "cardInserted": 0,
    "day": 1,
    "temp": "24:18"
  }
}
```

**Mapped fields → `PlayerStatus`:**
| Raw key | Model field | Coercer |
|---------|-------------|---------|
| `activeCard` | `active_card` | `str` (`"none"` → `None`) |
| `ssid` | `network_ssid` | passthrough |
| `wifiStrength` | `wifi_strength` | `int` |
| `nightlightMode` | `nightlight_mode` | passthrough |
| `batteryLevel` | `battery_level_percentage` | `int` |
| `volume` | `system_volume_percentage` | `int` |
| `userVolume` | `user_volume_percentage` | `int` |
| `als` | `ambient_light_sensor_reading` | `int` |
| `freeDisk` | `free_disk_space_bytes` | `int` |
| `totalDisk` | `total_disk_space_bytes` | `int` |
| `upTime` | `uptime` | `int` |
| `utcTime` | `utc_time` | `int` |
| `utcOffset` | `utc_offset_seconds` | `int` |
| `dnowBrightness` | `current_display_brightness` | `int` |
| `charging` | `is_charging` | `bool` (0/1) |
| `headphones` | `is_audio_device_connected` | `bool` (0/1) |
| `bluetoothHp` | `is_bluetooth_audio_connected` | `bool` (0/1) |
| `bgDownload` | `is_background_download_active` | `bool` (0/1) |
| `powerSrc` | `power_source` | `PowerSource` enum |
| `cardInserted` | `card_insertion_state` | `CardInsertionState` enum |
| `day` | `day_mode` | `DayMode` enum |
| `temp` | `battery_temperature`, `temperature_celcius` | `parse_temp_pair` |

---

## 7. Data Models

### 7.1 Device (immutable identity)

```python
@dataclass(frozen=True)
class Device:
    device_id: str
    name: str
    description: Optional[str] = None
    device_type: Optional[str] = None       # SKU: "minie", "v3e"
    device_family: Optional[str] = None     # "mini", "v1", "v2", "v3"
    device_group: Optional[str] = None
    generation: Optional[str] = None        # "gen3"
    form_factor: Optional[str] = None       # "mini", "standard"
    release_channel: Optional[str] = None   # "general", "internal"
    has_user_given_name: bool = False
```

### 7.2 YotoPlayer (aggregate)

```python
@dataclass
class YotoPlayer:
    device: Device
    info: PlayerInfo          # settings + hardware
    status: PlayerStatus      # runtime telemetry
    last_event: PlaybackEvent # live playback state

    # Data freshness signals
    devices_refreshed_at: Optional[datetime] = None
    info_refreshed_at: Optional[datetime] = None
    status_refreshed_at: Optional[datetime] = None
    last_event_received_at: Optional[datetime] = None

    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def model(self) -> str:  # "Yoto Mini" or "Yoto Player"
```

### 7.3 PlayerInfo

```python
@dataclass
class PlayerInfo:
    device_id: str
    name: Optional[str] = None
    firmware_version: Optional[str] = None
    pop_code: Optional[str] = None
    activation_pop_code: Optional[str] = None
    release_channel_id: Optional[str] = None
    device_type: Optional[str] = None
    device_family: Optional[str] = None
    device_group: Optional[str] = None
    mac: Optional[str] = None
    geo_timezone: Optional[str] = None
    error_code: Optional[str] = None
    config: PlayerConfig = field(default_factory=PlayerConfig)
```

### 7.4 PlayerConfig

```python
@dataclass
class PlayerConfig:
    # Day mode
    day_time: Optional[time] = None
    day_display_brightness_auto: Optional[bool] = None
    day_display_brightness: Optional[int] = None
    day_ambient_colour: Optional[str] = None
    day_max_volume_limit: Optional[int] = None
    day_yoto_daily: Optional[str] = None
    day_yoto_radio: Optional[str] = None
    day_sounds_off: Optional[bool] = None

    # Night mode
    night_time: Optional[time] = None
    night_display_brightness_auto: Optional[bool] = None
    night_display_brightness: Optional[int] = None
    night_ambient_colour: Optional[str] = None
    night_max_volume_limit: Optional[int] = None
    night_yoto_daily: Optional[str] = None
    night_yoto_radio: Optional[str] = None
    night_sounds_off: Optional[bool] = None

    # Display + audio
    clock_face: Optional[str] = None
    hour_format: Optional[int] = None          # 12 or 24
    bluetooth_enabled: Optional[bool] = None
    bt_headphones_enabled: Optional[bool] = None
    headphones_volume_limited: Optional[bool] = None
    repeat_all: Optional[bool] = None
    shutdown_timeout: Optional[int] = None     # seconds
    display_dim_timeout: Optional[int] = None  # seconds
    display_dim_brightness: Optional[int] = None
    locale: Optional[str] = None
    timezone: Optional[str] = None
    system_volume: Optional[int] = None
    volume_level: Optional[str] = None         # "safe" etc.
    log_level: Optional[str] = None            # "error", "none"
    show_diagnostics: Optional[bool] = None
    pause_volume_down: Optional[bool] = None
    pause_power_button: Optional[bool] = None

    alarms: List[Alarm] = field(default_factory=list)
```

### 7.5 Alarm

```python
@dataclass
class Alarm:
    days_enabled: Optional[str] = None   # "1111100"
    enabled: Optional[bool] = None
    time: Optional[time] = None
    sound_id: Optional[str] = None
    volume: Optional[int] = None
```

**Wire format:** `days_enabled,HH:MM,sound_id,,,volume,enabled_int`

### 7.6 PlayerStatus

```python
@dataclass
class PlayerStatus:
    device_id: str
    is_online: Optional[bool] = None
    updated_at: Optional[datetime] = None
    uptime: Optional[int] = None
    utc_time: Optional[int] = None
    utc_offset_seconds: Optional[int] = None

    battery_level_percentage: Optional[int] = None
    battery_temperature: Optional[int] = None
    is_charging: Optional[bool] = None
    power_source: Optional[PowerSource] = None

    network_ssid: Optional[str] = None
    wifi_strength: Optional[int] = None
    average_download_speed_bytes_second: Optional[int] = None
    is_background_download_active: Optional[bool] = None

    free_disk_space_bytes: Optional[int] = None
    total_disk_space_bytes: Optional[int] = None

    active_card: Optional[str] = None
    card_insertion_state: Optional[CardInsertionState] = None

    system_volume_percentage: Optional[int] = None
    user_volume_percentage: Optional[int] = None
    is_audio_device_connected: Optional[bool] = None
    is_bluetooth_audio_connected: Optional[bool] = None

    nightlight_mode: Optional[str] = None
    day_mode: Optional[DayMode] = None
    ambient_light_sensor_reading: Optional[int] = None
    temperature_celcius: Optional[int] = None
    current_display_brightness: Optional[int] = None
```

### 7.7 Enums

```python
class PowerSource(IntEnum):
    BATTERY = 0
    V2_DOCK = 1
    USB_C = 2
    QI_DOCK = 3

class CardInsertionState(IntEnum):
    NONE = 0
    PHYSICAL = 1
    REMOTE = 2
    STREAMING = 3   # Undocumented; observed during Yoto Radio

class DayMode(IntEnum):
    UNKNOWN = -1
    NIGHT = 0
    DAY = 1

class PlaybackStatus(str, Enum):
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
```

### 7.8 PlaybackEvent

```python
@dataclass
class PlaybackEvent:
    player_id: str
    event_utc: Optional[int] = None
    card_id: Optional[str] = None
    chapter_key: Optional[str] = None
    chapter_title: Optional[str] = None
    track_key: Optional[str] = None
    track_title: Optional[str] = None
    track_length: Optional[int] = None
    position: Optional[int] = None
    source: Optional[str] = None
    playback_status: Optional[PlaybackStatus] = None
    repeat_all: Optional[bool] = None
    streaming: Optional[bool] = None
    volume: Optional[int] = None          # Raw 0-16
    volume_max: Optional[int] = None      # User cap (0-16)
    sleep_timer_seconds: Optional[int] = None
    sleep_timer_active: Optional[bool] = None
    playback_wait: Optional[bool] = None
    request_id: Optional[str] = None

    @property
    def volume_percentage(self) -> Optional[float]:  # 0.0-1.0 (volume/16)
```

### 7.9 Card / Chapter / Track

```python
@dataclass
class Card:
    id: str
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    author: Optional[str] = None
    cover_image_large: Optional[str] = None
    series_title: Optional[str] = None
    series_order: Optional[int] = None
    chapters: dict[str, Chapter] = field(default_factory=dict)

@dataclass
class Chapter:
    key: str
    icon: Optional[str] = None
    title: Optional[str] = None
    duration: Optional[int] = None
    tracks: dict[str, Track] = field(default_factory=dict)

@dataclass
class Track:
    key: str
    icon: Optional[str] = None
    title: Optional[str] = None
    duration: Optional[int] = None
    format: Optional[str] = None
    channels: Optional[str] = None
    trackUrl: Optional[str] = None
    type: Optional[str] = None
```

### 7.10 Group

```python
@dataclass
class Group:
    id: str
    name: Optional[str] = None
    family_id: Optional[str] = None
    image_id: Optional[str] = None
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None
    last_modified_at: Optional[datetime] = None
    card_ids: list[str] = field(default_factory=list)
```

---

## 8. YotoClient Public API

### 8.1 Construction & Lifecycle

```python
async with YotoClient(client_id="...") as client: ...

# Or with external session (HA-style):
client = YotoClient(session=my_aiohttp_session)
client.token = Token(access_token=..., refresh_token=...)
```

| Method | Returns | Description |
|--------|---------|-------------|
| `close()` | `None` | Tear down MQTT + session |

### 8.2 Auth

| Method | Returns | Description |
|--------|---------|-------------|
| `set_refresh_token(str)` | `None` | Initialize token from refresh token |
| `device_code_flow_start()` | `dict` | Start device-code flow |
| `device_code_flow_complete(auth_result)` | `Token` | Poll for token |
| `check_and_refresh_token()` | `Token` | Refresh if < 1h to expiry |

### 8.3 Inventory Refresh

| Method | Returns | Description |
|--------|---------|-------------|
| `update_player_list()` | `None` | `GET /devices/mine` → `self.players` |
| `update_player_info(id)` | `PlayerInfo` | `GET /config` → info + online |
| `update_all_player_info()` | `None` | Parallel refresh for all players |
| `refresh()` | `None` | `update_player_list()` + `update_all_player_info()` |
| `update_player_status(id)` | `PlayerStatus` | `GET /status` (with fallback) |

### 8.4 Library

| Method | Returns | Description |
|--------|---------|-------------|
| `update_library()` | `None` | Populate `self.library` |
| `update_card_detail(id)` | `None` | Populate chapters/tracks on card |
| `update_groups()` | `None` | Populate `self.groups` |

### 8.5 Settings Writes

| Method | Returns | Description |
|--------|---------|-------------|
| `set_player_config(id, **fields)` | `None` | `PUT /config` with typed kwargs |
| `set_alarms(id, alarms)` | `None` | Replace full alarm list |
| `set_alarm_enabled(id, index, enabled)` | `None` | Toggle one alarm (R-M-W) |

**Valid `set_player_config` kwargs (Python types):**
- Time fields: `day_time`, `night_time` → `datetime.time`
- Brightness pairs: `day_display_brightness_auto` / `day_display_brightness`, `night_display_brightness_auto` / `night_display_brightness`
- Int fields: `day_max_volume_limit`, `night_max_volume_limit`, `shutdown_timeout`, `display_dim_timeout`, `display_dim_brightness`, `hour_format`, `system_volume`
- Bool fields: `day_sounds_off`, `night_sounds_off`, `bluetooth_enabled`, `repeat_all`, `show_diagnostics`, `pause_volume_down`, `pause_power_button`
- Str fields: `day_ambient_colour`, `night_ambient_colour`, `clock_face`, `locale`, `timezone`, `volume_level`, `log_level`, `day_yoto_daily`, `day_yoto_radio`, `night_yoto_daily`, `night_yoto_radio`
- Bool passthrough: `bt_headphones_enabled`, `headphones_volume_limited`

### 8.6 Player Commands (MQTT)

| Method | Returns | Description |
|--------|---------|-------------|
| `play_card(id, card_id, *, seconds_in, cutoff, chapter_key, track_key)` | `None` | Play card with optional seek/trim |
| `pause(id)` | `None` | Pause playback |
| `resume(id)` | `None` | Resume playback |
| `stop(id)` | `None` | Stop playback |
| `set_volume(id, volume)` | `None` | 0-100 percentage (clamped to `volume_max`) |
| `set_sleep_timer(id, seconds)` | `None` | Set sleep timer |
| `set_ambients(id, r, g, b)` | `None` | Set ambient light color |
| `restart(id)` | `None` | Reboot player |
| `request_status_push(id)` | `None` | MQTT `command/status/request` |
| `seek(id, position)` | `None` | Seek in current card |
| `next_track(id)` | `None` | Skip to next track |
| `previous_track(id)` | `None` | Skip to previous track |

### 8.7 MQTT Lifecycle

| Method | Returns | Description |
|--------|---------|-------------|
| `connect_events(ids, on_update, on_disconnect)` | `None` | Subscribe to MQTT for players |
| `disconnect_events()` | `None` | Close MQTT connection |
| `reconnect_events()` | `None` | Disconnect + refresh token + reconnect |
| `subscribe_player_events(id)` | `None` | Add player to subscription set |
| `unsubscribe_player_events(id)` | `None` | Remove player from subscription set |
| `is_mqtt_connected` | `bool` | Property |

---

## 9. Error Hierarchy

```
YotoError (base)
├── AuthenticationError    # 401, expired token, bad device code
├── YotoAPIError           # REST transport, HTTP non-2xx, JSON parse
│   └── status_code: Optional[int]
└── YotoMQTTError          # MQTT broker, aiomqtt errors
```

---

## 10. Constants & Mappings

### 10.1 Volume Mapping

Yoto hardware uses a 0-16 raw volume scale. The library maps 0-100% user volume to this table:

```python
VOLUME_MAPPING_INVERTED = [
    0, 7, 13, 19, 25, 32, 38, 44, 50, 57, 63, 69, 75, 82, 88, 94, 100
]
```

`set_volume(50)` → finds closest index (8) → sends `"volume": 8`.

### 10.2 Power Source

```python
POWER_SOURCE = {
    0: "Battery Power",
    1: "Battery Power",   # V2 dock
    2: "USB Power",
    3: "USB Power",       # Qi dock
    4: "USB Power",
    5: "USB Power",
}
```

### 10.3 Light Colors

```python
LIGHT_COLORS = {
    "0x000000": "Off",
    "0x194a55": "On",        # Blue night
    "0x643600": "On Day",
    "0x5a6400": "On Night",
    "0x640000": "Orange Peel",
    "0x602d3c": "Lilac",
    "0x646464": "White",
}
```

### 10.4 Hex Colors (ambient)

```python
HEX_COLORS = {
    "#40bfd9": "Sky Blue",
    "#9eff00": "Apple Green",
    "#f57399": "Lilac",
    "#ff0000": "Tambourine Red",
    "#ff3900": "Orange Peel",
    "#ff8500": "Bumblebee Yellow",
    "#ffb800": "Bumblebee Yellow",
    "#ffffff": "white",
    "#0": "Off",
}
```

---

## 11. Capabilities by Device Family

```python
Capabilities(has_ambient_light: bool)

FAMILY_DEFAULT = "v2"
_CAPABILITIES = {
    "v1":  Capabilities(has_ambient_light=True),
    "v2":  Capabilities(has_ambient_light=True),
    "v3":  Capabilities(has_ambient_light=True),
    "mini": Capabilities(has_ambient_light=False),
}
```

Unknown families fall back to `v2` with a logged warning.

---

## 12. Scripts & Utilities

| Script | Purpose |
|--------|---------|
| `scripts/check_unmapped.py` | Read-only probe: lists API/MQTT fields not yet parsed by the library. Auto-auths via `.env`. |
| `scripts/debug.py` | Rich TUI: pick a device, watch live state, see MQTT diffs. |
| `scripts/probe_mqtt.py` | 30-second MQTT capture → `mqtt_probe.log`. Verifies broker behavior per firmware. |

---

## 13. Type Coercion Strategy

The Yoto API sends loosely typed values. The library normalizes on read:

| Wire type | Python type | Helper |
|-----------|-------------|--------|
| `"16"` | `int` | `as_int` |
| `"true"`, `"1"`, `"yes"` | `bool` | `as_bool` |
| `0`, `1` | `bool` | `as_bool_int` |
| `"none"`, `""` | `None` | `coerce_active_card` |
| `"auto"` / `"100"` | `(bool, int)` | `parse_brightness` |
| `"24:18"` | `(int, int)` | `parse_temp_pair` |
| `"07:30"` | `time` | `parse_hhmm` |
| `"2024-06-06T17:15:00Z"` | `datetime` | `parse_iso` |

On write (`set_player_config`), proper Python types are serialized back to the wire format.

---

## 14. Additional Endpoints (Firmware & APK Discovery)

The following endpoints were discovered through static analysis of the Yoto Player firmware (ESP32 flash dump) and the Yoto Android APK (`yoto_direct.apk`). They are **not yet implemented** in the `yoto_api` Python client but are documented here for completeness.

### 14.1 Public Card API (No Authentication)

These endpoints validate card signatures and return metadata without requiring an OAuth token.

#### `GET /card/{cardId}?p={signature}`

**Auth:** None  
**Source:** Direct testing + Firmware strings

Validates a card's signature and returns content metadata. This is the endpoint the player calls when a card is tapped.

**Parameters:**
- `cardId` (path) — Short card ID (e.g. `1Xgoz`, `iYIMF`)
- `p` (query) — 13-character base62 signature

**Response:**
```json
{
  "isPhysicalCard": true,
  "card": {
    "title": "Card Title",
    "author": "Author Name",
    "contentId": "abc123...",
    "cover": { "imageL": "https://..." },
    "chapters": [...]
  }
}
```

**Key behavior:** `isPhysicalCard` is `true` for any well-formed signature, but `card` is only populated when the signature was originally issued for that `cardId`. Cross-card signature reuse returns `isPhysicalCard: true, card: null`.

---

#### `GET /card/details/{cardId}`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Returns detailed card metadata (similar to `GET /card/{cardId}` but with richer fields).

---

#### `GET /card/resolve/{cardId}?addToFamily={bool}`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Resolves a card ID to full metadata including track URLs. The `addToFamily` parameter auto-adds the card to the user's library.

---

#### `GET /card/s/{shareId}`

**Auth:** None (public) or OAuth Bearer  
**Source:** Firmware strings

Resolves a share link (e.g. `https://share.yoto.co/s/XXXXX`) to card metadata.

---

### 14.2 Card Linking (NFC Write)

These endpoints generate signed URLs for writing to NFC tags.

#### `GET /card/{cardId}/linkUrl?uid={uid}&originalUrl={url}`

**Auth:** Device certificate (X.509 via MQTT context)  
**Source:** Firmware strings

Called by the **player** when a card is inserted and the player needs to validate/link it. The `uid` is the device's unique identifier (7-byte hex), and `originalUrl` is the full URL read from the NFC tag.

---

#### `GET /card/{cardId}/linkUrl/user?uid={uid}&originalUrl={url}`

**Auth:** OAuth Bearer  
**Source:** APK decompilation (`ad/InterfaceC3503c.g()`)

Called by the **Yoto app** during "Link by Phone" flow. The `uid` is the NFC tag's serial number (7-byte hex, no colons), and `originalUrl` is the URL currently on the tag.

**Response:**
```json
{"url": "https://share.yoto.co/p/XXXXX?p=NEW_SIGNATURE"}
```

The returned `url` is written back to the NFC tag via `Ndef.writeNdefMessage()`.

---

### 14.3 Library Management

#### `GET /card/family/library?view=groups`

**Auth:** OAuth Bearer  
**Source:** APK + Direct testing

Returns the user's card library. The `view=groups` parameter may alter the response shape.

---

#### `POST /card/family/library`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Adds a card to the family library.

**Body:**
```json
{"cardId": "iYIMF"}
```

---

#### `DELETE /card/family/library/{cardId}`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Removes a card from the family library.

---

#### `GET /card/library/club`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Returns "club" (subscription) cards.

---

### 14.4 Media Download

#### `GET /card/{cardId}/media/{mediaId}?accel=true&nossl=true`

**Auth:** OAuth Bearer or device certificate  
**Source:** Firmware strings

Returns a presigned URL for downloading audio track content.

**Parameters:**
- `accel` — CDN acceleration flag
- `nossl` — Allow non-SSL connection (for local caching)

---

### 14.5 Device Provisioning (Device Certificate Auth)

These endpoints use the device's embedded X.509 certificate for mutual TLS authentication, not OAuth.

#### `POST /device-v2/provision`

**Auth:** Device certificate  
**Source:** Firmware strings

Provisions a new device during first-time setup.

---

#### `GET /device-v2/provision/verify`

**Auth:** Device certificate  
**Source:** Firmware strings

Verifies that the device has been successfully provisioned.

---

#### `POST /device-v2/popCode`

**Auth:** Device certificate  
**Source:** Firmware strings

Registers a pairing code (the 4-digit code shown on the player's display during setup).

---

#### `GET /device-v2/version`

**Auth:** Device certificate  
**Source:** Firmware strings

Checks for firmware OTA updates. Returns:

```json
{
  "firmwareVersion": "4.2.1",
  "firmwareDownloadUrl": "https://cdn.yotoplay.com/firmware/4.2.1/yoto_mini.bin"
}
```

This is the endpoint used by the player's native OTA subsystem. See [OTA_GUIDE.md](https://github.com/yackorder/yoto-fingerprint/blob/main/docs/OTA_GUIDE.md) for full details.

---

#### `GET /device-v2/config?shortcuts=true`

**Auth:** Device certificate  
**Source:** Firmware strings

Device-side configuration fetch. May return a different shape than the user-authenticated `GET /device-v2/{id}/config`.

---

#### `POST /device-v2/recondition`

**Auth:** Device certificate  
**Source:** Firmware strings

Device reconditioning / reset endpoint.

---

### 14.6 Player Commands (REST)

#### `POST /device-v2/{deviceId}/command/card-link`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Links a card to a player via REST (alternative to MQTT).

**Body:**
```json
{
  "cardId": "iYIMF",
  "deviceId": "abc123"
}
```

---

#### `POST /device/{deviceId}/command/activity-start`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Legacy v1 activity start command.

---

### 14.7 Content Store

#### `GET /content/cardlists`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Returns the Yoto Store card catalog.

---

#### `DELETE /content/{cardId}`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Deletes content (likely admin/internal).

---

### 14.8 User & Family

#### `GET /user/family/mine`

**Auth:** OAuth Bearer  
**Source:** Firmware strings

Returns family members associated with the authenticated account.

---

### 14.9 Sync Service

**Base URL:** `https://sync.api.yotoplay.com`

These endpoints use a separate subdomain and device certificate auth.

#### `GET /next?accel=true`

**Auth:** Device certificate  
**Source:** Firmware strings

Content sync coordination. Returns the next batch of content to download.

---

#### `GET /recache/`

**Auth:** Device certificate  
**Source:** Firmware strings

Triggers a content recache / refresh.

---

### 14.10 Endpoint Summary Matrix

| Endpoint | Method | Auth | Source | Status |
|----------|--------|------|--------|--------|
| `/card/{id}?p=` | GET | None | Direct test | ✅ Confirmed |
| `/card/{id}?addToFamily=true` | GET | OAuth | Direct test | ✅ Confirmed |
| `/card/details/{id}` | GET | OAuth | Firmware | 🔍 Discovered |
| `/card/resolve/{id}` | GET | OAuth | Firmware | 🔍 Discovered |
| `/card/{id}/linkUrl` | GET | Device cert | Firmware | 🔍 Discovered |
| `/card/{id}/linkUrl/user` | GET | OAuth | APK | ✅ Confirmed |
| `/card/family/library` | POST | OAuth | Firmware | 🔍 Discovered |
| `/card/family/library/{id}` | DELETE | OAuth | Firmware | 🔍 Discovered |
| `/card/library/club` | GET | OAuth | Firmware | 🔍 Discovered |
| `/card/s/{id}` | GET | Public | Firmware | 🔍 Discovered |
| `/card/{id}/media/{mid}` | GET | OAuth/Device | Firmware | 🔍 Discovered |
| `/device-v2/provision` | POST | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/provision/verify` | GET | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/popCode` | POST | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/version` | GET | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/config?shortcuts=true` | GET | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/recondition` | POST | Device cert | Firmware | 🔍 Discovered |
| `/device-v2/{id}/command/card-link` | POST | OAuth | Firmware | 🔍 Discovered |
| `/device/{id}/command/activity-start` | POST | OAuth | Firmware | 🔍 Discovered |
| `/content/cardlists` | GET | OAuth | Firmware | 🔍 Discovered |
| `/content/{id}` | DELETE | OAuth | Firmware | 🔍 Discovered |
| `/user/family/mine` | GET | OAuth | Firmware | 🔍 Discovered |
| `sync.api.yotoplay.com/next` | GET | Device cert | Firmware | 🔍 Discovered |
| `sync.api.yotoplay.com/recache` | GET | Device cert | Firmware | 🔍 Discovered |

**Legend:** ✅ = Live tested and confirmed working. 🔍 = Discovered via static analysis (firmware/APK strings) but not live-tested.

---

## 15. Test Coverage Summary

| Test file | Focus |
|-----------|-------|
| `tests/test_client.py` | YotoClient behavior: command dispatch, refresh tolerance, MQTT lifecycle, settings writes, event merging, online consolidation |
| `tests/test_models.py` | Player aggregate, status patch merging, volume percentage math, config parsing |
| `tests/test_account.py` | JWT decoding, scope checking |
| `tests/test_capabilities.py` | Family-to-capability mapping |
| `tests/test_mqtt_parser.py` | MQTT payload → typed patches |
| `tests/test_status_adapter.py` | `/config.device.status` fallback parsing |
| `tests/test_utils.py` | Nested dict lookups, volume math |
| `tests/e2e/test_basic.py` | Live REST round-trips |
| `tests/e2e/test_mqtt.py` | Live MQTT connect + message flow |
| `tests/e2e/test_shapes.py` | Response shape validation |
| `tests/e2e/test_writes.py` | Live settings writes |

---

## 15. Migration from 2.x

Key breaking changes in 3.0:
- **Async-only:** `requests` → `aiohttp`, `paho-mqtt` → `aiomqtt`
- **Class rename:** `YotoManager` → `YotoClient`
- **Flat fields → sub-objects:** `player.online` → `player.status.is_online`
- **Settings:** `set_player_config(device_id, **fields)` with proper Python types (`datetime.time`, `int`, `bool`)
- **Alarms:** `set_alarm` removed → `set_alarms` (full list) or `set_alarm_enabled` (toggle one)
- **Family removed:** `update_family()` gone; use `get_account_id(token.access_token)`
- **Scope no longer required:** `family:device-status:view` optional; lib falls back to `/config`

See `MIGRATION_3.md` for full details.

---

## 16. Known Undocumented Behaviors

1. **`cardInsertionState: 3`** — Observed on MQTT when Yoto Radio (or other streaming) is playing. Not in Yoto's official API docs.
2. **`POST /command/status` acked but silent** — The documented REST endpoint does not trigger an MQTT status push. Only MQTT `command/status/request` works.
3. **`data/status` never spontaneous** — The firmware only publishes status in response to explicit requests.
4. **`device.status.temp`** — Format is `"battery:device"` °C string; either side can be `"0"`, `"notSupported"`, or empty.
5. **`ambientColour` asymmetry** — The day ambient color maps to the unprefixed `ambientColour` API key; night gets `nightAmbientColour`.
6. **`maxVolumeLimit` asymmetry** — Same pattern: day → `maxVolumeLimit`, night → `nightMaxVolumeLimit`.

---

## 17. Public Exports (`yoto_api.__all__`)

```python
__all__ = [
    "Alarm",
    "AuthenticationError",
    "Capabilities",
    "Card",
    "CardInsertionState",
    "Chapter",
    "DayMode",
    "Device",
    "EventPatch",
    "Group",
    "HEX_COLORS",
    "LIGHT_COLORS",
    "POWER_SOURCE",
    "PlaybackEvent",
    "PlaybackStatus",
    "PlayerConfig",
    "PlayerInfo",
    "PlayerStatus",
    "PowerSource",
    "StatusPatch",
    "Token",
    "Track",
    "VOLUME_MAPPING_INVERTED",
    "YotoAPIError",
    "YotoClient",
    "YotoError",
    "YotoMQTTError",
    "YotoPlayer",
    "caps_for",
    "get_account_id",
    "has_scope",
]
```

---

*This document was generated by exhaustive source-code analysis of `cdnninja/yoto_api` v3.2.0. It covers every public class, method, REST endpoint, MQTT topic, data model, constant, and script in the repository.*
