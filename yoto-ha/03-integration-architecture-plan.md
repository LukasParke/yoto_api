# Implementation Plan

## Goal
Create a HACS-installable Home Assistant custom integration named `yoto` that uses the existing async `yoto_api.YotoClient` library for authentication, player control, MQTT events, REST polling, entities, actions, tests, and releases.

## Assumptions and Open Decisions
- `/home/luke/Documents/GitHub/yoto-api/context.md` was not present, so this plan is based on repository inspection (`README.md`, `API_REFERENCE.md`, `yoto_api/`, and tests).
- The HA integration should not fork or duplicate the API client; it should depend on the PyPI package `yoto_api` and use only public exports such as `YotoClient`, `Token`, models, exceptions, and `caps_for`.
- Assume each user supplies their own Yoto OAuth client ID from `https://yoto.dev`; do not ship a shared client ID unless Yoto explicitly approves that model.
- Assume `yoto-ha/` is the future HA integration project root. If the same Git repository is used for HACS, make `yoto-ha/` a release artifact or split it to a standalone repository because HACS expects `custom_components/yoto` at repository root.
- Open decision: exact HA minimum version. Plan for a modern release that supports config-entry `runtime_data`, async platform forwarding, current media-player enums, and diagnostics; validate before coding.
- Open decision: whether MVP should expose all editable Yoto settings as entities. Plan starts conservative and marks risky/noisy settings disabled by default.
- New user requirement: remote media playback/control, scheduled day/night volume limits, and scene/script-friendly presets such as “set volume to 50% and play Yoto Daily” are MVP goals. Native queue/playlist management is out of scope; the goal is app-like remote item playback using the same practical API behavior as the official app.

## Proposed `custom_components/yoto` Layout

```text
yoto-ha/
├── custom_components/yoto/
│   ├── __init__.py              # setup/unload, runtime data, services lifecycle
│   ├── manifest.json            # HA metadata, yoto_api dependency, config_flow
│   ├── const.py                 # domain, platforms, options, defaults, keys
│   ├── config_flow.py           # device-code auth, reauth, options flow
│   ├── coordinator.py           # YotoClient lifecycle, REST polling, MQTT callbacks
│   ├── entity.py                # shared Yoto entity base + device_info helpers
│   ├── media_player.py          # player control and now-playing state
│   ├── sensor.py                # telemetry/status sensors
│   ├── binary_sensor.py         # online/charging/connectivity booleans
│   ├── light.py                 # ambient/nightlight control for capable players
│   ├── switch.py                # simple boolean config controls
│   ├── number.py                # day/night volume limits + later numeric config controls
│   ├── select.py                # enum-like config controls
│   ├── time.py                  # day/night transition time controls
│   ├── button.py                # restart, request status, refresh actions
│   ├── services.py              # domain action registration and target resolution
│   ├── services.yaml            # action schemas/selectors
│   ├── diagnostics.py           # redacted config/player diagnostics
│   ├── strings.json             # config flow/action/entity translations source
│   ├── translations/en.json     # custom integration translations if required
│   └── icons.json               # optional icon overrides
├── tests/components/yoto/        # HA integration tests with fake YotoClient
├── hacs.json                     # HACS metadata when yoto-ha is repo root
├── README.md                     # user install/config/action documentation
├── requirements-dev.txt          # HA test/lint dependencies
└── scripts/package-release.sh    # optional zip/release helper
```

## Tasks

1. **Create integration skeleton and metadata**
   - File: `yoto-ha/custom_components/yoto/manifest.json`
   - Changes: Define `domain: "yoto"`, `name: "Yoto"`, `config_flow: true`, `iot_class: "cloud_push"` (cloud MQTT plus polling), `requirements: ["yoto_api==3.2.0"]` or a validated compatible range, documentation/issue URLs, `version`, and code owners.
   - File: `yoto-ha/custom_components/yoto/const.py`
   - Changes: Add `DOMAIN`, platform tuple, data keys, option names, action field names, preset/media type constants, and defaults (`REST_SCAN_INTERVAL=5 min`, `MQTT_STATUS_INTERVAL=60 s`, `REST_STATUS_INTERVAL=10-15 min`, `LIBRARY_SCAN_INTERVAL=6 h`, `ENABLE_MQTT=true`).
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Add empty async setup stubs ready for later tasks.
   - Acceptance: Home Assistant/hassfest can discover the integration metadata without importing network code.

