/**
 * Device identity models.
 */

/** Immutable identity for a Yoto player. */
export interface Device {
  /** Unique device identifier. */
  deviceId: string;
  /** User-assigned or default device name. */
  name: string;
  description?: string | null;
  /** SKU short code (e.g. `minie`, `v3e`). */
  deviceType?: string | null;
  /** Product line (`v1`, `v2`, `v3`, `mini`). */
  deviceFamily?: string | null;
  deviceGroup?: string | null;
  /** e.g. `gen3` */
  generation?: string | null;
  /** `mini` or `standard` */
  formFactor?: string | null;
  /** `general`, `internal` */
  releaseChannel?: string | null;
  hasUserGivenName?: boolean;
  /** Mutable online state (not part of the immutable identity). */
  online?: boolean;
}

/** Device payload from `GET /device-v2/{id}/config`. */
export interface DeviceWithConfig extends Device {
  /** Firmware version. */
  releaseChannelVersion?: string | null;
  popCode?: string | null;
  activationPopCode?: string | null;
  releaseChannelId?: string | null;
  mac?: string | null;
  geoTimezone?: string | null;
  errorCode?: string | null;
  config?: RawPlayerConfig | null;
  /** Runtime status fallback (uses short field names). */
  status?: RawDeviceStatus | null;
}

/** Raw player configuration as returned by the API. */
export interface RawPlayerConfig {
  dayTime?: string | null;
  dayDisplayBrightness?: string | null;
  ambientColour?: string | null;
  maxVolumeLimit?: string | null;
  dayYotoDaily?: string | null;
  dayYotoRadio?: string | null;
  daySoundsOff?: string | null;
  nightTime?: string | null;
  nightDisplayBrightness?: string | null;
  nightAmbientColour?: string | null;
  nightMaxVolumeLimit?: string | null;
  nightYotoDaily?: string | null;
  nightYotoRadio?: string | null;
  nightSoundsOff?: string | null;
  clockFace?: string | null;
  hourFormat?: string | null;
  bluetoothEnabled?: string | null;
  btHeadphonesEnabled?: string | boolean | null;
  headphonesVolumeLimited?: string | boolean | null;
  repeatAll?: string | boolean | null;
  shutdownTimeout?: string | null;
  displayDimTimeout?: string | null;
  displayDimBrightness?: string | null;
  locale?: string | null;
  timezone?: string | null;
  systemVolume?: string | null;
  volumeLevel?: string | null;
  logLevel?: string | null;
  showDiagnostics?: string | boolean | null;
  pauseVolumeDown?: string | boolean | null;
  pausePowerButton?: string | boolean | null;
  /** Comma-separated alarm strings. */
  alarms?: string[] | null;
}

/** Typed player configuration (client-normalized). */
export interface PlayerConfig {
  dayTime?: string | null;
  dayDisplayBrightnessAuto?: boolean | null;
  dayDisplayBrightness?: number | null;
  dayAmbientColour?: string | null;
  dayMaxVolumeLimit?: number | null;
  dayYotoDaily?: string | null;
  dayYotoRadio?: string | null;
  daySoundsOff?: boolean | null;
  nightTime?: string | null;
  nightDisplayBrightnessAuto?: boolean | null;
  nightDisplayBrightness?: number | null;
  nightAmbientColour?: string | null;
  nightMaxVolumeLimit?: number | null;
  nightYotoDaily?: string | null;
  nightYotoRadio?: string | null;
  nightSoundsOff?: boolean | null;
  clockFace?: string | null;
  hourFormat?: number | null;
  bluetoothEnabled?: boolean | null;
  btHeadphonesEnabled?: boolean | null;
  headphonesVolumeLimited?: boolean | null;
  repeatAll?: boolean | null;
  shutdownTimeout?: number | null;
  displayDimTimeout?: number | null;
  displayDimBrightness?: number | null;
  locale?: string | null;
  timezone?: string | null;
  systemVolume?: number | null;
  volumeLevel?: string | null;
  logLevel?: string | null;
  showDiagnostics?: boolean | null;
  pauseVolumeDown?: boolean | null;
  pausePowerButton?: boolean | null;
  alarms?: Alarm[];
}

/** A player alarm. */
export interface Alarm {
  /** 7-character bitmap (e.g. `1111100`). */
  daysEnabled?: string | null;
  enabled?: boolean | null;
  /** `HH:MM` format. */
  time?: string | null;
  soundId?: string | null;
  volume?: number | null;
}

/** Raw runtime status from `GET /config`'s `device.status` block. */
export interface RawDeviceStatus {
  activeCard?: string | null;
  ssid?: string | null;
  wifiStrength?: number | null;
  nightlightMode?: string | null;
  batteryLevel?: number | null;
  volume?: number | null;
  userVolume?: number | null;
  als?: number | null;
  freeDisk?: number | null;
  totalDisk?: number | null;
  upTime?: number | null;
  utcTime?: number | null;
  utcOffset?: number | null;
  charging?: number | null;
  headphones?: number | null;
  bluetoothHp?: number | null;
  bgDownload?: number | null;
  powerSrc?: number | null;
  cardInserted?: number | null;
  day?: number | null;
  temp?: string | null;
  updatedAt?: string | null;
}
