/**
 * Player operation request / response types.
 */

import type {
  DeviceWithConfig,
  PlayerConfig,
  Alarm,
} from "../components/device.js";
import type { PlayerStatus } from "../components/playerStatus.js";

/** Request to get player configuration. */
export interface GetPlayerConfigRequest {
  /** The Yoto device ID. */
  deviceId: string;
}

/** Response from getting player configuration. */
export interface GetPlayerConfigResponse {
  device: DeviceWithConfig;
}

/** Request to update player configuration. */
export interface UpdatePlayerConfigRequest {
  /** The Yoto device ID. */
  deviceId: string;
  /** Partial configuration update. */
  config: Partial<PlayerConfig>;
}

/** Response from updating player configuration. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface UpdatePlayerConfigResponse {}

/** Request to get player status. */
export interface GetPlayerStatusRequest {
  /** The Yoto device ID. */
  deviceId: string;
}

/** Response from getting player status. */
export interface GetPlayerStatusResponse {
  status: PlayerStatus;
}

/** Request to push player status via REST. */
export interface RequestStatusPushRequest {
  /** The Yoto device ID. */
  deviceId: string;
}

/** Response from requesting a status push. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface RequestStatusPushResponse {}

/** Request to update alarms. */
export interface SetAlarmsRequest {
  /** The Yoto device ID. */
  deviceId: string;
  /** Complete alarm list (server treats this as a replacement). */
  alarms: Alarm[];
}

/** Response from updating alarms. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface SetAlarmsResponse {}
