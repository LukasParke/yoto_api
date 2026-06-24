/**
 * Shared enums used across the Yoto API.
 */

/** How the player is powered. */
export enum PowerSource {
  Battery = 0,
  V2Dock = 1,
  UsbC = 2,
  QiDock = 3,
}

/** State of card insertion. */
export enum CardInsertionState {
  None = 0,
  Physical = 1,
  Remote = 2,
  Streaming = 3,
}

/** Day/night mode. */
export enum DayMode {
  Unknown = -1,
  Night = 0,
  Day = 1,
}

/** Playback state. */
export enum PlaybackStatus {
  Playing = "playing",
  Paused = "paused",
  Stopped = "stopped",
}
