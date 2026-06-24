# Implementation Plan

## Goal
Build a HACS-installable Home Assistant custom integration, `yoto`, under `yoto-ha/` that uses the existing async `yoto_api.YotoClient` for Yoto auth, REST polling, MQTT push updates, player control, diagnostics, and tests.

## Source Planning Artifacts
- [01-local-code-context.md](01-local-code-context.md) - local `yoto_api` library capabilities, models, auth, REST/MQTT behavior, constraints, and test assets.
- [02-home-assistant-research.md](02-home-assistant-research.md) - current Home Assistant custom integration patterns, entity/platform guidance, HACS expectations, diagnostics, repairs, and testing guidance.
- [03-integration-architecture-plan.md](03-integration-architecture-plan.md) - detailed implementation task breakdown and proposed integration layout.
- [04-remote-control-presets-plan.md](04-remote-control-presets-plan.md) - remote playback, scheduled volume limits, and scene-like preset action plan.

## Recommended Target Shape
- A config-entry based custom integration at `yoto-ha/custom_components/yoto` with no YAML setup.
- One account-level runtime object per config entry containing:
  - a HA-session-owned `YotoClient`,
  - a `DataUpdateCoordinator` for REST snapshots/status/library refresh,
  - MQTT connection/status-push management,
  - token rotation persistence and reauth handling.
- Primary platform: one `media_player` entity per Yoto player.
- MVP secondary platforms: focused `sensor` and `binary_sensor` entities for core device telemetry.
- Remote-control focus: playback, volume, play-card/play-media, sleep timer, status refresh, scheduled day/night volume limits, and scene/script-friendly preset actions.
- MVP scheduled controls: `number` entities for day/night max volume limits and `time` entities for day/night transition times, if scale validation confirms safe writes.
- Optional/later platforms: `light`, `switch`, `select`, additional `number`/`time`, `button`, media browsing, integration-managed presets, and alarm/settings actions.
- Distribution shape: HACS-compatible project rooted at `yoto-ha/`; if this stays a monorepo subdirectory, release packaging must expose `custom_components/yoto` at package root or use a standalone HA repository.

## MVP Scope
Include in the first working release:
- `manifest.json`, config flow, reauth flow, options flow, translations/strings.
- User-provided Yoto `client_id`; device-code authorization; store `client_id` and latest `refresh_token` only.
- Setup/unload/reload with HA shared `aiohttp` session and clean MQTT disconnect.
- Coordinator REST refresh for players/config and slower status refresh.
- MQTT connect after first player list refresh, push callback handling, and periodic `request_status_push()` because Yoto `data/status` is not spontaneous.
- `media_player` entities with state, immediate playback volume, title/card/track/chapter attributes where available, and playback/volume/seek/next/previous commands.
- Remote media playback via `media_player.play_media`, `yoto.play_card`, and a higher-level scene/script-friendly `yoto.play_preset` action for flows such as “set volume to 50% and play Yoto Daily”.
- Scheduled volume-limit controls: day/night max-volume `number` entities and day/night transition `time` entities backed by `set_player_config()`.
- Core sensors/binary sensors: battery, online/connectivity, charging, Wi-Fi signal/SSID, storage, temperature, active card, power source, headphones/Bluetooth where available.
- Minimal actions/services: request status, play card, play preset, set current volume, set scheduled volume limits, set sleep timer, restart player only if clearly marked/disabled or service-only.
- Diagnostics with aggressive redaction.
- Tests using a fake `YotoClient`; no real network in CI.

Do not include in MVP unless explicitly approved:
- Full alarm editor UI; alarm writes are full-list replacement.
- Native queue/playlist management; real queue support is out of scope. The desired behavior is app-like remote item playback: tell the Yoto to start a specific card/item remotely, as the official app does.
- Integration-managed preset editor UI; start with documented actions/scripts and optional buttons.
- Entities for every card/chapter/track; use media browsing later.
- Exhaustive `PlayerConfig` entity exposure; start conservative and disable advanced/noisy entities by default.
- Changes to `yoto_api/` library source unless the integration reveals a missing public API.