2. **Implement config flow, device-code authentication, reauth, and options**
   - File: `yoto-ha/custom_components/yoto/config_flow.py`
   - Changes: Implement `ConfigFlow` with `VERSION = 1`:
     - `async_step_user`: ask for `client_id`; create `YotoClient(client_id=..., session=async_get_clientsession(hass))`; call `device_code_flow_start()`.
     - Device-code step: show `verification_uri_complete`/`user_code` and poll `device_code_flow_complete(auth_result)` using HA progress APIs; handle timeout, pending authorization, and authentication errors cleanly.
     - After token is issued, call `check_and_refresh_token()` if needed, compute unique ID with `get_account_id(token.access_token)`, abort/update duplicates, store only `client_id` and `refresh_token` in `entry.data`.
     - `async_step_reauth`: repeat the same auth path and update the existing entry refresh token.
     - `OptionsFlow`: expose `enable_mqtt`, scan intervals, library refresh enablement, and whether diagnostic/noisy entities should be created.
   - File: `yoto-ha/custom_components/yoto/strings.json`
   - Changes: Add form labels, progress messages, error text, reauth text, and options labels.
   - Acceptance: Tests cover successful flow, duplicate account abort, invalid client ID/auth timeout, refresh-token storage, and reauth update without leaking access/refresh tokens.

3. **Create runtime setup/unload and client lifecycle**
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Implement `async_setup_entry` to create one `YotoClient` per config entry using HA's shared `aiohttp` session, set the stored refresh token, create the coordinator, run `async_config_entry_first_refresh()`, start MQTT if enabled, forward platforms, and store runtime data on `entry.runtime_data` or `hass.data[DOMAIN][entry.entry_id]` depending on minimum HA version.
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Implement `async_unload_entry` to unload platforms, unregister per-entry callbacks/tasks, disconnect MQTT, and call `client.close()`.
   - Acceptance: Reloading/unloading the entry closes MQTT and leaves no pending tasks or open client-owned sessions.

4. **Implement the data coordinator and token persistence**
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Add `YotoRuntimeData` and `YotoData` dataclasses plus `YotoDataUpdateCoordinator`:
     - `_async_update_data` calls `client.refresh()` for inventory/config.
     - On first refresh and then on a slower cadence, call `client.update_player_status(device_id)` for each known player.
     - Refresh library/groups on a slow cadence or on demand (`update_library()`, `update_groups()`).
     - Compare player IDs before/after refresh and call `subscribe_player_events()`/`unsubscribe_player_events()` because `YotoClient.update_player_list()` intentionally does not manage MQTT subscriptions.
     - Persist rotated `client.token.refresh_token` with `hass.config_entries.async_update_entry()` whenever it changes.
     - Map `AuthenticationError` to `ConfigEntryAuthFailed`, `YotoAPIError`/`YotoError` to `UpdateFailed` where appropriate.
   - Acceptance: Coordinator tests prove refresh ordering, status cadence, dynamic subscription diffs, token rotation persistence, and auth-failure reauth behavior.

5. **Add MQTT event handling and status-push strategy**
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Implement `async_start_mqtt()` to call `client.connect_events(list(client.players), on_update=..., on_disconnect=...)`. The update callback should call `coordinator.async_set_updated_data(coordinator.build_data_snapshot())` on the HA loop so entities update immediately.
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Treat initial MQTT connection failure as non-fatal for REST-backed sensors; log it, mark MQTT disconnected, and retry in the background or on the next coordinator update.
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Register an `async_track_time_interval` job that calls `client.request_status_push(device_id)` every default 60 seconds while MQTT is connected, because Yoto `data/status` is not pushed spontaneously.
   - Acceptance: Fake MQTT event tests show media-player state changes without polling; unload cancels the periodic status-push job; service commands fail with a clear HA error if MQTT is unavailable.

