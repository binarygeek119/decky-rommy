import asyncio
import json
import os
import urllib.error
import urllib.request

import decky_plugin

try:
    from settings import SettingsManager
except ModuleNotFoundError:
    from decky_loader.settings import SettingsManager

settingsDir = os.environ["DECKY_PLUGIN_SETTINGS_DIR"]

settingManagers = {
    "settings": SettingsManager(name="settings", settings_directory=settingsDir),
    "romm": SettingsManager(name="romm", settings_directory=settingsDir),
}

SITE_NAME = "romm"
DEFAULT_DWS_URL = "http://127.0.0.1:8888"


def _dws_api_url():
    base = (settingManagers["settings"].getSetting("web_server_url", DEFAULT_DWS_URL) or DEFAULT_DWS_URL).strip().rstrip("/")
    return base + "/__decky_web_server__/api"


def _dws_request(action, timeout=5, **payload):
    body = json.dumps({"action": action, **payload}).encode("utf-8")
    req = urllib.request.Request(
        _dws_api_url(),
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _site_source_dir():
    return os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "romm")


class Plugin:
    def _romm_config(self):
        return {
            "url": (settingManagers["romm"].getSetting("url", "") or "").strip(),
            "name": (settingManagers["romm"].getSetting("name", "RomM") or "RomM").strip() or "RomM",
        }

    def _site_url(self):
        base = (settingManagers["settings"].getSetting("web_server_url", DEFAULT_DWS_URL) or DEFAULT_DWS_URL).strip().rstrip("/")
        return f"{base}/{SITE_NAME}/"

    def _sync_site(self):
        """Install/update the RomM static site into decky-web-server."""
        src = _site_source_dir()
        html = _read_text(os.path.join(src, "romm.html"))
        css = _read_text(os.path.join(src, "romm.css"))
        js = _read_text(os.path.join(src, "romm.js"))
        config = self._romm_config()

        _dws_request("create_site", site=SITE_NAME)
        for name, content in (
            ("index.html", html),
            ("romm.html", html),
            ("romm.css", css),
            ("romm.js", js),
            ("config.json", json.dumps(config)),
        ):
            _dws_request("write_file", site=SITE_NAME, path=name, content=content)
        return True

    def _sync_config(self):
        """Update only config.json on the web server."""
        config = self._romm_config()
        _dws_request("create_site", site=SITE_NAME)
        _dws_request("write_file", site=SITE_NAME, path="config.json", content=json.dumps(config))
        return True

    async def _ensure_site_installed(self):
        # decky-web-server may start around the same time; retry briefly.
        last_err = None
        for _ in range(10):
            try:
                self._sync_site()
                decky_plugin.logger.info(f"RomM site installed at {self._site_url()}")
                return
            except Exception as e:
                last_err = e
                await asyncio.sleep(2)
        decky_plugin.logger.error(f"Failed to install RomM site into decky-web-server: {last_err}")

    async def _main(self):
        decky_plugin.logger.info("Starting Decky RomM plugin")
        try:
            await self._ensure_site_installed()
        except Exception as e:
            decky_plugin.logger.error(f"RomM site setup failed: {e}")

    async def _unload(self):
        decky_plugin.logger.info("Unloading Decky RomM plugin")

    # --- Plugin API (callable by other Decky plugins) ---

    async def get_config(self):
        """Return the RomM configuration (url, name) and site url."""
        cfg = self._romm_config()
        return {**cfg, "site_url": self._site_url()}

    async def get_romm_url(self):
        """Return the configured RomM server URL."""
        return {"url": self._romm_config()["url"]}

    async def set_romm_url(self, url="", name="RomM"):
        """Set the RomM server URL (and optional display name)."""
        url = (url or "").strip()
        name = (name or "RomM").strip() or "RomM"
        settingManagers["romm"].setSetting("url", url)
        settingManagers["romm"].setSetting("name", name)
        settingManagers["romm"].save_settings()
        try:
            self._sync_config()
        except Exception as e:
            decky_plugin.logger.error(f"Failed to sync RomM config to web server: {e}")
            return {"success": True, "url": url, "name": name, "warning": "Saved locally but could not update web server"}
        return {"success": True, "url": url, "name": name}

    async def get_site_url(self):
        """Return the RomM site URL served by decky-web-server."""
        return {"url": self._site_url()}

    async def sync_site(self):
        """Reinstall/update the RomM static site files into decky-web-server."""
        try:
            self._sync_site()
            return {"success": True, "url": self._site_url()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def save_setting(self, key: str, value):
        settingManagers["settings"].setSetting(key, value)
        return True

    async def get_setting(self, key: str, default=None):
        return settingManagers["settings"].getSetting(key, default)
