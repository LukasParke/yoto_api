/**
 * Authentication models.
 */

/** OAuth 2.0 token. */
export interface Token {
  accessToken?: string;
  refreshToken?: string;
  idToken?: string;
  scope?: string;
  tokenType?: string;
  /** ISO 8601 expiry timestamp. */
  validUntil?: string;
}

/** Response from `POST /oauth/device/code`. */
export interface DeviceCodeResponse {
  deviceCode: string;
  userCode: string;
  verificationUri: string;
  verificationUriComplete: string;
  expiresIn: number;
  interval: number;
}

/** Response from `POST /oauth/token`. */
export interface TokenResponse {
  accessToken: string;
  refreshToken: string;
  idToken?: string;
  expiresIn: number;
  tokenType: string;
  scope?: string;
}

/** Error response from the token endpoint. */
export interface TokenErrorResponse {
  error: string;
  errorDescription?: string;
}