6. **Create shared entity base and dynamic discovery helpers**
   - File: `yoto-ha/custom_components/yoto/entity.py`
   - Changes: Implement `YotoEntity(CoordinatorEntity)` with `player_id`, `player` lookup, stable unique IDs (`{account_id}_{player_id}_{kind}`), `device_info` using manufacturer `Yoto`, model from `YotoPlayer.model`, firmware from `player.info.firmware_version`, and safe availability behavior when a player is removed or offline.
   - File: `yoto-ha/custom_components/yoto/entity.py`
   - Changes: Add helper for each platform to add entities for existing players and listen for new player IDs from the coordinator.
   - Acceptance: Entity registry tests prove unique IDs are stable across HA restarts and player renames.

7. **Implement the `media_player` platform and remote playback**
   - File: `yoto-ha/custom_components/yoto/media_player.py`
   - Changes: Add one `YotoMediaPlayer` per Yoto player:
     - Map `PlaybackStatus.PLAYING/PAUSED/STOPPED` to HA media states.
     - Expose immediate playback volume from `player.last_event.volume_percentage` and call `client.set_volume(player_id, round(volume_level * 100))`.
     - Implement play/pause/stop, seek, next, previous, and `async_play_media` for `media_content_id`/card ID with optional chapter/track fields handled by the custom `play_card`/`play_preset` actions.
     - Populate title/chapter/track/duration/position from `player.last_event` and optionally enrich card title/cover/author from `client.library`.
     - After playback commands, request a status push when MQTT is connected so the UI updates quickly.
   - Acceptance: HA tests verify state mapping, volume scaling, supported features, `play_media` with explicit card IDs, clear MQTT-unavailable errors, and that each command calls the matching `YotoClient` coroutine.

8. **Implement telemetry sensors and binary sensors**
   - File: `yoto-ha/custom_components/yoto/sensor.py`
   - Changes: Add entity-description driven sensors for battery percentage, Wi-Fi strength, user/system volume percentages, free/total disk, uptime, device/battery temperature, ambient light reading, current display brightness, power source, active card, firmware, and MQTT connection status; mark diagnostic/noisy sensors disabled by default.
   - File: `yoto-ha/custom_components/yoto/binary_sensor.py`
   - Changes: Add online, charging, background download, headphones connected, Bluetooth headphones connected, sleep timer active, and playback wait binary sensors with suitable HA device classes where available.
   - Acceptance: Tests verify each sensor reads from the correct `YotoPlayer.status`, `info`, or `last_event` layer and handles `None` as unavailable/unknown instead of crashing.

9. **Implement settings and scheduled volume-limit controls conservatively**
   - File: `yoto-ha/custom_components/yoto/number.py`
   - Changes: Add MVP numbers for `day_max_volume_limit` and `night_max_volume_limit`; validate the native API scale before exposing as percentages. Later add display brightness, dim timeout/brightness, shutdown timeout, and system volume with validation ranges and disabled-by-default flags for advanced settings.
   - File: `yoto-ha/custom_components/yoto/time.py`
   - Changes: Add MVP `TimeEntity` instances for `day_time` and `night_time`; write `datetime.time` values through `client.set_player_config()`.
   - File: `yoto-ha/custom_components/yoto/light.py`
   - Changes: Add ambient/nightlight `LightEntity` only when `caps_for(player.device).has_ambient_light` is true; parse `status.nightlight_mode` when it is a color/off value; call `client.set_ambients(r, g, b)` on turn on/off/color changes.
   - File: `yoto-ha/custom_components/yoto/switch.py`
   - Changes: Add switches for safe boolean settings such as `repeat_all`, `bluetooth_enabled`, and optionally day/night sounds off; write via `client.set_player_config()` and request coordinator refresh afterward.
   - File: `yoto-ha/custom_components/yoto/select.py`
   - Changes: Add selects for hour format, volume level, log level, and clock face only when option lists are validated from real payloads or docs.
   - File: `yoto-ha/custom_components/yoto/button.py`
   - Changes: Add buttons for request status push, refresh data/library, optional documented preset triggers, and restart player (restart should be disabled by default or clearly labeled).
   - Acceptance: Tests verify each entity writes the exact typed kwarg expected by `YotoClient.set_player_config()` and refreshes local state after successful writes.

