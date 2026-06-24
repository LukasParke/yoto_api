/**
 * MQTT client for Yoto's AWS IoT broker.
 *
 * Provides low-latency player commands and real-time event subscriptions.
 * Built on top of the `mqtt` package.
 */

import mqtt from "mqtt";

import { MQTTError } from "../lib/errors.js";
import type {
  PlaybackEvent,
  PlayerStatusPatch,
} from "../models/components/playerStatus.js";

function generateClientId(): string {
  const hex = "0123456789abcdef";
  let id = "";
  for (let i = 0; i < 16; i++) {
    id += hex[Math.floor(Math.random() * 16)];
  }
  return `YOTOTSK${id}`;
}

/** Callback for player updates. */
export type PlayerUpdateCallback = (playerId: string, event: PlaybackEvent) => void | Promise<void>;

/** Callback for status updates. */
export type StatusUpdateCallback = (playerId: string, status: PlayerStatusPatch) => void | Promise<void>;

/** Callback for connection state changes. */
export type ConnectionCallback = (connected: boolean, error?: Error) => void | Promise<void>;

/** Options for constructing the MQTT client. */
export interface MQTTClientOptions {
  /** Access token (JWT) used as the MQTT password. */
  accessToken: string;
  /** AWS IoT custom authorizer name. */
  authorizerName?: string;
  /** MQTT keepalive in seconds. Default: 60. */
  keepalive?: number;
}

/** MQTT client for Yoto player commands and events. */
export class YotoMQTT {
  private static readonly BROKER_URL =
    "wss://aqrphjqbp3u2z-ats.iot.eu-west-2.amazonaws.com:443";
  private static readonly DEFAULT_AUTHORIZER = "PublicJWTAuthorizer";

  private client?: mqtt.MqttClient;
  private subscribedPlayers = new Set<string>();
  private _volumeMax = new Map<string, number>();
  private _onPlayerUpdate?: PlayerUpdateCallback;
  private _onStatusUpdate?: StatusUpdateCallback;
  private _onConnection?: ConnectionCallback;

  constructor(private readonly options: MQTTClientOptions) {}

  /** Whether the MQTT client is currently connected. */
  get isConnected(): boolean {
    return this.client?.connected ?? false;
  }

  /**
   * Connect to the AWS IoT MQTT broker and subscribe to player topics.
   *
   * @param playerIds - List of device IDs to subscribe to.
   * @param callbacks - Optional event handlers.
   */
  async connect(
    playerIds: string[],
    callbacks?: {
      onPlayerUpdate?: PlayerUpdateCallback;
      onStatusUpdate?: StatusUpdateCallback;
      onConnection?: ConnectionCallback;
    }
  ): Promise<void> {
    if (this.client?.connected) {
      throw new MQTTError("MQTT client is already connected");
    }

    this._onPlayerUpdate = callbacks?.onPlayerUpdate;
    this._onStatusUpdate = callbacks?.onStatusUpdate;
    this._onConnection = callbacks?.onConnection;
    this.subscribedPlayers = new Set(playerIds);

    const authorizer =
      this.options.authorizerName ?? YotoMQTT.DEFAULT_AUTHORIZER;
    const clientId = `YOTOTSK${generateClientId().replace(/-/g, "").slice(0, 16)}`;

    return new Promise((resolve, reject) => {
      this.client = mqtt.connect(YotoMQTT.BROKER_URL, {
        username: `_?x-amz-customauthorizer-name=${authorizer}`,
        password: this.options.accessToken,
        keepalive: this.options.keepalive ?? 60,
        clientId,
        reconnectPeriod: 5000,
        connectTimeout: 30000,
      });

      this.client.on("connect", async () => {
        try {
          for (const playerId of this.subscribedPlayers) {
            await this.subscribePlayer(playerId);
          }
          await this._onConnection?.(true);
          resolve();
        } catch (err) {
          reject(err);
        }
      });

      this.client.on("message", (topic, payload) => {
        this.handleMessage(topic, payload);
      });

      this.client.on("error", (err) => {
        this._onConnection?.(false, err);
        if (!this.client?.connected) {
          reject(new MQTTError(`MQTT connection failed: ${err.message}`));
        }
      });

      this.client.on("close", () => {
        this._onConnection?.(false);
      });
    });
  }

