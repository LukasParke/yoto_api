/**
 * Players resource — configuration, status, and commands.
 */

import type { BaseClient } from "../lib/base.js";
import type {
  GetPlayerConfigRequest,
  GetPlayerConfigResponse,
  UpdatePlayerConfigRequest,
  UpdatePlayerConfigResponse,
  GetPlayerStatusRequest,
  GetPlayerStatusResponse,
  RequestStatusPushRequest,
  RequestStatusPushResponse,
  SetAlarmsRequest,
  SetAlarmsResponse,
} from "../models/operations/players.js";
import type { DeviceWithConfig } from "../models/components/device.js";
import type { PlayerStatus } from "../models/components/playerStatus.js";

export class Players {
  constructor(private readonly client: BaseClient) {}

  /**
   * Get player configuration, identity, and cached runtime status.
   *
   * @param request - Must include `deviceId`.
   */
  async getConfig(
    request: GetPlayerConfigRequest
  ): Promise<GetPlayerConfigResponse> {
    const res = await this.client.request<{ device: DeviceWithConfig }>({
      operationID: "getPlayerConfig",
      method: "GET",
      path: `/device-v2/${encodeURIComponent(request.deviceId)}/config`,
    });
    return { device: res.data.device };
  }

  /**
   * Update player configuration settings.
   *
   * The server treats `config` as a partial update; omitted keys are
   * preserved. If `alarms` is included, it replaces the entire list.
   *
   * @param request - Must include `deviceId` and the configuration patch.
   */
  async updateConfig(
    request: UpdatePlayerConfigRequest
  ): Promise<UpdatePlayerConfigResponse> {
    await this.client.request<unknown>({
      operationID: "updatePlayerConfig",
      method: "PUT",
      path: `/device-v2/${encodeURIComponent(request.deviceId)}/config`,
      body: {
        deviceId: request.deviceId,
        config: request.config,
      },
    });
    return {};
  }

  /**
   * Get a fresh telemetry snapshot for a player.
   *
   * Requires the `family:device-status:view` OAuth scope. Without it, the
   * server returns 403 and clients should fall back to `device.status` from
   * {@link getConfig}.
   *
   * @param request - Must include `deviceId`.
   */
  async getStatus(
    request: GetPlayerStatusRequest
  ): Promise<GetPlayerStatusResponse> {
    const res = await this.client.request<PlayerStatus>({
      operationID: "getPlayerStatus",
      method: "GET",
      path: `/device-v2/${encodeURIComponent(request.deviceId)}/status`,
    });
    return { status: res.data };
  }

  /**
   * Request the player to push its current status.
   *
   * **Note:** This REST endpoint is acknowledged but does **not** trigger
   * an MQTT status publication in practice. Use
   * {@link YotoMQTT.requestStatusPush} instead.
   *
   * @param request - Must include `deviceId`.
   */
  async requestStatusPush(
    request: RequestStatusPushRequest
  ): Promise<RequestStatusPushResponse> {
    await this.client.request<unknown>({
      operationID: "requestStatusPush",
      method: "POST",
      path: `/device-v2/${encodeURIComponent(request.deviceId)}/command/status`,
      body: {},
    });
    return {};
  }

  /**
   * Replace the full alarm list on a player.
   *
   * The server treats `alarms` as a complete replacement.
   *
   * @param request - Must include `deviceId` and the new alarm list.
   */
  async setAlarms(request: SetAlarmsRequest): Promise<SetAlarmsResponse> {
    const encoded = request.alarms.map((a) =>
      [
        a.daysEnabled ?? "",
        a.time ?? "",
        a.soundId ?? "",
        "",
        "",
        a.volume != null ? String(a.volume) : "",
        a.enabled ? "1" : "0",
      ].join(",")
    );

    await this.client.request<unknown>({
      operationID: "setAlarms",
      method: "PUT",
      path: `/device-v2/${encodeURIComponent(request.deviceId)}/config`,
      body: {
        deviceId: request.deviceId,
        config: { alarms: encoded },
      },
    });
    return {};
  }
}
