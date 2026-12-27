import asyncio
import json
import os
import subprocess
import sys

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

DEFAULT_SITE_PORT = 8765
SERVICE_NAME = "decky-rommy-site.service"


class Plugin:
    # --- RomM site server (copied pattern from decky-chromium speeddial) ---

    def _site_port(self):
        return int(settingManagers["settings"].getSetting("site_port", DEFAULT_SITE_PORT))

    def _site_url(self):
        return f"http://127.0.0.1:{self._site_port()}/romm.html"

    async def _run_romm_server(self):
        # Launch romm/server.py (serves /romm.html and /api/config)
        server_py = os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "romm", "server.py")
        if not os.path.exists(server_py):
            decky_plugin.logger.error(f"RomM site server not found: {server_py}")
            return
        env = os.environ.copy()
        env["DECKY_PLUGIN_SETTINGS_DIR"] = settingsDir
        env["ROMM_SITE_PORT"] = str(self._site_port())
        try:
            self.romm_process = subprocess.Popen(
                [sys.executable, server_py],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            decky_plugin.logger.info(
                f"RomM site server started (pid={self.romm_process.pid}) at {self._site_url()}"
            )
            while True:
                if self.romm_process.poll() is not None:
                    decky_plugin.logger.error(
                        f"RomM site server exited with code {self.romm_process.returncode}"
                    )
                    break
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            decky_plugin.logger.error(f"RomM site server failed: {e}")
        finally:
            try:
                if getattr(self, "romm_process", None) and self.romm_process.poll() is None:
                    self.romm_process.terminate()
            except Exception:
                pass

    def _ensure_romm_service(self):
        server_py = os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "romm", "server.py")
        service_path = f"/etc/systemd/system/{SERVICE_NAME}"
        service = f"""[Unit]
Description=Decky RomM site web server
After=network.target

[Service]
Type=simple
Environment=DECKY_PLUGIN_SETTINGS_DIR={settingsDir}
Environment=ROMM_SITE_PORT={self._site_port()}
ExecStart=/usr/bin/python3 {server_py}
WorkingDirectory={os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "romm")}
Restart=on-failure
RestartSec=2
User=root

[Install]
WantedBy=multi-user.target
"""
        try:
            if not os.path.exists(server_py):
                decky_plugin.logger.error(f"RomM site server missing: {server_py}")
                return
            needs_reload = False
            if not os.path.exists(service_path):
                with open(service_path, "w", encoding="utf-8") as f:
                    f.write(service)
                needs_reload = True
                decky_plugin.logger.info(f"Installed {SERVICE_NAME}")
            else:
                try:
                    existing = open(service_path, "r", encoding="utf-8").read()
                except Exception:
                    existing = ""
                if existing != service:
                    with open(service_path, "w", encoding="utf-8") as f:
                        f.write(service)
                    needs_reload = True
                    decky_plugin.logger.info(f"Updated {SERVICE_NAME}")
            if needs_reload:
                subprocess.run(["systemctl", "daemon-reload"], check=False)
                subprocess.run(["systemctl", "enable", SERVICE_NAME], check=False)
            r = subprocess.run(["systemctl", "is-active", SERVICE_NAME], capture_output=True, text=True)
            if (r.stdout or "").strip() != "active":
                subprocess.run(["systemctl", "start", SERVICE_NAME], check=False)
                decky_plugin.logger.info(f"Started {SERVICE_NAME}")
        except Exception as e:
            decky_plugin.logger.error(f"Failed to ensure RomM site service: {e}")

    async def _main(self):
        decky_plugin.logger.info("Starting Decky RomM plugin")
        try:
            self._ensure_romm_service()
        except Exception as e:
            decky_plugin.logger.error(f"RomM site service setup failed: {e}")

    async def _unload(self):
        decky_plugin.logger.info("Unloading Decky RomM plugin")
        try:
            if getattr(self, "romm_process", None) and self.romm_process.poll() is None:
                self.romm_process.terminate()
        except Exception:
            pass

    # --- Plugin API (callable by other Decky plugins) ---

    async def get_config(self):
        """Return the RomM configuration (url, name) and site url."""
        return {
            "url": settingManagers["romm"].getSetting("url", ""),
            "name": settingManagers["romm"].getSetting("name", "RomM"),
            "site_url": self._site_url(),
        }

    async def get_romm_url(self):
        """Return the configured RomM server URL."""
        return {"url": settingManagers["romm"].getSetting("url", "")}

    async def set_romm_url(self, url="", name="RomM"):
        """Set the RomM server URL (and optional display name)."""
        url = (url or "").strip()
        name = (name or "RomM").strip() or "RomM"
        settingManagers["romm"].setSetting("url", url)
        settingManagers["romm"].setSetting("name", name)
        settingManagers["romm"].save_settings()
        return {"success": True, "url": url, "name": name}

    async def get_site_url(self):
        """Return the local RomM site URL served by this plugin."""
        return {"url": self._site_url()}

    async def save_setting(self, key: str, value):
        settingManagers["settings"].setSetting(key, value)
        return True

    async def get_setting(self, key: str, default=None):
        return settingManagers["settings"].getSetting(key, default)
