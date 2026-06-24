/**
 * Devices resource — list and discover Yoto players.
 */

import type { BaseClient } from "../lib/base.js";
import type {
  ListDevicesRequest,
  ListDevicesResponse,
} from "../models/operations/devices.js";
import type { Device } from "../models/components/device.js";

export class Devices {
  constructor(private readonly client: BaseClient) {}

  /**
   * List all Yoto players associated with the authenticated account.
   *
   * @param request - Empty request object (reserved for future filters).
   * @returns The list of devices with their online state.
   */
  async list(_request: ListDevicesRequest = {}): Promise<ListDevicesResponse> {
    const res = await this.client.request<{ devices: Device[] }>({
      operationID: "listDevices",
      method: "GET",
      path: "/device-v2/devices/mine",
    });
    return { devices: res.data.devices ?? [] };
  }
}
