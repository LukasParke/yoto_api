# Yoto Home Assistant Integration — Phase 4 Review

**Date:** 2026-06-08  
**Scope:** `yoto-ha/custom_components/yoto/` (all Python, JSON, YAML files)  
**Method:** Static analysis, `ast.parse` on all Python files, JSON validity checks, undefined-name scan.

---

## 1. Validation Results

### 1.1 Python Syntax (`ast.parse`)
All 12 Python files parsed successfully with no `SyntaxError`.

| File | Status |
|------|--------|
| `__init__.py` | ✅ PASS |
| `binary_sensor.py` | ✅ PASS |
| `config_flow.py` | ✅ PASS |
| `const.py` | ✅ PASS |
| `coordinator.py` | ✅ PASS |
| `diagnostics.py` | ✅ PASS |
| `entity.py` | ✅ PASS |
| `media_player.py` | ✅ PASS |
| `number.py` | ✅ PASS |
| `sensor.py` | ✅ PASS |
| `services.py` | ✅ PASS |
| `time.py` | ✅ PASS |

### 1.2 JSON Validity
All JSON files are well-formed.

| File | Status |
|------|--------|
| `manifest.json` | ✅ PASS |
| `strings.json` | ✅ PASS |
| `translations/en.json` | ✅ PASS |
| `hacs.json` | ✅ PASS |

### 1.3 Undefined-Name Scan
A custom AST scan confirmed no undefined names in any file (except false positives for `except ... as err` bindings, which are correctly scoped).

---

## 2. Critical Issues

**None remaining.** All critical blockers identified in the initial review pass have been resolved:

- ✅ `_LOGGER` now imported in `config_flow.py`
- ✅ `Mapping` now imported in `config_flow.py`
- ✅ `coordinator.account_id` now defined in `coordinator.py`
- ✅ `is_mqtt_connected` now used consistently as a method call
- ✅ `PLATFORMS` no longer references missing platform files
- ✅ Service lifecycle is now entry-safe with reference counting in `__init__.py`
- ✅ MQTT startup is now gated on the `enable_mqtt` option
- ✅ `YotoEntity.available` no longer hides the `online` binary sensor when offline
- ✅ `media_player.py` listener leak fixed with proper unsubscribe via `config_entry.async_on_unload`

---

## 3. High-Priority Issues

**None remaining.**

---

## 4. Medium-Priority Issues (Non-blocking)

### 4.1 Missing `cannot_connect` translation
- **File:** `custom_components/yoto/strings.json`
- **Issue:** The error key `cannot_connect` is used in `config_flow.py` but missing from translations. HA will display the raw key string.
- **Fix:** Add `"cannot_connect": "Failed to connect, please check your client ID."` under `config.error`.

### 4.2 Duplicate `YotoRuntimeData` definition
- **File:** `custom_components/yoto/coordinator.py` (lines 48–52)
- **Issue:** Same dataclass is already defined in `__init__.py`. `coordinator.py` defines it locally but never exports it.
- **Fix:** Remove the duplicate from `coordinator.py`.

### 4.3 Dead code: `async_refresh_status`
- **File:** `custom_components/yoto/coordinator.py` (lines 116–139)
- **Issue:** Defined but never invoked.
- **Fix:** Remove or wire up to a timer.

### 4.4 Unimplemented media player commands
- **File:** `custom_components/yoto/media_player.py` (lines 221–236)
- **Issue:** `async_media_next_track`, `async_media_previous_track`, and `async_media_seek` are stubs that only log debug, yet the features are advertised in `SUPPORTED_FEATURES`.
- **Fix:** Implement the commands or remove the feature flags.

### 4.5 `number.py` truncates floats
- **File:** `custom_components/yoto/number.py` (line 93)
- **Issue:** `int(value)` silently truncates floats.
- **Fix:** Use `round(value)` or validate input.

### 4.6 `time.py` passes raw `time` object to API
- **File:** `custom_components/yoto/time.py` (line 84)
- **Issue:** `async_set_value` passes a `datetime.time` object directly to `set_player_config`. The API may expect an ISO string or integer.
- **Fix:** Confirm API contract and convert appropriately.

---

## 5. Low-Priority / Notes

### 5.1 Redundant `unique_id` assignments
- **File:** `sensor.py`, `binary_sensor.py`, `number.py`, `time.py`, `media_player.py`
- **Issue:** Subclasses overwrite `_attr_unique_id` with the same value already set by `YotoEntity.__init__`.
- **Fix:** Remove redundant assignments.

### 5.2 Empty `codeowners`
- **File:** `custom_components/yoto/manifest.json`
- **Issue:** `"codeowners": []` provides no maintainer contact.
- **Fix:** Add GitHub handles.

### 5.3 Missing progress translations
- **File:** `custom_components/yoto/strings.json`
- **Issue:** `async_show_progress` steps lack `progress` translation keys.
- **Fix:** Add under `config.step.device_code.progress` and `config.step.reauth_confirm.progress`.

### 5.4 No unit tests
- **File:** `yoto-ha/tests/`
- **Issue:** Only an empty `__init__.py` exists.
- **Fix:** Add tests for config flow, coordinator, entities, and services.

### 5.5 Token refresh strategy
- **File:** `custom_components/yoto/coordinator.py`
- **Note:** The coordinator relies on the `YotoClient` library to auto-refresh tokens internally. If the library does not auto-refresh, expired access tokens will trigger `ConfigEntryAuthFailed` rather than a silent refresh. This behavior is correct only if the client handles refresh transparently.

---

## 6. Architecture Assessment

### 6.1 `__init__.py`
- **Correct:** Uses `entry.runtime_data`, forwards platforms, gates MQTT on options, reference-counts service registration.

### 6.2 `coordinator.py`
- **Correct:** Handles auth errors → `ConfigEntryAuthFailed`, syncs MQTT subscriptions, persists rotated tokens.

### 6.3 `config_flow.py`
- **Correct:** Device-code flow, reauth, options flow all implemented properly.

### 6.4 `entity.py`
- **Correct:** Clean base with `device_info`, `player` shortcut, and sensible `available` logic.

### 6.5 Platforms
- **Correct:** Consistent entity descriptions, proper inheritance, defensive `getattr` chains.

### 6.6 `services.py`
- **Correct:** Schemas, device target resolution, and preset alias resolution are all sound.

---

## 7. Summary

| Severity | Count | Description |
|----------|-------|-------------|
| 🔴 Critical | 0 | All previously identified blockers have been resolved. |
| 🟠 High | 0 | — |
| 🟡 Medium | 6 | Missing translation, duplicate dataclass, dead code, stubs, truncation, time format. |
| 🟢 Low | 5 | Redundancy, empty codeowners, missing progress translations, no tests, token refresh assumption. |

**Bottom line:** The integration architecture is sound and follows modern Home Assistant patterns. There are no remaining runtime blockers. The remaining issues are non-blocking polish items that should be addressed before a production release.
