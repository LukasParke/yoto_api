/**
 * Main SDK entry point.
 *
 * Provides typed access to every Yoto REST resource plus an integrated
 * MQTT client for real-time player control.
 */

import { BaseClient } from "../lib/base.js";
import type { SDKConfiguration } from "../lib/config.js";
import { Devices } from "./devices.js";
import { Players } from "./players.js";
import { Library } from "./library.js";
import { Auth } from "../auth/index.js";
import { YotoMQTT } from "../mqtt/index.js";

export class YotoSDK {
  private readonly client: BaseClient;

  /** Device inventory resource. */
  readonly devices: Devices;
  /** Player configuration and commands resource. */
  readonly players: Players;
  /** Card library resource. */
  readonly library: Library;
  /** Auth0 authentication flows. */
  readonly auth: Auth;

  /**
   * Create a new Yoto SDK instance.
   *
   * @example
   * ```typescript
   * const sdk = new YotoSDK({
   *   security: { bearerAuth: "eyJ..." },
   * });
   * ```
   */
  constructor(config: SDKConfiguration = {}) {
    this.client = new BaseClient(config);
    this.devices = new Devices(this.client);
    this.players = new Players(this.client);
    this.library = new Library(this.client);
    this.auth = new Auth(this.client);
  }

  /**
   * Convenience getter for the current security config.
   */
  get security(): { bearerAuth?: string } {
    return { bearerAuth: this.client.security.bearerAuth };
  }

  /**
   * Update the Bearer token at runtime (e.g. after refresh).
   *
   * @param token - The new access token.
   */
  setBearerAuth(token: string | undefined): void {
    this.client.setBearerAuth(token);
  }

  /**
   * Create an MQTT client for real-time player commands and events.
   *
   * The returned client is **not** automatically connected — call
   * `connect()` with the desired player IDs.
   *
   * @param accessToken - A valid JWT access token.
   * @returns A new `YotoMQTT` instance.
   */
  createMQTTClient(accessToken: string): YotoMQTT {
    return new YotoMQTT({ accessToken });
  }
}
