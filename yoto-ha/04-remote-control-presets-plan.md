# Remote Control, Scheduled Volume Limits, and Preset Actions Plan

## User Goal

The Home Assistant integration must support more than passive status monitoring. It should let a user remotely control Yoto playback, enforce or change scheduled volume limits, and create reusable scene-like actions such as:

> Set the player volume to 50% and play Yoto Daily.

## Confirmed `yoto_api` Capabilities

The existing Python library already exposes the core primitives needed for this feature set:

- Remote playback over MQTT:
  - `YotoClient.play_card(device_id, card_id, seconds_in=None, cutoff=None, chapter_key=None, track_key=None)`
  - `YotoClient.pause(device_id)`
  - `YotoClient.resume(device_id)`
  - `YotoClient.stop(device_id)`
  - `YotoClient.set_volume(device_id, volume)` where `volume` is a 0-100 user percentage
  - `YotoClient.set_sleep_timer(device_id, seconds)`
  - `YotoClient.request_status_push(device_id)`
- Scheduled/configured volume limits over REST config writes:
  - `YotoClient.set_player_config(device_id, day_max_volume_limit=..., night_max_volume_limit=..., day_time=..., night_time=...)`
- Related player config fields already modeled by `PlayerConfig`:
  - `day_time`
  - `day_max_volume_limit`
  - `day_yoto_daily`
  - `day_yoto_radio`
  - `night_time`
  - `night_max_volume_limit`
  - `night_yoto_daily`
  - `night_yoto_radio`
  - `volume_level`
  - `system_volume`

## Home Assistant User Experience

### Media Player Entity

Each Yoto player should appear as a normal HA `media_player` entity. Users can use built-in media controls for:

- play/pause/resume/stop
- volume set/mute-like behavior where supported
- next/previous/seek where the API and current card state support it
- `media_player.play_media` for card IDs or integration-specific media IDs

Example dashboard use:

```yaml
type: media-control
entity: media_player.kids_room_yoto
```

### Volume Limit Entities

Scheduled volume limits should be first-class HA entities, not only hidden service calls.

Recommended entities per player:

- `number.kids_room_yoto_day_max_volume_limit`
- `number.kids_room_yoto_night_max_volume_limit`
- `time.kids_room_yoto_day_time`
- `time.kids_room_yoto_night_time`

These write through `client.set_player_config()` and refresh the coordinator afterward. They control the Yoto day/night schedule limits, distinct from the immediate playback volume on the `media_player` entity.

### Preset / Scene-like Actions

Home Assistant scenes are best for setting entity states. Playback sequences are usually better represented as scripts, buttons, automations, or integration actions. The integration should therefore provide scene-friendly building blocks plus a higher-level preset action.

Recommended MVP action:

```yaml
action: yoto.play_preset
target:
  entity_id: media_player.kids_room_yoto
data:
  volume: 50
  media_type: card
  media_id: "<card_id_or_yoto_daily_id>"
  chapter_key: null
  track_key: null
  sleep_timer: null
  request_status_after: true
```

Behavior:

1. Resolve the target Yoto player.
2. Optionally set immediate playback volume using `client.set_volume(device_id, volume)`.
3. Optionally update scheduled limits if provided.
4. Start playback with `client.play_card(...)` or a supported special media resolver.
5. Optionally set a sleep timer.
6. Request a status push so HA updates quickly.

Example HA script for the user's desired flow:

```yaml
alias: Kids Room - Yoto Daily at 50 Percent
sequence:
  - action: yoto.play_preset
    target:
      entity_id: media_player.kids_room_yoto
    data:
      volume: 50
      media_type: card
      media_id: "yoto_daily"
      request_status_after: true
```

If Home Assistant scenes are desired, the script can be triggered by a scene, automation, dashboard button, NFC tag, or voice assistant routine.

### Preset Buttons

For common one-tap actions, expose optional `button` entities or document dashboard helpers/scripts:

- `button.kids_room_yoto_play_yoto_daily_quiet`
- `button.kids_room_yoto_play_bedtime_preset`
- `button.kids_room_yoto_request_status`

Implementation options:

1. **Documentation-first MVP:** ship robust actions and examples; users create HA scripts/buttons.
2. **Integration-managed presets later:** add an options-flow preset editor once the service model is stable.
3. **Static examples:** include blueprint/script examples in the README for common presets.