  /** Disconnect from the broker. */
  async disconnect(): Promise<void> {
    if (!this.client) return;
    return new Promise((resolve) => {
      this.client!.end(false, {}, () => {
        this.client = undefined;
        resolve();
      });
    });
  }

  /**
   * Subscribe to an additional player after initial connection.
   *
   * @param playerId - The device ID to add.
   */
  async addPlayer(playerId: string): Promise<void> {
    if (this.subscribedPlayers.has(playerId)) return;
    this.subscribedPlayers.add(playerId);
    if (this.isConnected) {
      await this.subscribePlayer(playerId);
      await this.requestStatusPush(playerId);
    }
  }

  /**
   * Unsubscribe from a player.
   *
   * @param playerId - The device ID to remove.
   */
  async removePlayer(playerId: string): Promise<void> {
    this.subscribedPlayers.delete(playerId);
    this._volumeMax.delete(playerId);
    if (!this.isConnected || !this.client) return;

    for (const suffix of ["data/events", "data/status"]) {
      await new Promise<void>((resolve) => {
        this.client!.unsubscribe(`device/${playerId}/${suffix}`, () =>
          resolve()
        );
      });
    }
  }

  // ---------------------------------------------------------------------------
  // Player commands
  // ---------------------------------------------------------------------------

  /**
   * Play a card on the player.
   *
   * @param playerId - Target device.
   * @param cardId - Card short code (e.g. `iYIMF`).
   * @param options - Optional chapter, track, seek position, and cutoff.
   */
  async playCard(
    playerId: string,
    cardId: string,
    options?: {
      chapterKey?: string;
      trackKey?: string;
      secondsIn?: number;
      cutoff?: number;
    }
  ): Promise<void> {
    const payload: Record<string, unknown> = {
      uri: `https://yoto.io/${cardId}`,
    };
    if (options?.chapterKey != null) payload.chapterKey = options.chapterKey;
    if (options?.trackKey != null) payload.trackKey = options.trackKey;
    if (options?.secondsIn != null) payload.secondsIn = options.secondsIn;
    if (options?.cutoff != null) payload.cutOff = options.cutoff;

    await this.publish(`device/${playerId}/command/card/start`, payload);
    await this.requestStatusPush(playerId);
  }

  /** Pause playback. */
  async pause(playerId: string): Promise<void> {
    await this.publish(`device/${playerId}/command/card/pause`);
    await this.requestStatusPush(playerId);
  }

  /** Resume playback. */
  async resume(playerId: string): Promise<void> {
    await this.publish(`device/${playerId}/command/card/resume`);
    await this.requestStatusPush(playerId);
  }

  /** Stop playback. */
  async stop(playerId: string): Promise<void> {
    await this.publish(`device/${playerId}/command/card/stop`);
    await this.requestStatusPush(playerId);
  }

  /**
   * Set volume as a 0-100 percentage.
   *
   * The SDK maps the percentage to the closest raw hardware volume (0-16)
   * and clamps to the player's `volumeMax` if known.
   *
   * @param playerId - Target device.
   * @param volume - Volume percentage (0-100).
   */
  async setVolume(playerId: string, volume: number): Promise<void> {
    const maxPct = this.maxVolumePercentage(playerId);
    if (maxPct != null) {
      volume = Math.min(volume, maxPct);
    }
    const raw = this.closestVolume(volume);
    await this.publish(`device/${playerId}/command/volume/set`, { volume: raw });
    await this.requestStatusPush(playerId);
  }

  /** Set the sleep timer. */
  async setSleepTimer(playerId: string, seconds: number): Promise<void> {
    await this.publish(`device/${playerId}/command/sleep-timer/set`, {
      seconds,
    });
    await this.requestStatusPush(playerId);
  }

  /** Set ambient light color. */
  async setAmbients(
    playerId: string,
    r: number,
    g: number,
    b: number
  ): Promise<void> {
    await this.publish(`device/${playerId}/command/ambients/set`, { r, g, b });
  }

