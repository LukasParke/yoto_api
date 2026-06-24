# Code Context

Planning brief for building a Home Assistant custom integration around the existing async Python `yoto_api` library. Local repository context only.

## Files Retrieved

1. `README.md` (lines 1-210) - quickstart, HA-style external session pattern, public method examples, MQTT-vs-REST behavior notes.
2. `API_REFERENCE.md` (lines 1-25, 152-321, 398-1007) - local enumeration of dependencies, endpoints, MQTT topics, models, public API, constants, scripts, coercion strategy.
3. `setup.py` (lines 17-45) and `requirements.txt` (lines 1-2) - package metadata, Python support, runtime dependencies.
4. `yoto_api/__init__.py` (lines 1-65) - public exports available to an integration.
5. `yoto_api/client.py` (lines 144-218) - `YotoClient` construction, external session ownership, token refresh/reconnect.
6. `yoto_api/client.py` (lines 219-397) - inventory/config/status/library/group refresh methods.
7. `yoto_api/client.py` (lines 400-480) - REST settings writes and alarm write constraints.
8. `yoto_api/client.py` (lines 492-727) - MQTT player commands, MQTT lifecycle, patch merge behavior.
9. `yoto_api/auth.py` (lines 24-151) - Auth0 device-code flow, polling, refresh-token flow.
10. `yoto_api/rest/endpoints.py` (lines 1-29) - REST/Auth URL constants.
11. `yoto_api/rest/client.py` (lines 44-177) - REST operations and `/status` fallback decision.
12. `yoto_api/rest/client.py` (lines 235-491) - known response keys and parsers for device/config/status.
13. `yoto_api/rest/requests.py` (lines 13-37) - alarm wire format encoding.
14. `yoto_api/mqtt/client.py` (lines 40-143, 145-207, 219-333) - broker config, connection lifecycle, status push, command topics, reconnect loop.
15. `yoto_api/mqtt/parser.py` (lines 31-212) - topic parser and MQTT `data/events` / `data/status` field mappings.
16. `yoto_api/models/player.py` (lines 11-51), `models/device.py` (lines 5-24), `models/info.py` (lines 7-23), `models/config.py` (lines 6-67), `models/status.py` (lines 7-77), `models/event.py` (lines 9-85) - core dataclasses/enums.
17. `yoto_api/Card.py` (lines 1-61), `Group.py` (lines 1-25), `Token.py` (lines 1-17) - card/group/token entities.
18. `yoto_api/account.py` (lines 1-40), `capabilities.py` (lines 1-45), `status_adapter.py` (lines 1-98), `_coerce.py` (lines 1-131), `const.py` (lines 1-68), `exceptions.py` (lines 1-32) - helpers, capability matrix, coercion and errors.
19. `tests/test_client.py` (lines 1-762) - facade behavior, writes, MQTT lifecycle, online consolidation, group handling.
20. `tests/test_mqtt_parser.py` (lines 1-112), `test_status_adapter.py` (lines 1-86), `test_models.py` (lines 1-148), `test_account.py` (lines 1-53), `test_capabilities.py` (lines 1-27) - unit coverage for parsing/model constraints.
21. `tests/e2e/conftest.py` (lines 1-143), `test_basic.py` (lines 1-139), `test_mqtt.py` (lines 1-110), `test_shapes.py` (lines 1-260), `test_writes.py` (lines 1-71) - opt-in real API tests and live-shape assertions.
22. `scripts/check_unmapped.py` (lines 1-235), `scripts/debug.py` (lines 1-180), `scripts/probe_mqtt.py` (lines 1-242) - local diagnostic/probe tools and MQTT behavior notes.
23. `yoto-ha/` - currently empty; no HA integration scaffold exists yet.

## Key Code

### Package/dependency fingerprint

- Package/export is `yoto_api`; setup version is `3.2.0`, Python `>=3.10`, typed via `py.typed` (`setup.py` lines 20, 38-44).
- Runtime dependencies are only `aiohttp` and `aiomqtt` (`requirements.txt` lines 1-2). HA should use its own aiohttp session and install/depend on `yoto_api`; `aiomqtt` comes transitively from the library.
- Public exports include `YotoClient`, `Token`, all models, errors, `get_account_id`, `has_scope`, `caps_for`, constants (`yoto_api/__init__.py` lines 1-65).