## Key Architecture Decisions
1. **Config-entry only**: use Home Assistant UI setup with `ConfigFlow`; no YAML path.
2. **Auth model**: collect a user-supplied Yoto developer `client_id`, run Auth0 device-code flow through `YotoClient.device_code_flow_start/complete()`, and store refresh tokens securely in the config entry.
3. **Unique IDs**: use account ID from `get_account_id(access_token)` for config-entry uniqueness; use stable entity IDs like `{account_id}_{player_id}_{kind}` or equivalent non-name-based IDs.
4. **Session ownership**: create `YotoClient(client_id=..., session=async_get_clientsession(hass))`; call `client.close()`/`disconnect_events()` on unload without closing HA's shared session.
5. **Coordinator split**: REST coordinator owns inventory/config/status snapshots; MQTT callbacks push updated player state into the coordinator immediately.
6. **MQTT degradation**: initial MQTT failure should not prevent REST-backed entities from loading; mark MQTT-dependent commands unavailable or raise clear `HomeAssistantError` messages.
7. **Status freshness**: call `client.request_status_push(device_id)` periodically over MQTT and use slower `client.update_player_status(device_id)` polling because `/status` scope may be absent and MQTT status is not spontaneous.
8. **Token rotation**: after every refresh/check, compare stored refresh token to `client.token.refresh_token`; persist changes via `hass.config_entries.async_update_entry()`.
9. **Library loading**: do not fetch full card details at startup. Load library/groups slowly or on demand for browse media and `next/previous` enrichment.
10. **Current volume vs scheduled caps**: model immediate playback volume separately from day/night max volume limits. Immediate volume uses MQTT `set_volume(0-100)`; scheduled caps use REST `set_player_config(day_max_volume_limit=..., night_max_volume_limit=..., day_time=..., night_time=...)`.
11. **Scene-like presets**: implement presets as HA actions/scripts first (`yoto.play_preset`) rather than a custom preset database. HA users can attach those actions to dashboards, automations, voice routines, NFC tags, and scenes/scripts.
12. **Privacy first**: diagnostics must redact tokens, client IDs if treated sensitive, MAC, SSID, POP/activation codes, card library/listening history, and child/family identifiers unless clearly non-sensitive.

## Tasks
1. **Create integration skeleton and metadata**
   - File: `yoto-ha/custom_components/yoto/manifest.json`
   - Changes: Define domain `yoto`, name, `config_flow: true`, `iot_class: cloud_push`, `requirements: ["yoto_api==3.2.0"]` or validated compatible pin, `version`, docs/issue URLs, code owners, and loggers.
   - File: `yoto-ha/custom_components/yoto/const.py`
   - Changes: Add `DOMAIN`, platform list, config/option keys, default intervals, feature flags, and constants for remote-control/preset action fields.
   - Acceptance: Hassfest/manifest validation can discover the integration without network imports.

2. **Implement config flow and reauth**
   - File: `yoto-ha/custom_components/yoto/config_flow.py`
   - Changes: Implement user step for `client_id`, device-code authorization/progress, duplicate account abort/update, reauth, and options for MQTT and intervals.
   - File: `yoto-ha/custom_components/yoto/strings.json`
   - Changes: Add config-flow, reauth, options, error, and progress strings.
   - Acceptance: Tests cover success, duplicate account, auth timeout/error, stored refresh token, and reauth update.

3. **Implement setup, unload, and runtime data**
   - File: `yoto-ha/custom_components/yoto/__init__.py`
   - Changes: Create one `YotoClient` per entry using HA aiohttp session, set refresh token, instantiate coordinator, run first refresh, start MQTT if enabled, forward platforms, and unload cleanly.
   - Acceptance: Setup/reload/unload tests show platforms load, MQTT disconnects, timers cancel, and no sessions/tasks leak.