  /** Reboot the player. */
  async restart(playerId: string): Promise<void> {
    await this.publish(`device/${playerId}/command/reboot`);
  }

  /**
   * Request the player to push fresh events and status.
   *
   * This is the recommended way to refresh telemetry over MQTT.
   *
   * @param playerId - Target device.
   */
  async requestStatusPush(playerId: string): Promise<void> {
    await this.publish(`device/${playerId}/command/events/request`);
    await this.publish(`device/${playerId}/command/status/request`);
  }

  /** Inform the client of the player's hardware volume cap. */
  setVolumeMax(playerId: string, volumeMax: number | null | undefined): void {
    if (volumeMax == null) {
      this._volumeMax.delete(playerId);
    } else {
      this._volumeMax.set(playerId, volumeMax);
    }
  }

  // ---------------------------------------------------------------------------
  // Internals
  // ---------------------------------------------------------------------------

  private async subscribePlayer(playerId: string): Promise<void> {
    if (!this.client) return;
    for (const suffix of ["data/events", "data/status"]) {
      await new Promise<void>((resolve, reject) => {
        this.client!.subscribe(
          `device/${playerId}/${suffix}`,
          (err) => {
            if (err) reject(new MQTTError(`Subscribe failed: ${err.message}`));
            else resolve();
          }
        );
      });
    }
  }

  private async publish(
    topic: string,
    payload?: Record<string, unknown>
  ): Promise<void> {
    if (!this.client || !this.client.connected) {
      throw new MQTTError("MQTT client is not connected");
    }
    const data = payload ? JSON.stringify(payload) : "";
    return new Promise((resolve, reject) => {
      this.client!.publish(topic, data, (err) => {
        if (err) reject(new MQTTError(`Publish to ${topic} failed: ${err.message}`));
        else resolve();
      });
    });
  }

  private handleMessage(topic: string, payload: Buffer): void {
    const match = topic.match(/^device\/([^/]+)\/data\/(events|status)$/);
    if (!match) return;

    const [, playerId, kind] = match;
    let body: unknown;
    try {
      body = JSON.parse(payload.toString("utf-8"));
    } catch {
      return;
    }

    if (kind === "events") {
      const event = this.parseEvent(playerId, body);
      if (event) {
        const volumeMax = event.volumeMax;
        if (volumeMax != null) this.setVolumeMax(playerId, volumeMax);
        void this._onPlayerUpdate?.(playerId, event);
      }
    } else if (kind === "status") {
      const status = this.parseStatus(playerId, body);
      if (status) {
        void this._onStatusUpdate?.(playerId, status);
      }
    }
  }

  private parseEvent(playerId: string, body: unknown): PlaybackEvent | null {
    if (typeof body !== "object" || body == null) return null;
    const b = body as Record<string, unknown>;
    return {
      playerId,
      eventUtc: b.eventUtc != null ? Number(b.eventUtc) : null,
      cardId: b.cardId === "none" || b.cardId === "" ? null : String(b.cardId ?? ""),
      chapterKey: b.chapterKey != null ? String(b.chapterKey) : null,
      chapterTitle: b.chapterTitle != null ? String(b.chapterTitle) : null,
      trackKey: b.trackKey != null ? String(b.trackKey) : null,
      trackTitle: b.trackTitle != null ? String(b.trackTitle) : null,
      trackLength: b.trackLength != null ? Number(b.trackLength) : null,
      position: b.position != null ? Number(b.position) : null,
      source: b.source != null ? String(b.source) : null,
      playbackStatus: b.playbackStatus != null ? String(b.playbackStatus) : null,
      repeatAll: b.repeatAll != null ? Boolean(b.repeatAll) : null,
      streaming: b.streaming != null ? Boolean(b.streaming) : null,
      volume: b.volume != null ? Number(b.volume) : null,
      volumeMax: b.volumeMax != null ? Number(b.volumeMax) : null,
      sleepTimerSeconds: b.sleepTimerSeconds != null ? Number(b.sleepTimerSeconds) : null,
      sleepTimerActive: b.sleepTimerActive != null ? Boolean(b.sleepTimerActive) : null,
      playbackWait: b.playbackWait != null ? Boolean(b.playbackWait) : null,
      requestId: b.requestId != null ? String(b.requestId) : null,
    };
  }