### HA-friendly construction/session ownership

`YotoClient` is designed for HA-style external session ownership (`yoto_api/client.py` lines 144-185): pass `session=async_get_clientsession(hass)` so `client.close()` tears down MQTT but does not close HA's shared aiohttp session. Construct/use it on the running event loop.

Important fields after construction (`client.py` lines 156-173):

```python
self._owns_session = session is None
self._session = session or aiohttp.ClientSession()
self._auth = Auth(self._session, client_id=client_id)
self._rest = RestClient(self._session)
self.token = None
self.players = {}
self.library = {}
self.groups = {}
```

### Authentication flow

`Auth` is Auth0 device-code plus refresh-token flow:

- Start device authorization: `POST https://login.yotoplay.com/oauth/device/code` with `audience=https://api.yotoplay.com`, `client_id`, `scope=offline_access` (`auth.py` lines 36-49).
- Poll token: `POST /oauth/token` with device code until ok, `authorization_pending`, `slow_down`, `expired_token`, or timeout (`auth.py` lines 64-122).
- Refresh: `grant_type=refresh_token`; `AuthenticationError` if body contains `error` (`auth.py` lines 126-146).
- `YotoClient.check_and_refresh_token()` refreshes when token is missing, expired, or within 1h of expiry and reconnects MQTT after access-token rotation (`client.py` lines 199-215).
- JWT helpers decode account ID and scopes locally; `has_scope()` fails open on malformed JWTs so REST gets the real 403 (`account.py` lines 10-28).

HA implication: config flow likely needs user-provided Yoto `client_id`, device-code external step/progress, and secure storage of refresh token (plus access token/expiry if desired). Reauth should rerun device-code or refresh-token path when `AuthenticationError` occurs.

### REST capabilities

Endpoint constants (`yoto_api/rest/endpoints.py` lines 3-29):

- API base: `https://api.yotoplay.com`.
- Devices: `GET /device-v2/devices/mine`.
- Config: `GET/PUT /device-v2/{id}/config`.
- Status: `GET /device-v2/{id}/status`.
- REST status command: `POST /device-v2/{id}/command/status`.
- Library: `GET /card/family/library`, `GET /card/{cardId}`, `GET /card/family/library/groups`.

`RestClient` operations (`rest/client.py` lines 58-175):

- `list_devices(token) -> list[(Device, online)]`; online is separated from immutable `Device` and stored on `PlayerStatus.is_online`.
- `get_player_info(token, device_id) -> (PlayerInfo, online)` from `/config`.
- `get_player_status(token, device_id) -> PlayerStatus`: uses `/status` only if JWT has `family:device-status:view`; otherwise reads `/config.device.status`; runtime 403 also falls back (`rest/client.py` lines 95-130).
- `update_settings(token, device_id, payload)` wraps payload as `{"deviceId": id, "config": payload}` (`rest/client.py` lines 134-143).
- Card library/detail/groups read operations (`rest/client.py` lines 161-175).

Response parsers map REST payloads to typed models (`rest/client.py` lines 335-491). The fallback `/config.device.status` parser is in `status_adapter.py` lines 63-98.

### MQTT capabilities

Broker/auth config is hardcoded (`yoto_api/mqtt/client.py` lines 40-47, 255-264):

```python
URL = "aqrphjqbp3u2z-ats.iot.eu-west-2.amazonaws.com"
PORT = 443
KEEPALIVE = 60
AUTH_NAME = "PublicJWTAuthorizer"
# aiomqtt.Client(... username="_?x-amz-customauthorizer-name=PublicJWTAuthorizer",
# password=access_token, transport="websockets", TLS, identifier="YOTOAPI{uuid}")
```

