import asyncio
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile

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
GITHUB_REPO = "binarygeek119/decky-rommy"
RELEASE_ASSET_NAME = "decky-rommy"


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


def _romm_config():
    return {
        "url": (settingManagers["romm"].getSetting("url", "") or "").strip(),
        "name": (settingManagers["romm"].getSetting("name", "Rommy") or "Rommy").strip() or "Rommy",
        "rommy_url": (settingManagers["romm"].getSetting("rommy_url", "http://localhost:8085/") or "http://localhost:8085/").strip(),
    }


def _site_url():
    base = (settingManagers["settings"].getSetting("web_server_url", DEFAULT_DWS_URL) or DEFAULT_DWS_URL).strip().rstrip("/")
    return f"{base}/{SITE_NAME}/"


def _sync_site():
    """Install/update the RomM static site into decky-web-server."""
    src = _site_source_dir()
    html = _read_text(os.path.join(src, "romm.html"))
    css = _read_text(os.path.join(src, "romm.css"))
    js = _read_text(os.path.join(src, "romm.js"))
    config = _romm_config()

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


def _sync_config():
    """Update only config.json on the web server."""
    config = _romm_config()
    _dws_request("create_site", site=SITE_NAME)
    _dws_request("write_file", site=SITE_NAME, path="config.json", content=json.dumps(config))
    return True


async def _ensure_site_installed():
    # decky-web-server may start around the same time; retry briefly.
    last_err = None
    for _ in range(10):
        try:
            _sync_site()
            decky_plugin.logger.info(f"RomM site installed at {_site_url()}")
            return
        except Exception as e:
            last_err = e
            await asyncio.sleep(2)
    decky_plugin.logger.error(f"Failed to install RomM site into decky-web-server: {last_err}")


def _plugin_version():
    try:
        path = os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "plugin.json")
        with open(path, "r", encoding="utf-8") as f:
            return str(json.load(f).get("version", "0.0.0")).strip() or "0.0.0"
    except Exception:
        return "0.0.0"


def _parse_version(v):
    v = (v or "").strip()
    if v.lower().startswith("v"):
        v = v[1:]
    # drop any build metadata
    v = v.split("+", 1)[0]
    parts = []
    for p in v.replace("-", ".").split("."):
        if p == "":
            continue
        try:
            parts.append((0, int(p)))
        except Exception:
            parts.append((1, p))
    return tuple(parts)


def _is_newer(latest, current):
    try:
        return _parse_version(latest) > _parse_version(current)
    except Exception:
        return (latest or "").strip() != (current or "").strip()


def _urlopen(req, timeout=10):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except Exception as e:
        msg = str(e)
        reason = getattr(e, "reason", None)
        is_cert_error = (
            isinstance(e, ssl.SSLCertVerificationError)
            or isinstance(reason, ssl.SSLCertVerificationError)
            or "CERTIFICATE_VERIFY_FAILED" in msg
            or "certificate verify failed" in msg.lower()
        )
        if not is_cert_error:
            raise
        decky_plugin.logger.warning(f"SSL verification failed ({e}); retrying without certificate verification")
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return urllib.request.urlopen(req, timeout=timeout, context=ctx)


def _github_latest_release():
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "decky-rommy-updater",
        },
    )
    with _urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _pick_release_asset(release, tag_name):
    assets = release.get("assets") or []
    # Prefer the expected name: decky-rommy-vX.Y.Z.zip
    expected = f"{RELEASE_ASSET_NAME}-{tag_name}.zip"
    for a in assets:
        if (a.get("name") or "") == expected:
            return a
    # Fallback: any .zip asset that starts with the asset name
    for a in assets:
        name = a.get("name") or ""
        if name.startswith(RELEASE_ASSET_NAME) and name.endswith(".zip"):
            return a
    # Fallback: any .zip
    for a in assets:
        name = a.get("name") or ""
        if name.endswith(".zip"):
            return a
    return None


def _download_file(url, dest_path):
    req = urllib.request.Request(url, headers={"User-Agent": "decky-rommy-updater"})
    with _urlopen(req, timeout=60) as resp:
        with open(dest_path, "wb") as f:
            shutil.copyfileobj(resp, f)