  private parseStatus(
    playerId: string,
    body: unknown
  ): PlayerStatusPatch | null {
    if (typeof body !== "object" || body == null) return null;
    const src =
      "status" in body && (body as Record<string, unknown>).status != null
        ? ((body as Record<string, unknown>).status as Record<string, unknown>)
        : (body as Record<string, unknown>);

    const fields: PlayerStatusPatch["fields"] = {};

    if (src.activeCard !== undefined) {
      fields.activeCard =
        src.activeCard === "none" || src.activeCard === ""
          ? null
          : String(src.activeCard);
    }
    if (src.ssid !== undefined) fields.networkSsid = String(src.ssid);
    if (src.wifiStrength !== undefined)
      fields.wifiStrength = Number(src.wifiStrength);
    if (src.nightlightMode !== undefined)
      fields.nightlightMode = String(src.nightlightMode);
    if (src.batteryLevel !== undefined)
      fields.batteryLevelPercentage = Number(src.batteryLevel);
    if (src.volume !== undefined)
      fields.systemVolumePercentage = Number(src.volume);
    if (src.userVolume !== undefined)
      fields.userVolumePercentage = Number(src.userVolume);
    if (src.als !== undefined)
      fields.ambientLightSensorReading = Number(src.als);
    if (src.freeDisk !== undefined)
      fields.freeDiskSpaceBytes = Number(src.freeDisk);
    if (src.totalDisk !== undefined)
      fields.totalDiskSpaceBytes = Number(src.totalDisk);
    if (src.upTime !== undefined) fields.uptime = Number(src.upTime);
    if (src.utcTime !== undefined) fields.utcTime = Number(src.utcTime);
    if (src.utcOffset !== undefined)
      fields.utcOffsetSeconds = Number(src.utcOffset);
    if (src.dnowBrightness !== undefined)
      fields.currentDisplayBrightness = Number(src.dnowBrightness);
    if (src.charging !== undefined)
      fields.isCharging = Number(src.charging) !== 0;
    if (src.headphones !== undefined)
      fields.isAudioDeviceConnected = Number(src.headphones) !== 0;
    if (src.bluetoothHp !== undefined)
      fields.isBluetoothAudioConnected = Number(src.bluetoothHp) !== 0;
    if (src.bgDownload !== undefined)
      fields.isBackgroundDownloadActive = Number(src.bgDownload) !== 0;
    if (src.powerSrc !== undefined)
      fields.powerSource = Number(src.powerSrc);
    if (src.cardInserted !== undefined)
      fields.cardInsertionState = Number(src.cardInserted);
    if (src.day !== undefined) fields.dayMode = Number(src.day);
    if (src.temp !== undefined && typeof src.temp === "string") {
      const [bt, dt] = src.temp.split(":");
      if (bt && bt !== "0" && bt !== "notSupported" && bt !== "") {
        fields.batteryTemperature = Number(bt);
      }
      if (dt && dt !== "0" && dt !== "notSupported" && dt !== "") {
        fields.temperatureCelcius = Number(dt);
      }
    }

    return { playerId, fields };
  }

  private closestVolume(percentage: number): number {
    const table = [
      0, 7, 13, 19, 25, 32, 38, 44, 50, 57, 63, 69, 75, 82, 88, 94, 100,
    ];
    let closest = 0;
    let minDiff = Infinity;
    for (let i = 0; i < table.length; i++) {
      const diff = Math.abs(table[i] - percentage);
      if (diff < minDiff) {
        minDiff = diff;
        closest = i;
      }
    }
    return closest;
  }

  private maxVolumePercentage(playerId: string): number | null {
    const raw = this._volumeMax.get(playerId);
    if (raw == null) return null;
    return Math.round((raw / 16) * 100);
  }
}
