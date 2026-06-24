/**
 * Player status / telemetry models.
 */

import type { PowerSource, CardInsertionState, DayMode } from "../../types/enums.js";

/** Typed player status from `GET /device-v2/{id}/status`. */
export interface PlayerStatus {
  deviceId: string;
  isOnline?: boolean | null;
  updatedAt?: string | null;
  uptime?: number | null;
  utcTime?: number | null;
  utcOffsetSeconds?: number | null;
  batteryLevelPercentage?: number | null;
  isCharging?: boolean | null;
  powerSource?: PowerSource | null;
  networkSsid?: string | null;
  wifiStrength?: number | null;
  averageDownloadSpeedBytesSecond?: number | null;
  isBackgroundDownloadActive?: boolean | null;
  freeDiskSpaceBytes?: number | null;
  totalDiskSpaceBytes?: number | null;
  activeCard?: string | null;
  cardInsertionState?: CardInsertionState | null;
  systemVolumePercentage?: number | null;
  userVolumePercentage?: number | null;
  isAudioDeviceConnected?: boolean | null;
  isBluetoothAudioConnected?: boolean | null;
  nightlightMode?: string | null;
  dayMode?: DayMode | null;
  ambientLightSensorReading?: number | null;
  temperatureCelcius?: number | null;
  batteryTemperature?: number | null;
  currentDisplayBrightness?: number | null;
}

/** Live playback event pushed over MQTT. */
export interface PlaybackEvent {
  playerId: string;
  eventUtc?: number | null;
  cardId?: string | null;
  chapterKey?: string | null;
  chapterTitle?: string | null;
  trackKey?: string | null;
  trackTitle?: string | null;
  trackLength?: number | null;
  position?: number | null;
  source?: string | null;
  playbackStatus?: string | null;
  repeatAll?: boolean | null;
  streaming?: boolean | null;
  /** Raw hardware volume (0-16), NOT a percentage. */
  volume?: number | null;
  /** User-configured cap (0-16). */
  volumeMax?: number | null;
  sleepTimerSeconds?: number | null;
  sleepTimerActive?: boolean | null;
  playbackWait?: boolean | null;
  requestId?: string | null;
}

/** Partial update for a playback event (from MQTT). */
export interface PlaybackEventPatch {
  playerId: string;
  fields: Partial<Omit<PlaybackEvent, "playerId">>;
}

/** Partial update for player status (from MQTT). */
export interface PlayerStatusPatch {
  playerId: string;
  fields: Partial<Omit<PlayerStatus, "deviceId">>;
}
