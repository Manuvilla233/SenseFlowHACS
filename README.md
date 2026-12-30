<p align="center">
  <img src="assets/logo.png" alt="SenseFlow" width="280">
</p>

<h1 align="center">SenseFlow for Home Assistant</h1>

<p align="center">
  <strong>English</strong> · <a href="README.es.md">Español</a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Manuvilla233&repository=SenseFlowHACS&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.">
  </a>
</p>

Unofficial Home Assistant integration to control **SenseFlow** smart fragrance diffusers. It uses the same cloud backend as the official app: REST API for authentication and MQTT over WebSocket for real-time control and instant state push (no polling).

Tested with model **SF101S** (firmware 1.0.67).

## Entities

For each diffuser in your account:

| Entity | Platform | Description |
|---|---|---|
| *(diffuser name)* | `switch` | Turn diffuser on / off |
| Intensity | `number` | Fragrance level from 1 to 9 |
| Light | `light` | Turn light on / off and adjust brightness |
| Pause between sprays | `sensor` | Seconds between sprays (while powered on) |
| Usage counter | `sensor` (diagnostic) | Cumulative counter reported by the diffuser |
| Wi-Fi signal | `sensor` (diagnostic) | Signal strength reported by the diffuser |

When turning the diffuser on, the hardware also turns on its light, and turning it off turns the light off as well.

## Installation

### Via HACS (recommended)

Click the **Add to HACS** button above, or add it manually:

1. In HACS, open the ⋮ menu → **Custom repositories** → add `https://github.com/Manuvilla233/SenseFlowHACS` with category **Integration**.
2. Search for **SenseFlow**, download it, and restart Home Assistant.

### Manual

Copy the `custom_components/senseflow` folder into your Home Assistant `config/custom_components/` directory and restart Home Assistant.

## Configuration

Go to **Settings → Devices & services → Add integration → SenseFlow** and sign in with your SenseFlow app email and password.

> **Using alongside the official app:** the SenseFlow server only allows one active MQTT session per account (`app_<user_id>`). If you open the official app with the same account, Home Assistant yields the connection for 60 seconds so it does not interfere, then reconnects automatically. If you want both the official app and Home Assistant connected simultaneously without interruptions, share your diffuser in the SenseFlow app with a second account and configure that second account in Home Assistant.

## Disclaimer

This is an unofficial integration and is not affiliated with or endorsed by SenseFlow. Changes to the SenseFlow cloud API may break it.