## Required Service/Action Additions

Add these to `services.py` and `services.yaml`:

### `yoto.play_card`

Low-level action for a single card or chapter/track.

Fields:

- target player/entity/device
- `card_id` required
- `chapter_key` optional
- `track_key` optional
- `seconds_in` optional
- `cutoff` optional
- `volume` optional pre-play volume percentage
- `request_status_after` default true

### `yoto.set_volume_limits`

Dedicated action for day/night scheduled volume limits.

Fields:

- target player/entity/device
- `day_max_volume_limit` optional, 0-100 user-facing percentage or documented Yoto integer scale after validation
- `night_max_volume_limit` optional
- `day_time` optional
- `night_time` optional
- `request_refresh_after` default true

The implementation must verify the exact scale expected by `maxVolumeLimit`/`nightMaxVolumeLimit` before release. The HA UI should display percentages if the API values map cleanly to 0-100; otherwise document the native scale clearly.

### `yoto.play_preset`

High-level action for scene/script use.

Fields:

- target player/entity/device
- `volume` optional immediate playback volume percentage
- `media_type` enum: `card`, `yoto_daily`, `yoto_radio`, future `library_item`
- `media_id` optional/required depending on media type
- `chapter_key` optional
- `track_key` optional
- `sleep_timer` optional seconds
- `day_max_volume_limit` optional
- `night_max_volume_limit` optional
- `request_status_after` default true

## Media Resolution Rules

- MVP should reliably support explicit card IDs.
- `yoto_daily` and `yoto_radio` should resolve from `PlayerConfig.day_yoto_daily`, `PlayerConfig.night_yoto_daily`, `PlayerConfig.day_yoto_radio`, and `PlayerConfig.night_yoto_radio` where those fields contain playable card IDs/URIs.
- If Yoto Daily/Radio require special IDs not available in config, defer friendly aliases until verified with a real account.
- Native queue support is explicitly out of scope. The requirement is app-like remote item playback: Home Assistant should be able to tell a Yoto player to start a specific card/item remotely, the same way the official app does through Yoto's APIs.

## Implementation Notes

- Remote playback commands require MQTT. If MQTT is unavailable, playback actions should fail clearly with `HomeAssistantError` while REST-backed entities remain available.
- Immediate volume and scheduled max volume are separate concepts:
  - immediate volume: `media_player.volume_level` / `client.set_volume()` over MQTT
  - scheduled cap: day/night max volume config via `client.set_player_config()` over REST
- After config writes, call a coordinator refresh or update the in-memory config optimistically and schedule a refresh.
- After playback commands, call `request_status_push()` when MQTT is connected so UI state updates quickly.
- All actions must support normal HA target selectors and multi-account setups.
- Preset examples should be documented in README so users can wire them to dashboards, automations, NFC tags, voice assistants, and HA scripts/scenes.

## Tests

Add tests for:

- `media_player.play_media` calls `YotoClient.play_card()` with the expected card/chapter/track arguments.
- `media_player.set_volume_level` converts HA 0.0-1.0 volume to the 0-100 API percentage.
- `yoto.play_card` optionally sets volume before playing.
- `yoto.set_volume_limits` writes exactly `day_max_volume_limit`, `night_max_volume_limit`, `day_time`, and `night_time` through `set_player_config()`.
- `yoto.play_preset` orders operations correctly: set volume/limits, play media, sleep timer, status request.
- MQTT unavailable produces clear HA errors for playback actions but does not unload the integration.
- Yoto Daily/Radio aliases either resolve correctly from config or return a clear validation error if not available.

## Open Questions

- Confirm whether `day_max_volume_limit` and `night_max_volume_limit` are stored as 0-100 percentages, raw 0-16 hardware values, or another Yoto-specific scale.
- Confirm how Yoto Daily and Yoto Radio IDs should be played remotely for all accounts/regions.
- Decide whether integration-managed presets belong in MVP or should start as documented HA scripts/actions.
- Confirm the exact app-style media identifiers for Yoto Daily, Yoto Radio, library cards, chapters, and tracks so HA can start those items remotely with the same practical behavior as the official app.