def _install_zip(zip_path):
    plugin_dir = decky_plugin.DECKY_PLUGIN_DIR
    parent_dir = os.path.dirname(plugin_dir)
    with tempfile.TemporaryDirectory(prefix="decky-rommy-update-") as tmpdir:
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(tmpdir)

        # The zip contains a top-level folder (usually "decky-rommy/").
        entries = [os.path.join(tmpdir, e) for e in os.listdir(tmpdir)]
        dirs = [e for e in entries if os.path.isdir(e)]
        if len(dirs) == 1:
            src_dir = dirs[0]
        else:
            # Unexpected layout; fall back to extracting directly into parent
            src_dir = tmpdir

        # Copy contents into the existing plugin dir.
        os.makedirs(plugin_dir, exist_ok=True)
        for name in os.listdir(src_dir):
            src = os.path.join(src_dir, name)
            dst = os.path.join(plugin_dir, name)
            if os.path.isdir(src):
                if os.path.exists(dst):
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)


def _schedule_plugin_loader_restart():
    # Run detached so we can return a response before the process is killed.
    cmd = ["sh", "-c", "sleep 2 && systemctl restart plugin_loader.service"]
    subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class Plugin:
    async def _main(self):
        decky_plugin.logger.info("Starting Decky RomM plugin")
        try:
            await _ensure_site_installed()
        except Exception as e:
            decky_plugin.logger.error(f"RomM site setup failed: {e}")

    async def _unload(self):
        decky_plugin.logger.info("Unloading Decky RomM plugin")

    # --- Plugin API (callable by other Decky plugins) ---

    async def get_config(self):
        """Return the RomM configuration (url, name) and site url."""
        cfg = _romm_config()
        return {**cfg, "site_url": _site_url()}

    async def get_romm_url(self):
        """Return the configured RomM server URL."""
        return {"url": _romm_config()["url"]}

    async def set_romm_url(self, url="", name="Rommy"):
        """Set the RomM server URL (and optional display name)."""
        url = (url or "").strip()
        name = (name or "Rommy").strip() or "Rommy"
        decky_plugin.logger.info(f"Saving RomM config url={url!r} name={name!r}")
        settingManagers["romm"].setSetting("url", url)
        settingManagers["romm"].setSetting("name", name)
        mgr = settingManagers["romm"]
        if hasattr(mgr, "commit"):
            mgr.commit()
        elif hasattr(mgr, "save_settings"):
            mgr.save_settings()
        try:
            _sync_config()
        except Exception as e:
            decky_plugin.logger.error(f"Failed to sync RomM config to web server: {e}")
            return {"success": True, "url": url, "name": name, "warning": "Saved locally but could not update web server"}
        return {"success": True, "url": url, "name": name}

    async def get_site_url(self):
        """Return the RomM site URL served by decky-web-server."""
        return {"url": _site_url()}

    async def sync_site(self):
        """Reinstall/update the RomM static site files into decky-web-server."""
        try:
            _sync_site()
            return {"success": True, "url": _site_url()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def save_setting(self, key: str, value):
        settingManagers["settings"].setSetting(key, value)
        return True

    async def get_setting(self, key: str, default=None):
        return settingManagers["settings"].getSetting(key, default)

    # --- Version / updates ---

    async def get_version(self):
        """Return the installed plugin version."""
        return {"version": _plugin_version()}

    async def check_for_update(self):
        """Check GitHub for the latest release and report whether an update is available."""
        current = _plugin_version()
        try:
            release = _github_latest_release()
        except Exception as e:
            decky_plugin.logger.error(f"Update check failed: {e}")
            return {"success": False, "current": current, "error": str(e)}

        tag = (release.get("tag_name") or "").strip()
        latest = tag.lstrip("v") or tag
        asset = _pick_release_asset(release, tag)
        return {
            "success": True,
            "current": current,
            "latest": latest,
            "tag": tag,
            "update_available": _is_newer(latest, current),
            "release_url": release.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest",
            "asset_name": (asset or {}).get("name"),
            "asset_url": (asset or {}).get("browser_download_url"),
            "body": release.get("body") or "",
        }

    async def install_update(self):
        """Download and install the latest release, then restart plugin_loader."""
        current = _plugin_version()
        try:
            release = _github_latest_release()
        except Exception as e:
            decky_plugin.logger.error(f"Update check failed: {e}")
            return {"success": False, "current": current, "error": f"Failed to check latest release: {e}"}

        tag = (release.get("tag_name") or "").strip()
        latest = tag.lstrip("v") or tag
        asset = _pick_release_asset(release, tag)
        if not asset:
            return {"success": False, "current": current, "latest": latest, "error": "No release asset found for the latest release."}

        asset_url = asset.get("browser_download_url")
        asset_name = asset.get("name") or "update.zip"
        if not asset_url:
            return {"success": False, "current": current, "latest": latest, "error": "Latest release asset has no download URL."}

        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="decky-rommy-", suffix=f"-{asset_name}")
            os.close(fd)
            decky_plugin.logger.info(f"Downloading update {tag} from {asset_url}")
            _download_file(asset_url, tmp_path)
            decky_plugin.logger.info(f"Installing update from {tmp_path} into {decky_plugin.DECKY_PLUGIN_DIR}")
            _install_zip(tmp_path)
            decky_plugin.logger.info("Update installed; scheduling plugin_loader restart")
            _schedule_plugin_loader_restart()
            return {
                "success": True,
                "current": current,
                "latest": latest,
                "tag": tag,
                "restarting": True,
                "message": f"Installed {latest}. Restarting plugin loader...",
            }
        except Exception as e:
            decky_plugin.logger.error(f"Update install failed: {e}")
            return {"success": False, "current": current, "latest": latest, "error": str(e)}
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    async def clear_server_config(self, password=""):
        """Remove Rommy config files so setup/pair can run again."""
        rommy_path = self._rommy_path()
        removed = []
        for name in ("config.yaml", "bios_manifest.yaml"):
            p = os.path.join(rommy_path, name)
            if os.path.exists(p):
                os.remove(p)
                removed.append(name)
        # recreate blank configs
        cfg = os.path.join(rommy_path, "config.yaml")
        if not os.path.exists(cfg):
            with open(cfg, "w", encoding="utf-8") as f:
                f.write("romm:\n  base_url: ''\n  username: ''\n  password: ''\n  api_key: ''\nserver:\n  host: 0.0.0.0\n  port: 8085\n")
            removed.append("config.yaml (reset to blank)")
        bios = os.path.join(rommy_path, "bios_manifest.yaml")
        if not os.path.exists(bios):
            with open(bios, "w", encoding="utf-8") as f:
                f.write("# Local/user-provided BIOS manifest.\nitems: []\n")
            removed.append("bios_manifest.yaml (reset to blank)")
        # restart server so blank config is picked up
        try:
            restart = await self.restart_server(password)
        except Exception as e:
            restart = {"success": False, "error": str(e)}
        return {"success": True, "removed": removed, "rommy_path": rommy_path, "restart": restart}

    # --- Rommy server management ---

    def _rommy_path(self=None):
        return "/home/deck/homebrew/plugins/decky-rommy/rommy-app"

    def _rommy_runtime_dir(self=None):
        runtime = getattr(decky_plugin, "DECKY_PLUGIN_RUNTIME_DIR", None) or settingsDir
        os.makedirs(runtime, exist_ok=True)
        return runtime

    def _rommy_pid_path(self=None):
        return os.path.join(self._rommy_runtime_dir(), "rommy-server.pid")

    def _rommy_log_path(self=None):
        return os.path.join(self._rommy_runtime_dir(), "rommy-server.log")

    def _rommy_pid(self=None):
        try:
            with open(self._rommy_pid_path(), "r", encoding="utf-8") as f:
                return int(f.read().strip())
        except Exception:
            return None

    def _is_pid_running(self, pid=None):
        # tolerate unbound dispatch
        if pid is None and not isinstance(self, int):
            return False
        if pid is None and isinstance(self, int):
            pid = self
        if isinstance(self, int) and pid is None:
            pid = self
        if not isinstance(pid, int):
            try:
                pid = int(pid)
            except Exception:
                return False
        try:
            os.kill(pid, 0)
            return True
        except Exception:
            return False

    def _port_open(self, host="127.0.0.1", port=8085):
        # tolerate unbound dispatch
        if isinstance(self, str):
            host = self
        import socket
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except Exception:
            return False

    async def server_status(self):
        pid = self._rommy_pid()
        running = self._is_pid_running(pid)
        port_open = self._port_open("127.0.0.1", 8085)
        return {
            "running": bool(running or port_open),
            "pid": pid if running else None,
            "port_open": port_open,
            "rommy_path": self._rommy_path(),
            "log_path": self._rommy_log_path(),
        }

    def _bundled_rommy_path(self=None):
        return os.path.join(decky_plugin.DECKY_PLUGIN_DIR, "rommy-app")

    async def install_server(self):
        rommy_path = self._rommy_path()
        log_path = self._rommy_log_path()
        try:
            with open(log_path, "ab") as log:
                log.write(b"\n=== install_server ===\n")
                log.write(f"resolved rommy_path={rommy_path}\n".encode())
                if not os.path.isdir(rommy_path):
                    bundled = self._bundled_rommy_path()
                    log.write(f"missing rommy_path, bundled={bundled}\n".encode())
                    if os.path.isdir(bundled):
                        log.write(f"Copying bundled Rommy from {bundled} to {rommy_path}\n".encode())
                        shutil.copytree(bundled, rommy_path)
                    else:
                        # Last resort: check common locations directly
                        for fallback in ["/home/deck/homebrew/plugins/decky-rommy/rommy-app", "/home/deck/Rommy"]:
                            if os.path.isdir(fallback) and os.path.isfile(os.path.join(fallback, "pyproject.toml")):
                                rommy_path = fallback
                                log.write(f"Using fallback rommy_path={rommy_path}\n".encode())
                                break
                        else:
                            return {"success": False, "error": f"Rommy path not found: {rommy_path} (no bundled app found)", "log_path": log_path, "checked": [rommy_path, bundled, "/home/deck/homebrew/plugins/decky-rommy/rommy-app", "/home/deck/Rommy"]}
                pyproject = os.path.join(rommy_path, "pyproject.toml")
                if not os.path.isfile(pyproject):
                    return {"success": False, "error": f"pyproject.toml not found in {rommy_path}", "log_path": log_path}
                venv_dir = os.path.join(rommy_path, ".venv")
                python = os.path.join(venv_dir, "bin", "python")
                if not os.path.exists(python):
                    proc = subprocess.run(["python3", "-m", "venv", venv_dir], cwd=rommy_path, stdout=log, stderr=subprocess.STDOUT)
                    if proc.returncode != 0:
                        return {"success": False, "error": "Failed to create venv (see log)", "log_path": log_path}
                proc = subprocess.run([python, "-m", "pip", "install", "-U", "pip"], cwd=rommy_path, stdout=log, stderr=subprocess.STDOUT)
                if proc.returncode != 0:
                    log.write(f"\npip upgrade failed (continuing): rc={proc.returncode}\n".encode())
                proc = subprocess.run([python, "-m", "pip", "install", "-e", "."], cwd=rommy_path, stdout=log, stderr=subprocess.STDOUT)
                if proc.returncode != 0:
                    return {"success": False, "error": "Failed to install Rommy (see log)", "log_path": log_path}
            return {"success": True, "message": "Rommy server installed.", "rommy_path": rommy_path, "log_path": log_path}
        except Exception as e:
            try:
                with open(log_path, "ab") as lf:
                    lf.write(f"\nERROR: {e}\n".encode())
            except Exception:
                pass
            decky_plugin.logger.error(f"Rommy install failed: {e}")
            return {"success": False, "error": str(e), "log_path": log_path}

    def _has_rommy_service(self=None):
        return os.path.exists("/home/deck/.config/systemd/user/rommy.service")

    def _systemctl_user(self, *args):
        # tolerate unbound/odd Decky dispatch
        if isinstance(self, str):
            args = (self,) + args
        cmd = ["runuser", "-u", "deck", "--", "env",
               "XDG_RUNTIME_DIR=/run/user/1000",
               "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
               "systemctl", "--user", *args]
        return subprocess.run(cmd, capture_output=True, text=True)

    def _systemctl_user_pw(self, action=None, password=""):
        # tolerate unbound/odd Decky dispatch
        if isinstance(self, str):
            password = action if isinstance(action, str) else (password or "")
            action = self
        base = ["sudo"]
        if password:
            base += ["-S", "-k"]
        base += ["-u", "deck", "env",
                 "XDG_RUNTIME_DIR=/run/user/1000",
                 "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
                 "systemctl", "--user", action, "rommy.service"]
        if password:
            return subprocess.run(base, input=(password + "\n"), capture_output=True, text=True)
        return subprocess.run(base, capture_output=True, text=True)

    async def start_server(self, password=""):
        rommy_path = self._rommy_path()
        if not os.path.isdir(rommy_path):
            return {"success": False, "error": f"Rommy path not found: {rommy_path}"}
        if self._has_rommy_service():
            r = self._systemctl_user_pw("start", password)
            if r.returncode != 0:
                return {"success": False, "error": (r.stderr or r.stdout or "Failed to start rommy.service").strip()}
            return {"success": True, "message": "Rommy server started (systemd).", "rommy_path": rommy_path}
        status = await self.server_status()
        if status.get("running"):
            return {"success": True, "message": "Rommy server is already running.", **status}
        venv_python = os.path.join(rommy_path, ".venv", "bin", "python")
        python = venv_python if os.path.exists(venv_python) else "python3"
        log_path = self._rommy_log_path()
        pid_path = self._rommy_pid_path()
        try:
            log = open(log_path, "ab")
            try:
                log.write(b"\n=== start_server ===\n")
                log.flush()
                proc = subprocess.Popen(
                    [python, "-m", "backend.app"],
                    cwd=rommy_path,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            finally:
                log.close()
            with open(pid_path, "w", encoding="utf-8") as f:
                f.write(str(proc.pid))
            return {"success": True, "message": "Rommy server started.", "pid": proc.pid, "rommy_path": rommy_path, "log_path": log_path}
        except Exception as e:
            decky_plugin.logger.error(f"Rommy start failed: {e}")
            return {"success": False, "error": str(e), "log_path": log_path}

    async def stop_server(self, password=""):
        if self._has_rommy_service():
            r = self._systemctl_user_pw("stop", password)
            if r.returncode != 0:
                return {"success": False, "error": (r.stderr or r.stdout or "Failed to stop rommy.service").strip()}
            return {"success": True, "message": "Rommy server stopped (systemd)."}
        pid = self._rommy_pid()
        log_path = self._rommy_log_path()
        try:
            if pid and self._is_pid_running(pid):
                os.kill(pid, 15)
                for _ in range(20):
                    if not self._is_pid_running(pid):
                        break
                    await asyncio.sleep(0.2)
                if self._is_pid_running(pid):
                    os.kill(pid, 9)
            try:
                if os.path.exists(self._rommy_pid_path()):
                    os.remove(self._rommy_pid_path())
            except Exception:
                pass
            return {"success": True, "message": "Rommy server stopped.", "log_path": log_path}
        except Exception as e:
            decky_plugin.logger.error(f"Rommy stop failed: {e}")
            return {"success": False, "error": str(e), "log_path": log_path}

    async def restart_server(self, password=""):
        if self._has_rommy_service():
            r = self._systemctl_user_pw("restart", password)
            if r.returncode != 0:
                return {"success": False, "error": (r.stderr or r.stdout or "Failed to restart rommy.service").strip()}
            return {"success": True, "message": "Rommy server restarted (systemd)."}
        stop = await self.stop_server()
        if not stop.get("success"):
            return stop
        await asyncio.sleep(0.5)
        return await self.start_server()
