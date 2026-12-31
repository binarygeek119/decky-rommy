# Rommy — Plan

## 1. Goal

**Rommy** is a Steam-store-themed web app for browsing a [RomM](https://github.com/rommapp/romm) library and downloading ROMs into a **Batocera-style** folder layout.

RomM is the single source of truth. Rommy does **not** scan, enrich, or own metadata/artwork — it reads everything from the RomM API and presents it in a richer, store-like browsing experience, then downloads selected ROMs to local storage.

### Core requirements (from brief)
- **Python backend** that:
  - hosts/serves the web frontend
  - handles downloading ROMs (from RomM to local disk)
  - exposes an API so other tools can plug into it
- **Web frontend** themed like a Steam store page
- **All data comes from RomM itself** (platforms, games, metadata, artwork, download URLs)
- **Batocera `/userdata/roms/` folder layout** used as the template for where ROMs are stored (one lowercase shortname folder per system)
- **PS2 OPL rename (setting):** optional renaming of PS2 ROMs from OPL naming to human-readable naming using a game ID source file (e.g. `SCES_509.69.Kingdom Hearts.iso` -> `Kingdom Hearts.iso`)

### Non-goals (v1)
- Not a replacement for RomM (no scanning, no metadata scraping, no DB of ROM metadata)
- No in-browser emulation (RomM already does this; can link out later)
- No user/account system of Rommy's own (RomM auth is proxied/used; local plugin API can use a simple API key)
- No piracy features (no ROM sources other than the configured RomM instance)

---

## 2. High-level architecture

```
+---------------------------+        HTTPS         +----------------------+
|        Web Browser        | <------------------> |     Rommy (Python)   |
|  (Steam-themed frontend)  |   serves SPA + API   |  FastAPI + static UI |
+---------------------------+                      +----------+-----------+
                                                              |
                                         +--------------------+--------------------+
                                         |                                         |
                                   RomM REST API                              Local filesystem
                              (source of truth)                        /roms/<batocera-shortname>/
                           platforms, roms, assets,                      (Batocera folder template)
                           search, auth, downloads
```

**Key idea:** the backend acts as both (1) a **RomM client/proxy** for the UI (so the browser never needs direct RomM credentials/CORS setup) and (2) a **download manager** that writes files into Batocera-named system folders.

---

## 3. Backend (Python)

### 3.1 Tech stack
- **Python 3.12+**
- **FastAPI** (API + serves static frontend + OpenAPI docs for plugin authors)
- **uvicorn** (ASGI server)
- **httpx** (async RomM API client / streaming downloads)
- **pydantic / pydantic-settings** (config + schemas)
- **SQLite** (small local state: download jobs/history, system mapping overrides) — via `sqlite3` or `aiosqlite`; no heavy ORM required
- **PyYAML** (optional, for the Batocera system map config)

Single process, no external DB required.

### 3.2 Responsibilities / modules

```
backend/
  app/
    main.py              # FastAPI app, mounts API + serves frontend static files
    config.py            # settings (env / config file)
    romm_client.py       # RomM API client (auth, platforms, roms, assets, download stream)
    systems/
      batocera_map.py    # RomM platform <-> Batocera shortname mapping
      batocera_systems.yaml  # default mapping/template (the folder list)
      ps2_gameids.py     # OPL gameid lookup + PS2 filename rename logic
    downloads/
      manager.py         # download queue/worker, progress, resume-safe writes
      models.py          # download job state
    api/
      routes_romm.py     # browse/search endpoints (proxy to RomM, normalized for UI)
      routes_downloads.py# enqueue/list/cancel download jobs
      routes_systems.py  # system mapping + local library status
      routes_plugins.py  # stable, versioned plugin-facing API (/api/v1/...)
    models/              # pydantic schemas
```

### 3.3 RomM integration (data source)
All catalog data is fetched from RomM. The backend wraps RomM endpoints the UI needs (exact RomM routes to confirm against the target RomM version during implementation):

- **Auth:** support RomM API key/token and/or basic auth (configured in Rommy). Rommy stores creds server-side; browser never sees them.
- **Platforms:** list platforms / system metadata.
- **ROMs:** list, filter by platform, search, ROM detail (summary, metadata, genres, release info, ratings, play stats as exposed by RomM).
- **Assets/artwork:** proxy or pass-through RomM cover/screenshot URLs (so the UI can render Steam-like hero/cover art).
- **Download:** stream ROM file(s) from RomM's ROM download endpoint to local disk.

The UI talks only to Rommy (`/api/...`). Rommy talks to RomM. This keeps one origin, hides credentials, and gives a stable surface for plugins.

### 3.4 Download manager
- **Input:** `rom_id` (and optionally specific file id for multi-file ROMs).
- **Resolution:** look up ROM + its platform in RomM -> resolve Batocera target folder via mapping -> build destination path.
- **Destination layout (Batocera template):**
  ```
  <ROMM_LIBRARY_ROOT>/roms/<batocera_shortname>/<rom_filename>
  ```
  where `ROMM_LIBRARY_ROOT` is configurable (e.g. a mounted `/userdata` or any local path). Default mirrors Batocera: `<root>/roms/<system>/...`
- **Behavior:**
  - stream download (no huge memory use), write to `.part` then atomic rename
  - skip/overwrite policy configurable (default: skip if same size/hash exists)
  - track state: `queued | downloading | completed | failed | cancelled`, bytes/total, speed, error
  - handle multi-disc / multi-file ROMs (preserve filenames; optional subfolder per game)
  - safe filename sanitization; never write outside the configured root
- **PS2 OPL -> human-readable rename (configurable setting):**
  - Applies when the target system is `ps2` and the setting is enabled.
  - Detect OPL filename pattern: `<GAMEID>.<Name>.<ext>` where GAMEID matches `XXXX_###.##` (e.g. `SCES_509.69.Kingdom Hearts.iso`).
  - Look up the game ID in the bundled `resources/ps2_gameids.txt` map (`<ID> <Human Name>` per line, 13k+ entries) to get the canonical human name.
  - If the ID is found, rename to `<Human Name>.<ext>` (e.g. `Kingdom Hearts.iso`). If not found, fall back to stripping the ID prefix and keeping the embedded name (`SCES_509.69.Kingdom Hearts.iso` -> `Kingdom Hearts.iso`).
  - Preserve the real file extension; sanitize the final filename; never alter non-PS2 systems.
  - Source file: `resources/ps2_gameids.txt` (bundled copy); allow overriding the path in config.
- **Concurrency:** small worker pool / asyncio queue (configurable max parallel downloads).
- **Persistence:** jobs/history in SQLite so progress survives restarts.

### 3.5 Batocera system mapping
RomM identifies platforms by slug/id/name; Batocera uses short folder names. Rommy ships a default mapping and lets the user override it.

- **Default map file:** `batocera_systems.yaml` containing the canonical Batocera shortnames (from the template) and their RomM slug aliases, e.g.:
  ```yaml
  systems:
    snes:
      batocera: snes
      aliases: [snes, super-nintendo, super-famicom, sfc]
    megadrive:
      batocera: megadrive
      aliases: [genesis-slash-megadrive, megadrive, genesis]
    psx:
      batocera: psx
      aliases: [ps, psx, playstation]
    # ... full list from Batocera template
  ```
- **Resolution order:** user override -> exact alias match -> normalized name match -> fallback (sanitized RomM slug) with a warning.
- **Template coverage:** include all Batocera folders provided (Nintendo, Sega, Sony, Atari, NEC/SNK, MS/home computers, Commodore, Sinclair/Amstrad/Acorn, Other, Arcade, Engines/ports/fantasy). Unknown RomM platforms still download to a safe fallback folder and are flagged in the UI.
- **API:** expose mapping + "unmapped platforms" so users/plugins can correct mappings.

### 3.6 Plugin API (stable, for other tools)
Versioned under `/api/v1/` with OpenAPI docs (`/api/docs`). Designed so other tools (scripts, launchers, automation) can plug in.

Suggested endpoints:
- `GET  /api/v1/health` — status, RomM connectivity
- `GET  /api/v1/systems` — mapped systems + local paths + ROM counts
- `GET  /api/v1/systems/{id}/roms` — list ROMs (from RomM) for a system
- `GET  /api/v1/roms` — search/list (q, platform, page)
- `GET  /api/v1/roms/{id}` — ROM detail
- `POST /api/v1/downloads` — enqueue download `{ rom_id, file_ids? }`
- `GET  /api/v1/downloads` — list jobs / filter by status
- `GET  /api/v1/downloads/{id}` — job status/progress
- `DELETE /api/v1/downloads/{id}` — cancel
- `POST /api/v1/library/scan-local` — (optional) report what's already present locally
- `GET  /api/v1/events` — SSE stream for download progress (nice for plugins/UIs)

Auth for plugins: simple `X-API-Key` (configured) or disabled on trusted LAN; RomM creds never exposed.

---

## 4. Frontend (web)

### 4.1 Tech stack
- **Vite + React + TypeScript** (simple SPA, builds to static assets)
- **React Router** (pages)
- **TanStack Query** (data fetching/caching against Rommy API)
- **CSS** (custom, Steam-inspired; no heavy UI framework needed) — CSS variables for the Steam palette
- Built output served by FastAPI (`StaticFiles` mount) — fulfills "python hosts the server for the web frontend"

(Alternative kept open: plain server-rendered Jinja2 templates if we want zero Node build; SPA is better for the Steam-like interactive browsing.)

### 4.2 Steam-store-themed UI (pages & layout)

**Global shell (Steam-like):**
- Dark top nav bar: Rommy logo/wordmark, links (Store/Home, Library/Systems, Downloads, Settings), search bar, RomM connection status.
- Color palette inspired by Steam: background `#171a21` / `#1b2838`, panels `#2a475e`/`#16202d`, accent `#66c0f4` / `#1a9fff`, text `#c7d5e0`.
- Wide, image-forward layout with horizontal shelves.

**Pages:**
1. **Home / Storefront**
   - Featured hero carousel (big banner art from RomM screenshots/covers) with title, platform, "Download" CTA
   - Horizontal shelves: "Recently added" (from RomM), "By platform" rows, "Continue downloading" / local activity
   - Platform quick-browse strip (icons/labels)
2. **System / Platform page** (Steam category page feel)
   - Platform hero/header, game grid with cover art, sort/filter (name, year, genre, rating)
3. **Game detail page (core — Steam store page layout)**
   - Title + breadcrumb (All Systems > SNES > Game)
   - Left/main column: big screenshot/media carousel, description/summary
   - Right/sidebar: cover art, **Download** button (primary CTA), platform, release year, genre, publisher/developer, rating, file info/size, "Downloaded / Not downloaded" status
   - Below: metadata/details block, related games (same platform/series if available)
4. **Downloads page**
   - Queue + active progress bars + completed/failed history, cancel/retry
5. **Settings page**
   - RomM connection (URL, API key) + test connection
   - Library root path (Batocera roms root)
   - System mapping overrides (RomM platform -> Batocera folder)
   - Download behavior (concurrency, overwrite/skip)
   - PS2 options: toggle "Rename OPL names to human-readable" (uses gameid map)

**UX notes:**
- Artwork/images sourced from RomM (proxied) so "all data comes from RomM itself".
- Clear "Source: RomM" / connection indicator; graceful empty/error states when RomM unreachable.
- Responsive enough for desktop + tablet (handheld-browser friendly is a plus).

---

## 5. Data & configuration

### 5.1 Config (env / config.yaml)
```yaml
romm:
  base_url: "http://romm.local:8080"
  api_key: "..."            # or username/password
library:
  root: "/userdata/roms"     # Batocera-style root; Rommy writes <root>/<system>/
  overwrite: false
  ps2_rename_opl: true       # rename PS2 OPL names (SCES_509.69.Name.iso) to human-readable (Name.iso)
  ps2_gameids_path: "./resources/ps2_gameids.txt"  # OPL ID -> name source
downloads:
  max_concurrent: 2
server:
  host: "0.0.0.0"
  port: 8080
  plugin_api_key: "change-me"
```
Env vars override (e.g. `ROMMY_ROMM__BASE_URL`).

### 5.2 Local state (SQLite)
- `download_jobs` (id, rom_id, rom_name, platform, target_path, status, progress, size, error, timestamps)
- `system_overrides` (romm_platform_slug -> batocera_folder)
- (optional) small cache for platform mapping

No ROM metadata DB — RomM remains authoritative.

---

## 6. Proposed project structure

```
Rommy/
  PLAN.md
  README.md
  pyproject.toml              # backend deps (uv/poetry/pip)
  config.example.yaml
  backend/
    app/                      # FastAPI app (as above)
    tests/
  frontend/
    package.json
    src/
      api/                    # typed client for Rommy API
      components/             # Shelf, Hero, GameCard, MediaCarousel, DownloadButton...
      pages/                  # Home, Platform, GameDetail, Downloads, Settings
      styles/                 # steam theme tokens + global styles
  resources/
    ps2_gameids.txt           # OPL PS2 game ID -> human-readable name map (source data)
  scripts/
```

Build/deploy: frontend builds to `frontend/dist`; backend serves it as static files.

---

## 7. Milestones

1. **Foundation**
   - FastAPI skeleton, config, health endpoint
   - RomM client (auth + list platforms + list/search ROMs + ROM detail)
   - Serve a placeholder frontend
2. **Batocera mapping + downloads**
   - Ship `batocera_systems.yaml` with full Batocera template
   - Download manager (stream to `<root>/<system>/`, job tracking, progress)
   - PS2 OPL rename: load `ps2_gameids.txt`, apply rename when enabled for `ps2`
   - Downloads API + SSE progress
3. **Frontend — Steam UI**
   - App shell + Steam theme
   - Home storefront (hero + shelves) powered by RomM data
   - Platform page + Game detail page (Steam store layout) with Download action
   - Downloads + Settings pages
4. **Plugin API & polish**
   - Versioned `/api/v1` surface + OpenAPI docs
   - System mapping overrides UI/API
   - "Already downloaded" detection, error handling, empty states


---

## 8. Assumptions & open questions (to confirm)

- **Rommy is a companion to an existing RomM server** (not a fork/replacement). Confirmed by "all data needs to come from romm itself".
- **"Handle the downloading"** means download ROM files from RomM to local Batocera folders (like romm-o-cera), not fetching from the internet.
- **RomM version/API:** target current RomM API (v3+); confirm exact endpoints/auth scheme against the deployed RomM version during implementation.
- **Where it runs:** ideally on/near the Batocera box or a host that mounts Batocera storage (so it can write `/userdata/roms/`).
- **Auth model:** single-user/home-lab default; optional API key for plugin access. (RomM multi-user/permissions can be passed through later if needed.)
- **Multi-file ROMs / archives:** confirm preferred behavior (keep archive as-is vs extract; subfolder per game) — default to keeping files as provided by RomM.
- **Legal:** Rommy only moves files the user already has in their RomM library; no built-in ROM sourcing (same stance as RomM).

---

## 9. Batocera folder template (reference)

Rommy treats these as the canonical system folders (one per system), under `<root>/roms/`:

- **Nintendo:** nes, fds, snes, snes-msu1, sfc, sufami, satellaview, n64, n64dd, gamecube, wii, wiiu, switch, gb, gbc, gba, nds, 3ds, virtualboy, pokemini, gameandwatch
- **Sega:** mastersystem, megadrive, megadrive-msu, sg-1000, gamegear, sega32x, segacd, saturn, dreamcast, pico, stv
- **Sony:** psx, ps2, ps3, psp, psvita, pspminis
- **Atari:** atari2600, atari5200, atari7800, atari800, atarixegs, atarist, atarist-ste, atarilynx, atarijaguar, atarijaguarcd, apfm1000
- **NEC / SNK:** pcengine, pcenginecd, supergrafx, pcfx, pc88, pc98, neogeo, neogeocd, neogeopocket, neogeopocketcolor
- **Microsoft / home computers:** msx1, msx2, msxturbor, xbox, xbox360, dos, windows, scummvm, apple2, apple2gs, macintosh, macii, x68000, fm7, x1, mz, pc88
- **Commodore:** c64, c128, c16, plus4, vic20, pet, amiga, amigacd32, amigacdtv
- **Sinclair / Amstrad / Acorn:** zxspectrum, zx81, zxnext, amstradcpc, gx4000, bbc, acorn, archimedes, electron
- **Other:** colecovision, intellivision, vectrex, odyssey2, wonderswan, wonderswancolor, gamecom, gamate, megaduck, supervision, arduboy, gp32, gp2x, pippin, playdia, casio, loopy, thomson, mo5, to7, to8, oric, ti99, trs-80
- **Arcade:** arcade, mame, mame078plus, mame0139plus, fbneo, fba, fbalpha2012, cps1, cps2, cps3, pgm, pgm2, daphne, singe, hypseus, model2, model3, naomi, naomi2, atomiswave, triforce, chihiro, hikaru
- **Engines / ports / fantasy:** ports, easyrpg, renpy, solarus, openbor, doom, gzdoom, prboom, quake, quake2, quake3, tyrquake, dhewm3, duke3d, dinothawr, mrboom, cavestory, nuked-sc55, pico-8, tic80, lowresnx, wasm4, vircon32