Subscriptions are per player to `device/{id}/data/events` and `device/{id}/data/status` (`mqtt/client.py` lines 308-313; parser shape in `mqtt/parser.py` lines 51-60). Reconnect is automatic after initial success with 1s-60s exponential backoff (`mqtt/client.py` lines 219-253).

Player commands publish over MQTT (`mqtt/client.py` lines 145-205):

- `command/card/start` with `{"uri":"https://yoto.io/{card_id}", ...}`.
- `command/card/pause`, `command/card/resume`, `command/card/stop`.
- `command/volume/set` with raw hardware volume mapped from 0-100% and clamped by `volume_max`.
- `command/sleep-timer/set`.
- `command/ambients/set` with RGB.
- `command/reboot`.
- `command/events/request` and `command/status/request` for fresh state.

Important behavior: `data/events` is pushed in real time, but `data/status` is never spontaneous; request it over MQTT. REST `POST /command/status` is acked but does not trigger MQTT push (`README.md` lines 201-209; `client.py` lines 540-547; `mqtt/client.py` lines 134-141).

### Public facade operations

Use `YotoClient` as the integration boundary:

- Auth/lifecycle: `set_refresh_token`, `device_code_flow_start`, `device_code_flow_complete`, `check_and_refresh_token`, `close` (`client.py` lines 181-215).
- Inventory/coordinator refresh: `update_player_list`, `update_player_info`, `update_all_player_info`, `refresh`, `update_player_status` (`client.py` lines 219-293, 388-397).
- Library/group: `update_library`, `update_card_detail`, `update_groups` (`client.py` lines 297-386).
- Settings writes: `set_player_config`, `set_alarms`, `set_alarm_enabled` (`client.py` lines 400-480).
- Media commands: `play_card`, `pause`, `resume`, `stop`, `set_volume`, `set_sleep_timer`, `set_ambients`, `restart`, `request_status_push`, `seek`, `next_track`, `previous_track` (`client.py` lines 492-603).
- MQTT lifecycle: `connect_events`, `disconnect_events`, `reconnect_events`, `subscribe_player_events`, `unsubscribe_player_events`, `is_mqtt_connected` (`client.py` lines 618-678).

`refresh()` intentionally does not request MQTT status push and stays read-only/idempotent (`client.py` lines 284-290). `update_player_list()` intentionally does not touch MQTT subscriptions (`client.py` lines 219-224; unit guard in `tests/test_client.py` lines 146-166).

### Models/entities available to map into HA

`YotoPlayer` aggregates four stable sub-objects (`models/player.py` lines 11-51; `README.md` lines 57-70):

- `player.device: Device` - immutable identity from `/devices/mine`.
- `player.info: PlayerInfo` - settings, MAC, firmware, config from `/config`.
- `player.status: PlayerStatus` - battery/network/storage/audio/display/online telemetry.
- `player.last_event: PlaybackEvent` - live playback state from MQTT.
- Freshness timestamps: `devices_refreshed_at`, `info_refreshed_at`, `status_refreshed_at`, `last_event_received_at`.

Likely HA entities from existing models:

- `media_player` per `YotoPlayer`: state from `player.last_event.playback_status` (`models/event.py` lines 12-16); media fields from `card_id`, `chapter_title`, `track_title`, `position`, `track_length`, `source`, `streaming` (`models/event.py` lines 23-49); volume from `player.last_event.volume_percentage` (`models/event.py` lines 51-63); commands from facade methods.
- Sensors/binary sensors from `PlayerStatus` (`models/status.py` lines 31-77): battery %, charging, power source, network SSID, wifi dBm, download active, free/total disk, active card, card insertion state, system/user volume %, headphones/Bluetooth audio, nightlight mode, day/night mode, ambient light, device temperature, current display brightness, online.
- Device info/diagnostic fields from `Device` and `PlayerInfo`: name, model, family/type/generation/form factor, firmware, MAC, timezone (`models/device.py` lines 5-24; `models/info.py` lines 7-23).
- Settings entities from `PlayerConfig` (`models/config.py` lines 15-67): day/night times, display brightness auto/value, ambient colors, max volume limits, Yoto Daily/Radio IDs, sounds off, clock face, hour format, Bluetooth flags, repeat all, shutdown/display dim settings, locale/timezone, system volume, diagnostics/pause settings.
- Alarm entities from `Alarm` (`models/config.py` lines 6-12), but write semantics are full-list replacement.
- `light` or config/select entities for ambient/nightlight: `set_ambients(r,g,b)` and config colors; use `caps_for()` because Mini has no ambient light (`capabilities.py` lines 16-45).
- Library/browse-media using `Card`, `Chapter`, `Track`, `Group` for card browsing and `play_card` targets (`Card.py` lines 5-61; `Group.py` lines 1-25).

