# Yoto SDK

Best-in-class TypeScript SDK for the [Yoto](https://yoto.dev) REST and MQTT
APIs. Built with strong types, async/await, automatic retries, hooks,
and a resource-oriented design inspired by Speakeasy-generated SDKs.

## Installation

```bash
npm install yoto-sdk
```

Requires **Node.js 18+** (for native `fetch`).

## Quick start

### Authenticated REST calls

```typescript
import { YotoSDK } from "yoto-sdk";

const sdk = new YotoSDK({
  security: { bearerAuth: "your_access_token" },
});

// List devices
const { devices } = await sdk.devices.list();
for (const device of devices) {
  console.log(device.deviceId, device.name, device.online);
}

// Get player config
const { device } = await sdk.players.getConfig({ deviceId: "abc123" });
console.log(device.config?.dayTime);

// Get player status (requires family:device-status:view scope)
const { status } = await sdk.players.getStatus({ deviceId: "abc123" });
console.log(status.batteryLevelPercentage);

// Browse library
const { cards } = await sdk.library.getCards();
const { card } = await sdk.library.getCardDetail({ cardId: "iYIMF" });
console.log(card.content.chapters.map((c) => c.title));
```

### Device-code OAuth flow

```typescript
const sdk = new YotoSDK();

const deviceCode = await sdk.auth.startDeviceCodeFlow({
  clientId: "your_client_id",
  scope: "offline_access family:device-status:view",
});

console.log("Open this URL:", deviceCode.verificationUriComplete);

const token = await sdk.auth.completeDeviceCodeFlow({
  clientId: "your_client_id",
  deviceCode: deviceCode.deviceCode,
});

sdk.setBearerAuth(token.accessToken);
```

### Token refresh

```typescript
const token = await sdk.auth.refreshToken({
  clientId: "your_client_id",
  refreshToken: token.refreshToken,
});

sdk.setBearerAuth(token.accessToken);
```

### MQTT — real-time commands and events

```typescript
const mqtt = sdk.createMQTTClient(token.accessToken);

await mqtt.connect(["abc123"], {
  onPlayerUpdate: (playerId, event) => {
    console.log(playerId, event.playbackStatus, event.trackTitle);
  },
  onStatusUpdate: (playerId, status) => {
    console.log(playerId, status.fields.batteryLevelPercentage);
  },
  onConnection: (connected, err) => {
    console.log("MQTT connected:", connected);
  },
});

// Low-latency commands (~50 ms)
await mqtt.playCard("abc123", "iYIMF", { chapterKey: "01-INT" });
await mqtt.pause("abc123");
await mqtt.setVolume("abc123", 50);
await mqtt.setSleepTimer("abc123", 600);
await mqtt.setAmbients("abc123", 255, 0, 0);

await mqtt.disconnect();
```

### Update player settings

```typescript
await sdk.players.updateConfig({
  deviceId: "abc123",
  config: {
    dayTime: "07:30",
    dayAmbientColour: "#40bfd9",
    dayMaxVolumeLimit: 8,
    repeatAll: true,
    dayDisplayBrightnessAuto: true,
  },
});

await sdk.players.setAlarms({
  deviceId: "abc123",
  alarms: [
    {
      daysEnabled: "1111100",
      time: "07:30",
      soundId: "s1",
      volume: 8,
      enabled: true,
    },
  ],
});
```

### Error handling

```typescript
import { UnauthorizedError, ServerError, SDKError } from "yoto-sdk";

try {
  await sdk.players.getStatus({ deviceId: "abc123" });
} catch (err) {
  if (err instanceof UnauthorizedError) {
    // 401 — refresh token
  } else if (err instanceof ServerError) {
    // 5xx — retry may have already happened
    console.error(err.statusCode);
  } else if (err instanceof SDKError) {
    // Catch-all
  }
}
```

### Hooks

```typescript
const sdk = new YotoSDK({
  hooks: {
    beforeRequest: [
      {
        beforeRequest: (_ctx, req) => {
          console.log("→", req.method, req.url);
          return req;
        },
      },
    ],
    afterResponse: [
      {
        afterResponse: (_ctx, res) => {
          console.log("←", res.status);
          return res;
        },
      },
    ],
  },
});
```

### Retry configuration

```typescript
const sdk = new YotoSDK({
  retryConfig: {
    maxRetries: 5,
    retryDelayMs: 500,
    backoffFactor: 2,
    retryCodes: [408, 429, 500, 502, 503, 504],
  },
});
```

## Resources

| Resource | Methods | Description |
|----------|---------|-------------|
| `sdk.devices` | `list()` | Inventory |
| `sdk.players` | `getConfig()`, `updateConfig()`, `getStatus()`, `requestStatusPush()`, `setAlarms()` | Config & status |
| `sdk.library` | `getCards()`, `getCardDetail()`, `getGroups()` | Card library |
| `sdk.auth` | `startDeviceCodeFlow()`, `completeDeviceCodeFlow()`, `refreshToken()` | OAuth 2.0 |

## Architecture

```
YotoSDK
├── devices  →  Devices  →  BaseClient  →  fetch
├── players  →  Players  →  BaseClient  →  fetch
├── library  →  Library  →  BaseClient  →  fetch
├── auth     →  Auth     →  BaseClient  →  fetch (login.yotoplay.com)
└── createMQTTClient() → YotoMQTT → mqtt (AWS IoT)
```

## License

MIT