10. **Register Home Assistant actions/services and preset building blocks**
   - File: `yoto-ha/custom_components/yoto/services.py`
   - Changes: Register domain services/actions once:
     - `yoto.play_card` with target player, `card_id`, optional `chapter_key`, `track_key`, `seconds_in`, `cutoff`, optional pre-play `volume`, and `request_status_after`.
     - `yoto.play_preset` for scene/script use: optional immediate `volume`, optional scheduled volume limits, `media_type` (`card`, `yoto_daily`, `yoto_radio`, future `library_item`), `media_id`, optional chapter/track, optional sleep timer, and status refresh.
     - `yoto.set_volume_limits` with target player, `day_max_volume_limit`, `night_max_volume_limit`, `day_time`, and `night_time`.
     - `yoto.set_sleep_timer` with target player and seconds.
     - `yoto.set_ambient_color` with target player and RGB/hex color.
     - `yoto.request_status` with target player.
     - `yoto.restart_player` with target player and admin-style warning.
     - `yoto.set_alarm_enabled` with target player, alarm index, and enabled boolean.
     - `yoto.refresh_library` account-wide or entry-specific.
   - File: `yoto-ha/custom_components/yoto/services.yaml`
   - Changes: Add selectors, descriptions, target filters, and examples, including a script/scene-style example for “set volume to 50% and play Yoto Daily”.
   - Acceptance: Service tests verify voluptuous validation, target resolution, multi-entry behavior, preset operation ordering, scheduled limit writes, and clear `HomeAssistantError` messages for offline/MQTT-disconnected players.

11. **Add diagnostics, privacy controls, and repairs behavior**
   - File: `yoto-ha/custom_components/yoto/diagnostics.py`
   - Changes: Return redacted diagnostics: config/options, dependency versions, player counts/models, timestamps, and selected non-sensitive status. Redact refresh/access tokens, client ID if desired, MAC, SSID, POP/activation codes, card library details, and child listening history by default.
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Ensure `ConfigEntryAuthFailed` triggers HA reauth flow. Add issue/repair creation only for actionable persistent MQTT failures if needed.
   - Acceptance: Diagnostics tests assert secret/private fields are absent or redacted.

12. **Plan library browsing and app-like remote item playback as phase-2 features**
   - File: `yoto-ha/custom_components/yoto/media_player.py`
   - Changes: Implement `async_browse_media()` using `client.groups` and `client.library`; fetch `client.update_card_detail(card_id)` on demand for chapter/track browsing.
   - File: `yoto-ha/custom_components/yoto/services.py`
   - Changes: Resolve friendly aliases such as `yoto_daily`/`yoto_radio` from `PlayerConfig.day_yoto_daily`, `night_yoto_daily`, `day_yoto_radio`, and `night_yoto_radio` if those values prove playable for real accounts. Do not implement or promise native queue management; focus on starting selected cards/items remotely like the official app.
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Keep library refresh separate from frequent status polling to avoid slow startup for accounts with large libraries.
   - Acceptance: Browsing tests verify groups cross-reference library card IDs and selecting a card calls `play_card()` with the correct ID; alias tests either resolve to a playable ID or return a clear validation error.

13. **Add tests and fake client fixtures**
   - File: `yoto-ha/tests/conftest.py`
   - Changes: Add HA test fixtures, `MockConfigEntry`, fake `YotoClient`, fake players/status/events, and helpers to simulate token refresh/MQTT callbacks.
   - File: `yoto-ha/tests/components/yoto/test_config_flow.py`
   - Changes: Cover user auth, progress completion, errors, duplicate unique ID, reauth, and options.
   - File: `yoto-ha/tests/components/yoto/test_init.py`
   - Changes: Cover setup, unload, reload, token refresh persistence, platform forwarding, and service registration.
   - File: `yoto-ha/tests/components/yoto/test_coordinator.py`
   - Changes: Cover REST polling, status cadence, dynamic MQTT subscribe/unsubscribe, push callback updates, and failure mapping.
   - File: `yoto-ha/tests/components/yoto/test_media_player.py`, `test_sensor.py`, `test_binary_sensor.py`, `test_settings_entities.py`, `test_services.py`, `test_diagnostics.py`
   - Changes: Cover entity state, command/write calls, service schemas, and redaction.
   - Acceptance: CI runs all HA tests without real Yoto credentials or network calls.