### Settings/write constraints

- `set_player_config()` accepts only `PlayerConfig` snake_case field names with Python types; `None` values are dropped, unknown names raise, `alarms` kwarg is rejected, brightness auto/value are mutually exclusive (`client.py` lines 400-451; tested in `tests/test_client.py` lines 167-279).
- Times serialize to `HH:MM`, int fields to strings, selected bools to `"1"/"0"` (`client.py` lines 46-63, 88-118).
- Alarms use comma-separated wire format `days_enabled,HH:MM,sound_id,,,volume,enabled_int`; `{"alarms": [...]}` replaces the full list (`rest/requests.py` lines 13-37).
- `set_alarm_enabled()` is read-modify-write and requires `update_player_info(device_id)` first (`client.py` lines 467-480; tests in `tests/test_client.py` lines 334-384).

### Parsing/coercion constraints

- Yoto payloads are loosely typed: ints/bools may be strings or 0/1. `_coerce.py` normalizes and returns `None` on failed coercion rather than crashing (lines 1-131).
- `activeCard`/`cardId` may be the sentinel string `none` or empty string; active status parsing converts it to `None`, while MQTT event merge clears card-scoped fields only when `card_id` is `none`/empty (`_coerce.py` lines 51-55; `client.py` lines 705-716).
- MQTT `data/events` fields are partial patches (`mqtt/parser.py` lines 80-113); `data/status` fields are partial patches (`mqtt/parser.py` lines 119-179). Merge only present/non-`None` status values (`client.py` lines 718-723).
- `PlaybackEvent.volume` is raw 0-16; `set_volume()` takes 0-100 percentage; `volume_percentage` divides by absolute hardware max 16 and is suitable for HA media_player volume (`models/event.py` lines 39-63; `client.py` lines 522-529).
- `temperature_celcius` spelling is preserved in models (`models/status.py` line 74); HA entity naming should correct display name but read the typoed attribute.

### Tests/docs to reuse

- Unit tests cover most non-network behavior; CI ignores e2e (`.github/workflows/ci.yml` lines 1-27, read via repo). Run `pytest tests/ --ignore=tests/e2e` locally.
- E2E tests require `.env` with `YOTO_CLIENT_ID` and optional `YOTO_REFRESH_TOKEN`; they are skipped unless `-m e2e` is explicitly requested (`tests/e2e/conftest.py` lines 1-43, 53-143).
- `tests/e2e/test_shapes.py` is valuable for live API shape drift; it asserts known device families, field types, status fields, and raw response blocks (lines 1-260).
- `scripts/check_unmapped.py` imports known-key sets from parsers and reports new API/MQTT fields (`scripts/check_unmapped.py` lines 1-235).
- `scripts/probe_mqtt.py` notes wildcard topics are denied by the IoT policy and subscribes only to documented per-device topics (`scripts/probe_mqtt.py` lines 201-219).

## Architecture

Suggested HA data flow using existing library:

