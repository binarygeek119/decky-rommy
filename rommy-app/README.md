# Rommy

A Steam-store-themed web app for browsing a [RomM](https://github.com/rommapp/romm) library and downloading ROMs into a **Batocera-style** folder layout.

- **RomM is the source of truth**: platforms, ROMs, metadata, and artwork all come from your RomM instance.
- **Python backend (FastAPI)**: serves the web frontend, proxies RomM, manages downloads, and exposes a plugin API.
- **Batocera folder template**: downloads are written to `<library_root>/roms/<batocera-shortname>/`.
- **PS2 OPL rename**: optional setting to rename PS2 files like `SCES_509.69.Kingdom Hearts.iso` to `Kingdom Hearts.iso` using `resources/ps2_gameids.txt`.

See [`PLAN.md`](./PLAN.md) for the full plan.

## Quick start

### 1) Configure

```bash
cp config.example.yaml config.yaml
# edit config.yaml: set romm.base_url + credentials, and library.root
```

Or use environment variables (prefix `ROMMY_`, nested with `__`), e.g.:

```bash
export ROMMY_ROMM__BASE_URL="http://romm.local:8080"
export ROMMY_ROMM__API_KEY="your-key"
export ROMMY_LIBRARY__ROOT="/userdata"
```

### 2) Install & run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
python -m backend.app
```

Then open `http://localhost:8080`.

## API (for plugins / integrations)

The backend exposes a versioned API (also available under `/api` for the frontend):

- `GET /api/v1/health` — Rommy + RomM connectivity
- `GET /api/v1/platforms` — platforms (enriched with Batocera folder mapping)
- `GET /api/v1/systems` — Batocera system folders
- `GET /api/v1/roms?platform_id=&search=&limit=&offset=` — list/search ROMs (from RomM)
- `GET /api/v1/roms/{id}` — ROM detail
- `POST /api/v1/downloads` — enqueue download `{ "rom_id": 123, "file_name": "optional" }`
- `GET /api/v1/downloads` — list jobs
- `GET /api/v1/downloads/{id}` — job status/progress
- `DELETE /api/v1/downloads/{id}` — cancel job
- `GET /api/v1/events` — SSE stream of download progress

## PS2 OPL rename

When `library.ps2_rename_opl` is enabled (default: `true`), PS2 downloads are renamed:

- `SCES_509.69.Kingdom Hearts.iso` -> `Kingdom Hearts.iso`

The ID is resolved against `resources/ps2_gameids.txt` (bundled). If an ID is missing, Rommy falls back to stripping the OPL ID prefix and keeping the embedded name.

## Notes

- Rommy only downloads files that already exist in your RomM library. It does not source ROMs.
- Frontend: the backend serves `frontend/dist` when built; otherwise it shows a placeholder status page. The Steam-themed frontend is the next build step (see `PLAN.md`).