14. **Add packaging, HACS metadata, and HA CI**
   - File: `yoto-ha/hacs.json`
   - Changes: Add HACS integration metadata, minimum HA version, country/domain info if desired, and README rendering settings.
   - File: `yoto-ha/README.md`
   - Changes: Document prerequisites, client ID creation, UI config flow, entities, actions, MQTT/firewall expectations, privacy notes, troubleshooting, and reauth.
   - File: `yoto-ha/requirements-dev.txt`
   - Changes: Add `homeassistant`, `pytest-homeassistant-custom-component`, `pytest`, `pytest-asyncio`, `ruff`, and any hassfest tooling required.
   - File: `.github/workflows/yoto-ha-ci.yml`
   - Changes: In monorepo mode, add path-filtered CI for `yoto-ha/**` that runs lint, hassfest, and HA tests.
   - File: `.github/workflows/release.yml`
   - Changes: If keeping the monorepo, add `paths-ignore: ["yoto-ha/**"]` or equivalent safeguards so HA-only commits do not trigger the existing PyPI release workflow for `yoto_api`.
   - Acceptance: A clean checkout can install the custom integration manually or via a release zip; HA-only changes do not publish a new API-library PyPI release.

15. **Implement migration and compatibility hooks**
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Add `async_migrate_entry()` for config-entry version changes. Version 1 stores `client_id` and `refresh_token`; future versions can move intervals to options, rename fields, or normalize tokens.
   - File: `yoto-ha/custom_components/yoto/config_flow.py`
   - Changes: Add optional import/reauth handling for a legacy refresh-token-only setup if a previous custom integration used the same domain.
   - Acceptance: Migration tests prove v1 entries load, unknown/unsupported legacy entries trigger reauth rather than failing setup permanently, and entity unique IDs remain stable.

## Files to Modify
- `.github/workflows/release.yml` - only if the HA integration remains in this monorepo; add path filters to prevent HA-only commits from releasing `yoto_api` to PyPI.
- `.github/workflows/ci.yml` - optional; add or adjust path filters if monorepo CI should separate API-library tests from HA integration tests.
- No changes are planned for `yoto_api/` library source for the MVP; integration should use public APIs from `yoto_api`.

## New Files
- `yoto-ha/custom_components/yoto/__init__.py` - integration setup, unload, migration, service lifecycle.
- `yoto-ha/custom_components/yoto/manifest.json` - HA integration metadata and `yoto_api` dependency.
- `yoto-ha/custom_components/yoto/const.py` - constants, defaults, platform list.
- `yoto-ha/custom_components/yoto/config_flow.py` - device-code config flow, reauth, options.
- `yoto-ha/custom_components/yoto/coordinator.py` - client lifecycle, polling, MQTT coordination.
- `yoto-ha/custom_components/yoto/entity.py` - shared entity base and discovery helpers.
- `yoto-ha/custom_components/yoto/media_player.py` - Yoto player entity.
- `yoto-ha/custom_components/yoto/sensor.py` - telemetry sensors.
- `yoto-ha/custom_components/yoto/binary_sensor.py` - boolean status sensors.
- `yoto-ha/custom_components/yoto/light.py` - ambient light/nightlight control.
- `yoto-ha/custom_components/yoto/switch.py` - boolean configuration controls.
- `yoto-ha/custom_components/yoto/number.py` - scheduled day/night volume limits and later numeric configuration controls.
- `yoto-ha/custom_components/yoto/select.py` - enum/select configuration controls.
- `yoto-ha/custom_components/yoto/time.py` - day/night transition time controls.
- `yoto-ha/custom_components/yoto/button.py` - restart/status/refresh buttons.
- `yoto-ha/custom_components/yoto/services.py` - action registration and target resolution.
- `yoto-ha/custom_components/yoto/services.yaml` - action schemas and UI descriptions.
- `yoto-ha/custom_components/yoto/diagnostics.py` - redacted diagnostics.
- `yoto-ha/custom_components/yoto/strings.json` - config/action/entity strings.
- `yoto-ha/custom_components/yoto/translations/en.json` - translations if required by the chosen HA version/tooling.
- `yoto-ha/custom_components/yoto/icons.json` - optional icons.
- `yoto-ha/tests/...` - HA integration test suite.
- `yoto-ha/hacs.json` - HACS metadata.
- `yoto-ha/README.md` - user documentation.
- `yoto-ha/requirements-dev.txt` - test/lint/dev dependencies.
- `.github/workflows/yoto-ha-ci.yml` - monorepo HA integration CI.