1. Config flow obtains/stores `client_id` and refresh token via Auth0 device-code flow (`YotoClient.device_code_flow_start/complete`).
2. On setup, create one `YotoClient` per config entry with HA aiohttp session, hydrate `client.token`, call `check_and_refresh_token()`, then `refresh()`.
3. Build a `DataUpdateCoordinator` around `client.refresh()` for device list + `/config` settings/hardware. Add a separate slower `update_player_status(id)` cycle if dedicated/fallback status fields are needed beyond config.
4. After player list is known, call `connect_events(list(client.players), on_update=...)`. In `on_update`, notify HA entities/coordinator listeners from the updated mutable `YotoPlayer` object.
5. Periodically call `client.request_status_push(device_id)` over MQTT for online players if live status fields are desired, because `data/status` is not spontaneous.
6. When REST refresh discovers added/removed devices, call `subscribe_player_events(id)` / `unsubscribe_player_events(id)` explicitly; `update_player_list()` does not alter subscriptions.
7. On unload, call `await client.disconnect_events()` or `await client.close()`; external HA session remains open.

Recommended integration platforms for an MVP:

- `media_player`: playback state, volume, pause/resume/stop/seek/next/previous; optional card play service or browse-media from library.
- `sensor`/`binary_sensor`: battery, charging, online, wifi, storage, temperature, power source, active card, headphones/BT/background download.
- `switch`/`select`/`number`/`time`: a conservative subset of `PlayerConfig` writes.
- Optional later: `light` for ambient command/config where `caps_for(device).has_ambient_light`; alarm entities/services; media browser from library/groups.

## Constraints, Risks, and Reusable Decisions

- Requires a Yoto developer `client_id`; no bundled app client ID is present locally.
- Token refresh may rotate refresh tokens; HA must persist updated tokens after successful refresh/device-code completion.
- MQTT commands require MQTT connection; methods raise `YotoError`/`YotoMQTTError` if not connected (`client.py` lines 609-614, 540-554).
- `data/status` needs explicit MQTT status request; REST status command is not sufficient.
- `/status` scope may be absent; code already falls back to `/config.device.status`, which is a different/shorter firmware-shaped payload.
- REST/API rate limits are not documented locally; choose conservative coordinator intervals and avoid fetching card details for the whole library at startup.
- `next_track`/`previous_track` may fetch card detail on demand if current card details are missing (`client.py` lines 575-603).
- Settings writes are strict about Python types; HA entity values must convert before calling `set_player_config()`.
- Alarms are full-list replacement; avoid exposing partial alarm edits until the integration has a safe local copy and conflict story.
- Unknown device families fall back to v2 capabilities with a warning (`capabilities.py` lines 21-45); do not hard-fail new hardware.
- Mini has no ambient light capability (`capabilities.py` lines 25-30).
- API is unofficial/reverse-engineered; `API_REFERENCE.md` documents additional discovered endpoints not implemented in `yoto_api` (starts line 1011). Avoid relying on those for the first HA integration unless adding library support.
- `yoto-ha/` is empty; a worker will need to create the full HA custom integration structure.

## Open Questions

1. What `client_id` strategy should the HA integration use: user-provided Yoto developer app ID, project-owned app ID, or import-only refresh token?
2. What config-flow UX is acceptable for the device-code flow in a custom integration (external URL step, polling progress, timeout/retry)?
3. Should MQTT be mandatory for setup, or should REST-only read entities work when MQTT broker connection fails?
4. What polling cadence should be used for `refresh()`, `update_player_status()`, and periodic MQTT `request_status_push()`?
5. Which entities are MVP: media_player + battery/online sensors only, or include settings writes/lights/alarms/library browse from the start?
6. How should refresh-token rotation be persisted after `check_and_refresh_token()` refreshes during normal coordinator updates?
7. How should entity unique IDs be scoped: account ID from `get_account_id(access_token)` plus device ID, or device ID alone?
8. Should card library/groups be loaded at startup, on demand for browse media, or only when next/previous requires details?
9. How should unavailable/offline players be represented when REST says offline but stale MQTT playback fields remain?

## Start Here

Open `yoto_api/client.py` first. It is the integration boundary: construction/session ownership, auth token refresh, REST refresh, MQTT lifecycle, commands, and merge semantics all live there. Then open `yoto_api/models/player.py`, `models/status.py`, `models/event.py`, and `models/config.py` to map HA entities.

## Supervisor coordination

No supervisor decision was needed during scouting. The main decisions are the open questions above, especially `client_id` strategy, config-flow UX, and MQTT/polling policy.
