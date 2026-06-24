/**
 * Yoto SDK — TypeScript client for the Yoto REST and MQTT APIs.
 *
 * ## Quick start
 *
 * ```typescript
 * import { YotoSDK } from "yoto-sdk";
 *
 * const sdk = new YotoSDK({
 *   security: { bearerAuth: "your_access_token" },
 * });
 *
 * const { devices } = await sdk.devices.list();
 * console.log(devices);
 * ```
 *
 * @module
 */

// Core
export { BaseClient, type APIResponse, type HTTPMetadata } from "./lib/base.js";
export {
  SDKError,
  UnauthorizedError,
  ForbiddenError,
  ClientError,
  ServerError,
  ParseError,
  NetworkError,
  ValidationError,
  MQTTError,
} from "./lib/errors.js";
export {
  type SDKConfiguration,
  type SecurityConfig,
  type RetryConfig,
  type ServerEnv,
  SERVER_URLS,
} from "./lib/config.js";
export { type Hooks, type BeforeRequestHook, type AfterResponseHook, type AfterErrorHook } from "./lib/hooks.js";

// Types / enums
export { PowerSource, CardInsertionState, DayMode, PlaybackStatus } from "./types/enums.js";
export { VOLUME_MAPPING_INVERTED, LIGHT_COLORS, HEX_COLORS, POWER_SOURCE_LABELS } from "./types/index.js";

// Models — components
export type {
  Device,
  DeviceWithConfig,
  RawPlayerConfig,
  PlayerConfig,
  RawDeviceStatus,
  Alarm,
} from "./models/components/device.js";
export type {
  PlayerStatus,
  PlaybackEvent,
  PlaybackEventPatch,
  PlayerStatusPatch,
} from "./models/components/playerStatus.js";
export type { LibraryCard, CardDetail, Chapter, Track } from "./models/components/card.js";
export type { CardGroup } from "./models/components/group.js";
export type { Token, DeviceCodeResponse, TokenResponse } from "./models/components/auth.js";

// Models — operations
export type {
  ListDevicesRequest,
  ListDevicesResponse,
} from "./models/operations/devices.js";
export type {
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
} from "./models/operations/players.js";
export type {
  GetCardLibraryRequest,
  GetCardLibraryResponse,
  GetCardDetailRequest,
  GetCardDetailResponse,
  GetCardGroupsRequest,
  GetCardGroupsResponse,
} from "./models/operations/library.js";

// Auth
export { Auth, type StartDeviceCodeFlowOptions, type CompleteDeviceCodeFlowOptions, type RefreshTokenOptions } from "./auth/index.js";

// MQTT
export {
  YotoMQTT,
  type MQTTClientOptions,
  type PlayerUpdateCallback,
  type StatusUpdateCallback,
  type ConnectionCallback,
} from "./mqtt/index.js";

// SDK resources
export { Devices } from "./sdk/devices.js";
export { Players } from "./sdk/players.js";
export { Library } from "./sdk/library.js";

// Main SDK
export { YotoSDK } from "./sdk/sdk.js";