4. **Build coordinator and token persistence**
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Add runtime/data dataclasses, REST refresh, slower status/library refresh, player add/remove subscription diffs, token rotation persistence, and exception mapping to `ConfigEntryAuthFailed`/`UpdateFailed`.
   - Acceptance: Tests cover refresh ordering, status cadence, dynamic subscriptions, token persistence, and reauth trigger.

5. **Wire MQTT push updates and status requests**
   - File: `yoto-ha/custom_components/yoto/coordinator.py`
   - Changes: Start `connect_events(...)`, update coordinator data from MQTT callbacks on the HA loop, track MQTT connection state, and schedule periodic `request_status_push()` for online players.
   - Acceptance: Fake MQTT events update entity state without REST polling; disabling/unloading cancels status-push jobs.

6. **Create shared entity base**
   - File: `yoto-ha/custom_components/yoto/entity.py`
   - Changes: Implement `YotoEntity(CoordinatorEntity)`, player lookup, stable unique IDs, `device_info`, availability handling, and dynamic add-entity helpers.
   - Acceptance: Entity tests verify stable unique IDs across player renames and correct device registry metadata.

7. **Implement MVP entities**
   - File: `yoto-ha/custom_components/yoto/media_player.py`
   - Changes: Map `PlaybackStatus` to HA states; expose media title/card/track/chapter/position/duration/volume; implement pause/resume/stop/seek/next/previous/volume/play_media; support explicit card IDs and later media-browser IDs.
   - File: `yoto-ha/custom_components/yoto/number.py`
   - Changes: Add day/night max-volume limit numbers as MVP controls once the API scale is verified.
   - File: `yoto-ha/custom_components/yoto/time.py`
   - Changes: Add day/night transition time entities for scheduled volume-limit behavior.
   - File: `yoto-ha/custom_components/yoto/sensor.py`
   - Changes: Add description-driven core telemetry sensors with correct device/state classes and diagnostic categories.
   - File: `yoto-ha/custom_components/yoto/binary_sensor.py`
   - Changes: Add online, charging, download, headphones, Bluetooth, sleep-timer/playback wait binary sensors where data exists.
   - Acceptance: Entity tests verify state mapping, `None` handling, availability, and correct `YotoClient` method calls.

8. **Register MVP services/actions**
   - File: `yoto-ha/custom_components/yoto/services.py`
   - Changes: Register `play_card`, `play_preset`, `set_volume_limits`, `set_sleep_timer`, `request_status`, and optionally guarded `restart_player`; resolve entity/device/config-entry targets safely across multiple accounts.
   - File: `yoto-ha/custom_components/yoto/services.yaml`
   - Changes: Add schemas, selectors, descriptions, and examples, including scene/script examples such as setting volume to 50% then playing Yoto Daily.
   - Acceptance: Service tests cover validation, target resolution, multi-entry behavior, and MQTT-unavailable errors.

9. **Add diagnostics and privacy safeguards**
   - File: `yoto-ha/custom_components/yoto/diagnostics.py`
   - Changes: Return redacted config/options, dependency versions, counts/models, timestamps, and selected non-sensitive status only.
   - Acceptance: Diagnostics tests assert tokens, client IDs if sensitive, MAC, SSID, POP codes, and library/listening history are absent or redacted.

10. **Add tests, docs, and HACS metadata**
    - Files: `yoto-ha/tests/...`, `yoto-ha/hacs.json`, `yoto-ha/README.md`, `yoto-ha/requirements-dev.txt`
    - Changes: Build fake-client HA tests, document client ID setup/device-code flow/entities/actions/privacy/troubleshooting, and add HACS/dev metadata.
    - Acceptance: Local CI commands run without Yoto credentials or network calls; manual install docs are sufficient for a first user.

