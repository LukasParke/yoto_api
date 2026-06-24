# Phase 1c Report – Yoto Entity Base & __init__ Setup

## Summary
Implemented `entity.py` and updated `__init__.py` per the master-plan and task requirements.

## Files Changed
- `yoto-ha/custom_components/yoto/entity.py` (new)
- `yoto-ha/custom_components/yoto/__init__.py` (updated)

## entity.py
- `YotoEntity` extends `CoordinatorEntity[YotoDataUpdateCoordinator]`.
- `__init__` stores `player_id`, `entity_description`, and builds a stable `unique_id` from `coordinator.account_id`, `player_id`, and `description.key`.
- `player` property looks up `coordinator.data.players` by `player_id`.
- `available` returns `True` only when the player exists and `player.status.is_online` is `True`.
- `device_info` returns a `DeviceInfo` with:
  - `manufacturer="Yoto"`
  - `model` from `player.info.model`, falling back to `player.device.model`, then `"Yoto Player"`
  - `identifiers={(DOMAIN, player_id)}`
  - `name` from `player.device.name`
- `_attr_has_entity_name = True` is set at class level.

## __init__.py
- Added `YotoRuntimeData` dataclass to hold `client` and `coordinator`.
- `async_setup_entry`:
  - Creates `YotoClient` with HA shared aiohttp session and `client_id` from `entry.data`.
  - Hydrates token via `set_refresh_token`.
  - Instantiates `YotoDataUpdateCoordinator`, runs first refresh, starts MQTT.
  - Stores runtime data on `entry.runtime_data`.
  - Forwards platform setups for all platforms in `PLATFORMS`.
- `async_unload_entry`:
  - Unloads platforms, stops MQTT, closes client, returns `True`.
- `async_reload_entry`:
  - Unloads then re-setups the entry.

## Validation
- Both files parsed successfully with `ast.parse`.
- No runtime validation attempted because `coordinator.py` does not yet exist.

## Risks / Open Questions
- `coordinator.account_id` and coordinator MQTT methods are forward references; they will be satisfied when `coordinator.py` is implemented in the next phase.
- `YotoDataUpdateCoordinator` data object must expose `.players` dict for `YotoEntity.player` to work.
- `async_unload_entry` always returns `True` even if platform unloading fails; this matches the task spec but could be hardened later.
