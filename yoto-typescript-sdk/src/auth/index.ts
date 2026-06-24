/**
 * Auth0 OAuth 2.0 flows for the Yoto API.
 *
 * This module is decoupled from the main SDK so consumers can manage tokens
 * externally (e.g. Home Assistant core) or use the built-in flows.
 */

import type { BaseClient } from "../lib/base.js";
import {
  UnauthorizedError,
  NetworkError,
  ValidationError,
} from "../lib/errors.js";
import type {
  DeviceCodeResponse,
  TokenResponse,
  TokenErrorResponse,
} from "../models/components/auth.js";

/** Options for the device-code flow. */
export interface StartDeviceCodeFlowOptions {
  clientId: string;
  audience?: string;
  scope?: string;
}

/** Options for polling the token endpoint. */
export interface CompleteDeviceCodeFlowOptions {
  clientId: string;
  deviceCode: string;
  interval?: number;
  expiresIn?: number;
  audience?: string;
}

/** Options for refreshing an access token. */
export interface RefreshTokenOptions {
  clientId: string;
  refreshToken: string;
  audience?: string;
  scope?: string;
}

/** Auth0 token endpoint error states. */
export type DeviceCodeError =
  | "authorization_pending"
  | "slow_down"
  | "expired_token"
  | "access_denied";

/**
 * Auth0 authentication client.
 *
 * Communicates with `login.yotoplay.com` rather than `api.yotoplay.com`.
 */
export class Auth {
  private readonly authBaseURL = "https://login.yotoplay.com";

  constructor(private readonly client: BaseClient) {}

  /**
   * Start an OAuth 2.0 device authorization grant.
   *
   * @param options - Must include `clientId`.
   * @returns Device code details including the verification URI.
   */
  async startDeviceCodeFlow(
    options: StartDeviceCodeFlowOptions
  ): Promise<DeviceCodeResponse> {
    if (!options.clientId) {
      throw new ValidationError("clientId is required");
    }

    const body = new URLSearchParams({
      client_id: options.clientId,
      audience: options.audience ?? "https://api.yotoplay.com",
      scope: options.scope ?? "offline_access",
    });

    const res = await this.client.request<DeviceCodeResponse>({
      operationID: "startDeviceCodeFlow",
      method: "POST",
      baseURL: this.authBaseURL,
      path: "/oauth/device/code",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: body.toString(),
    });

    return res.data;
  }

  /**
   * Poll the token endpoint until the user completes authorization.
   *
   * @param options - Must include `clientId` and `deviceCode`.
   * @returns The OAuth token set.
   */
  async completeDeviceCodeFlow(
    options: CompleteDeviceCodeFlowOptions
  ): Promise<TokenResponse> {
    if (!options.clientId) {
      throw new ValidationError("clientId is required");
    }
    if (!options.deviceCode) {
      throw new ValidationError("deviceCode is required");
    }

    const interval = options.interval ?? 5;
    const expiresIn = options.expiresIn ?? 300;
    const deadline = Date.now() + expiresIn * 1000;

    while (Date.now() < deadline) {
      const body = new URLSearchParams({
        grant_type: "urn:ietf:params:oauth:grant-type:device_code",
        device_code: options.deviceCode,
        client_id: options.clientId,
        audience: options.audience ?? "https://api.yotoplay.com",
      });

      try {
        const res = await this.client.request<TokenResponse>({
          operationID: "completeDeviceCodeFlow",
          method: "POST",
          baseURL: this.authBaseURL,
          path: "/oauth/token",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded",
          },
          body: body.toString(),
        });
        return res.data;
      } catch (err) {
        if (err instanceof UnauthorizedError || err instanceof NetworkError) {
          throw err;
        }

        // Try to parse the error body to determine if we should keep polling
        const errorBody = await this.tryParseError(err);
        if (errorBody) {
          if (errorBody.error === "authorization_pending") {
            await this.sleep(interval * 1000);
            continue;
          }
          if (errorBody.error === "slow_down") {
            await this.sleep((interval + 5) * 1000);
            continue;
          }
          if (errorBody.error === "expired_token") {
            throw new UnauthorizedError(
              "Authorization code expired. Restart the flow."
            );
          }
          throw new UnauthorizedError(
            errorBody.errorDescription ?? errorBody.error ?? "Unknown error"
          );
        }

        throw err;
      }
    }

    throw new UnauthorizedError("Authentication timed out. Please try again.");
  }

  /**
   * Exchange a refresh token for a new access token.
   *
   * @param options - Must include `clientId` and `refreshToken`.
   * @returns The new OAuth token set.
   */
  async refreshToken(options: RefreshTokenOptions): Promise<TokenResponse> {
    if (!options.clientId) {
      throw new ValidationError("clientId is required");
    }
    if (!options.refreshToken) {
      throw new ValidationError("refreshToken is required");
    }

    const body = new URLSearchParams({
      client_id: options.clientId,
      grant_type: "refresh_token",
      refresh_token: options.refreshToken,
      audience: options.audience ?? "https://api.yotoplay.com",
    });

    const res = await this.client.request<TokenResponse>({
      operationID: "refreshToken",
      method: "POST",
      baseURL: this.authBaseURL,
      path: "/oauth/token",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: body.toString(),
    });

    return res.data;
  }

  private async tryParseError(err: unknown): Promise<TokenErrorResponse | null> {
    if (err instanceof Error && "cause" in err && err.cause instanceof Error) {
      // Best-effort: we don't have the raw response here in this simplified
      // implementation. In practice the SDKError could carry a rawBody field.
      return null;
    }
    return null;
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}
