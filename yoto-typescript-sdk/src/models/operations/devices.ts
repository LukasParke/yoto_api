/**
 * Device operation request / response types.
 */

import type { Device } from "../components/device.js";

/** Request for listing devices. */
// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface ListDevicesRequest {}

/** Response from listing devices. */
export interface ListDevicesResponse {
  devices: Device[];
}
