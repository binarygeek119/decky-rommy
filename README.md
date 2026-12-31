# Decky Rommy

![Rommy interface](readmepics/aied/0.png)

A Decky Loader plugin for Steam Deck that adds a **Rommy** launcher/manager integration to Game Mode.

Rommy is a Steam-store-style web app for browsing a RomM library and downloading ROMs into a Batocera-style folder layout. This plugin makes Rommy easy to open and manage from Decky.

## Screenshot / Sample

[![Rommy sample interface](readmepics/sample.png)](readmepics/sample.png)

More screenshots: [AI-straightened](readmepics/aied/) · [Raw/cropped](readmepics/unaied/)

> **Note:** These images were taken of my ROG Ally with a phone, then run through AI to straighten/crop them. The AI messed them up a bit.  
> - `readmepics/aied/` = AI-processed pics (single format)  
> - `readmepics/unaied/` = raw images with just a simple crop

## Features

- **Steam menu entry**: Adds a `Rommy` entry in the Steam main menu (position configurable in plugin settings).
- **Native Steam page open**: Opens Rommy in Steam’s native web page (`http://localhost:8085/` by default).
- **Rommy server controls** (Decky plugin panel):
  - Start Server
  - Stop Server
  - Restart Server
  - Install Server
  - Clear Config (Reset Setup)
- **Server status**: Shows whether Rommy is running and the configured path.
- **Menu position setting**: Move the Rommy menu entry position (like Decky Chromium-style menu placement).
- **Update tools**: Check for plugin updates and install latest release from GitHub.
- **Rommy setup support**:
  - Rommy `/pair` and `/setup` routes for initial setup
  - Auto-redirect to setup when RomM base URL is blank
  - Clear config resets `config.yaml` and `bios_manifest.yaml` to blank and restarts Rommy

## Requirements

- Steam Deck (or SteamOS-compatible Decky Loader environment)
- [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader)
- Python 3 (for Rommy backend)
- A RomM server (for ROM browsing/downloads through Rommy)

## Default Paths / URLs

- Rommy URL (default): `http://localhost:8085/`
- Rommy app path on Deck (plugin-managed): `/home/deck/homebrew/plugins/decky-rommy/rommy-app`

## Installation

### Install Plugin (ZIP)

1. Download the latest `decky-rommy-vX.Y.Z.zip` from [Releases](https://github.com/binarygeek119/decky-rommy/releases).
2. In Decky Loader, install from ZIP.
3. Restart Decky/Steam if needed.

### Manual Install (SSH)

```bash
cd /tmp
curl -L -o decky-rommy.zip https://github.com/binarygeek119/decky-rommy/releases/latest/download/decky-rommy.zip
sudo rm -rf /home/deck/homebrew/plugins/decky-rommy
sudo unzip -o decky-rommy.zip -d /home/deck/homebrew/plugins
sudo systemctl restart plugin_loader.service
```

> If your release asset name includes a version (e.g. `decky-rommy-v0.1.38.zip`), use that URL instead.

## Usage

1. Open the Decky plugin panel for **Rommy**.
2. (Optional) Enter sudo password if your setup requires it for service control.
3. Click **Install Server** (first-time setup) if needed.
4. Click **Start Server**.
5. Open **Rommy** from the Steam menu (or browse to `http://localhost:8085/`).

### If Config Is Blank

- Use **Clear Config (Reset Setup)** in the plugin panel to reset Rommy config.
- Rommy will redirect to `/setup` (or open `/pair`) so you can configure RomM.

## Rommy Notes

- Rommy downloads ROMs from your RomM server into your configured library folders.
- Download status and local file state are tracked by Rommy.
- If downloads fail, check Rommy logs and verify RomM connectivity/credentials.

## Development

### Frontend (Decky plugin UI)

```bash
pnpm install
pnpm run build
```

### Repo Layout

- `main.py` - Decky backend (plugin methods, server control, update/install)
- `src/` - Decky frontend UI
- `romm/` - static site files used by the plugin
- `rommy-app/` - bundled Rommy app (backend/frontend source)

## License

See `LICENSE` (if present in this repository/release package).
