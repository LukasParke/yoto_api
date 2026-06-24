# Yoto

Home Assistant custom integration for Yoto players.

## Overview

This integration connects Home Assistant to Yoto players using the official Yoto API, enabling remote playback control, status monitoring, and scheduled volume limits.

## Installation

### HACS (recommended)

1. Add this repository as a custom repository in HACS.
2. Search for "Yoto" and install.
3. Restart Home Assistant.
4. Add the integration via **Settings > Devices & Services > Add Integration**.

### Manual

1. Copy the `custom_components/yoto` folder into your Home Assistant `custom_components` directory.
2. Restart Home Assistant.
3. Add the integration via **Settings > Devices & Services > Add Integration**.

## Setup

You will need a Yoto developer `client_id` from [https://yoto.dev](https://yoto.dev). The integration uses a device-code flow to authenticate your account securely.

## Supported Features

- Media player control (play, pause, stop, volume, seek)
- Sensor and binary sensor telemetry (battery, connectivity, charging, Wi-Fi)
- Scheduled day/night volume limits (`number` and `time` entities)
- Scene-friendly actions: play card, play preset, set sleep timer, request status
- Live MQTT push updates with REST fallback

## Documentation

See the [master plan](00-master-plan.md) for architecture and implementation details.

## Development

```bash
pip install -r requirements-dev.txt
```

Run linting with `ruff` and tests with `pytest`.