## Phased Roadmap
1. **Phase 0 - Project scaffold**: `manifest.json`, constants, skeleton modules, translations, HACS/dev files.
2. **Phase 1 - Auth and setup MVP**: config flow, reauth, runtime data, coordinator first refresh, unload/reload.
3. **Phase 2 - Core entities**: media player, core sensors, binary sensors, scheduled volume-limit number/time entities, stable unique IDs and device info.
4. **Phase 3 - MQTT and commands**: live event updates, periodic status push, playback/volume commands, play-card/play-preset/set-volume-limits services.
5. **Phase 4 - Hardening**: diagnostics, privacy review, repair/auth failure behavior, robust error handling, tests, documented script/scene examples.
6. **Phase 5 - Expanded controls**: `light`, `switch`, `number`, `select`, `time`, `button` for conservative settings and device actions.
7. **Phase 6 - Library experience**: browse media with groups/library, on-demand card detail, richer artwork/title enrichment.
8. **Phase 7 - Release**: HACS packaging, README, release artifact, manual HA validation, optional monorepo workflow changes only with separate approval.

## File/Module Map for `custom_components/yoto`
- `__init__.py` - config-entry setup/unload/migration, coordinator creation, platform forwarding, service lifecycle.
- `manifest.json` - HA metadata, dependency on `yoto_api`, config-flow declaration, HACS-visible version.
- `const.py` - domain, platforms, keys, default intervals, option names, feature flags.
- `config_flow.py` - device-code auth, duplicate account handling, reauth, options flow.
- `coordinator.py` - `YotoClient` lifecycle, REST polling, status/library cadence, MQTT callbacks, status push, token persistence.
- `entity.py` - shared `CoordinatorEntity` base, player lookup, device info, unique ID helpers, dynamic discovery helpers.
- `media_player.py` - primary player entity and media commands.
- `sensor.py` - numeric/text telemetry from `PlayerStatus`, `PlayerInfo`, `Device`, and connection state.
- `binary_sensor.py` - boolean connectivity/power/playback/download/headphone indicators.
- `services.py` - domain action registration and target resolution.
- `services.yaml` - service/action schemas and UI metadata.
- `diagnostics.py` - redacted diagnostics payload.
- `strings.json` - config flow, options, services, errors, and entity translations.
- `translations/en.json` - generated or maintained English translations if required by selected HA tooling.
- `light.py` - phase-5 ambient/nightlight entity for capable players only.
- `switch.py` - phase-5 safe boolean settings via `set_player_config()`.
- `number.py` - MVP day/night max-volume limits; later bounded numeric settings via `set_player_config()`.
- `select.py` - phase-5 small enum settings only after option values are validated.
- `time.py` - MVP day/night transition times; later additional time settings.
- `button.py` - phase-5 stateless actions such as refresh/request status/restart, with risky buttons disabled by default.
- `repairs.py` - optional phase-5/7 repair issue helpers for persistent auth/MQTT/config problems.
- `icons.json` - optional icon overrides.

## Repository File Index
- `yoto-ha/00-master-plan.md` - this implementation-ready master plan.
- `yoto-ha/01-local-code-context.md` - source library context and constraints.
- `yoto-ha/02-home-assistant-research.md` - Home Assistant architecture/release/testing research.
- `yoto-ha/03-integration-architecture-plan.md` - detailed task-level architecture plan.
- `yoto-ha/04-remote-control-presets-plan.md` - remote control, scheduled volume limits, and preset/scene-like action plan.
- `yoto-ha/custom_components/yoto/` - future integration source tree.
- `yoto-ha/tests/` - future HA integration tests with fake Yoto client.
- `yoto-ha/hacs.json` - future HACS metadata.
- `yoto-ha/README.md` - future user and maintainer documentation.
- `yoto-ha/requirements-dev.txt` - future HA test/lint dependencies.