## Dependencies
- Task 1 must happen before all code tasks.
- Task 2 must precede setup because setup relies on stored `client_id` and `refresh_token`.
- Tasks 3-5 depend on the coordinator/client contract and should be completed before entity platforms.
- Task 6 is the base for Tasks 7-9.
- Task 10 depends on coordinator and targetable entities.
- Task 11 depends on runtime data from Tasks 3-5.
- Task 12 depends on library refresh in Task 4 and media-player support in Task 7.
- Task 13 should be built alongside each implementation task, not left until the end.
- Task 14 depends on enough working code/tests to validate installability.
- Task 15 can start with config-entry versioning early, but legacy migration details depend on any discovered prior integration formats.

## Risks
- Device-code flow UX must be validated against the exact Home Assistant config-flow API for the selected minimum HA version.
- `YotoClient.check_and_refresh_token()` can rotate refresh tokens and reconnect MQTT; the integration must persist rotated tokens promptly.
- MQTT initial connection can fail due to firewall, AWS IoT websocket issues, expired access token, or broker changes. REST polling should continue where possible.
- `YotoClient.refresh()` does not fetch every status field; the integration must explicitly call `update_player_status()` and/or MQTT `request_status_push()`.
- `data/status` is not spontaneous; forgetting the periodic MQTT status request will make battery/Wi-Fi/display sensors stale.
- HACS repository layout is a packaging risk if the integration remains inside `yoto-ha/` in a library monorepo. Prefer a standalone HA repo or release artifact with `custom_components/yoto` at root.
- Existing root release workflow publishes `yoto_api` to PyPI on master pushes; protect it from HA-only changes.
- Exposing all `PlayerConfig` fields can create too many entities and may change child-safety settings unexpectedly. Start with conservative defaults and disable advanced entities by default.
- Alarm writes replace or mutate alarm state; expose only `set_alarm_enabled` initially unless full alarm editing has strong UI validation.
- Diagnostics can reveal sensitive family data (tokens, MAC, SSID, POP codes, card titles/listening history); redact aggressively.
- Yoto API and MQTT payloads are unofficial/unstable; keep dependency pins and tests aligned with `yoto_api` releases.

## Phased Milestones
1. **MVP connectivity**: skeleton, config flow, setup/unload, coordinator REST refresh, one media player per device, battery/online sensors, request-status action.
2. **Push and controls**: MQTT lifecycle, immediate media state updates, media commands, sleep timer, ambient light, core service actions.
3. **Settings entities**: switches/numbers/selects/time entities with conservative defaults and write-through refresh.
4. **Library experience**: library/groups refresh, media browsing, card detail on demand, richer now-playing artwork/title enrichment.
5. **Hardening and release**: diagnostics, reauth/migration, HACS metadata, CI, docs, release packaging, manual HA validation.

## Acceptance Criteria
- A user can install the integration, enter a Yoto client ID, complete device-code auth, and get a config entry without editing YAML.
- At least one `media_player.yoto_*` entity and core status sensors are created per Yoto player with stable unique IDs and correct device registry metadata.
- Playback MQTT events update media state/title/position/volume in Home Assistant without waiting for the REST poll interval.
- Battery/Wi-Fi/status sensors refresh through periodic MQTT status requests and slower REST status polling.
- Media commands (`play`, `pause`, `stop`, `volume`, `seek`, `next`, `previous`, `play_card`) call the expected `YotoClient` methods and show clear errors when MQTT is unavailable.
- Token refresh works across restarts, rotated refresh tokens are saved, and invalid refresh tokens start a reauth flow.
- Unload/reload disconnects MQTT, cancels timers, and does not leak tasks.
- Diagnostics redact tokens and sensitive family/device data.
- HA tests pass with a fake client and no real network; optional e2e/manual tests validate one real account.
- HACS/manual release packaging installs `custom_components/yoto` correctly and does not trigger accidental `yoto_api` PyPI releases.