## Validation and Testing Plan
- **Static validation**: run ruff/mypy if configured, hassfest, and manifest checks against `custom_components/yoto`.
- **Config flow tests**: success, duplicate abort, invalid client ID/auth error, device-code timeout, token storage, reauth update, options.
- **Setup/unload tests**: first refresh, platform forwarding, reload, unload, service registration/unregistration, no leaked tasks.
- **Coordinator tests**: REST refresh, `/status` fallback behavior via fake client, status/library cadences, player add/remove MQTT subscription diffs, token rotation persistence, `AuthenticationError` mapping.
- **MQTT tests**: fake event/status callbacks immediately update coordinator/entity state; connection failure degrades to REST-only; periodic status-push job cancels on unload.
- **Entity tests**: media state/volume/commands, scheduled day/night volume-limit entities, sensor/binary sensor value mapping, `None` handling, availability, device info, unique IDs.
- **Service tests**: voluptuous schemas/selectors, target resolution, multi-entry behavior, play-card/play-preset operation ordering, scheduled volume-limit writes, clear errors when MQTT/player unavailable.
- **Diagnostics tests**: redaction of tokens and family/device/listening-history data.
- **Manual validation**: fresh HA install, complete device-code auth, control a real player, set day/night volume limits, trigger a preset such as “50% volume + Yoto Daily”, block MQTT to verify degraded mode, rotate/expire token to verify reauth, reload/unload entry.
- **Optional live checks**: use existing `yoto_api` e2e/probe scripts outside normal CI to detect API/MQTT shape drift.

## Dependencies
- Runtime dependency: `yoto_api==3.2.0` initially; validate PyPI package name/version and compatibility before release.
- Transitive runtime dependencies: `aiohttp` and `aiomqtt`; Home Assistant supplies the aiohttp session.
- User prerequisite: Yoto developer `client_id` from `https://yoto.dev` unless a project-owned client ID is explicitly approved.
- Network prerequisites: access to `https://api.yotoplay.com`, Auth0 login endpoints, and AWS IoT MQTT over websockets on port 443.
- Development/test dependencies: Home Assistant test framework or `pytest-homeassistant-custom-component`, pytest, pytest-asyncio, ruff/hassfest tooling.
- Task dependencies: skeleton before config/setup; config flow before setup; coordinator before entities/services; entity base before platforms; diagnostics/tests alongside implementation; HACS/docs after MVP behavior stabilizes.

## Risks and Open Questions
- **Client ID strategy**: user-provided client ID is safest now; shared/project-owned client ID requires Yoto approval.
- **Home Assistant minimum version**: must be selected before coding APIs like `entry.runtime_data`, media-player enums, and config-flow progress helpers.
- **Device-code UX**: exact progress/polling pattern needs validation against the chosen HA version.
- **Token rotation**: refresh tokens may rotate; failing to persist the latest token will break future restarts.
- **MQTT reliability**: AWS IoT websocket/firewall/broker changes can fail independently of REST; integration must degrade gracefully.
- **Status staleness**: `data/status` is not spontaneous; sensors will be stale without periodic MQTT status requests and slower REST status refresh.
- **REST status scope**: `/status` may 403 and fall back to shorter `/config.device.status` data.
- **Rate limits**: undocumented; keep polling conservative and avoid full library/card-detail fetches on startup.
- **Settings safety**: `set_player_config()` is strict and alarms are full-list replacement; expose settings gradually with typed validation. Verify the native scale for day/night max volume limits before presenting them as percentages.
- **Privacy**: Yoto data can reveal family/device/network/listening details; diagnostics and logs need aggressive redaction.
- **Unknown hardware**: new Yoto families should fall back to safe capabilities, not block setup.
- **HACS layout**: if `yoto-ha/` remains inside this library repository, release packaging must avoid breaking HACS expectations; root workflow changes are out of scope for this plan unless separately approved.
- **Existing prior art**: current planning did not exhaustively verify HACS/GitHub/community Yoto integrations; do a final prior-art check before naming/releasing publicly.
- **Preset/media aliases**: confirm Yoto Daily/Radio/library card identifiers before promising friendly aliases. Native queue management is out of scope; focus on app-like remote playback of selected items.

## Files to Modify
- `yoto-ha/00-master-plan.md` - master synthesis and implementation index.

## New Files
Implementation will create the files listed in the `custom_components/yoto` module map and repository file index above. No implementation files should be created until the integration build phase starts.
