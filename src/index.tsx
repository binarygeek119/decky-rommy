import {
  ButtonItem,
  DropdownItem,
  Navigation,
  definePlugin,
  PanelSection,
  PanelSectionRow,
  ServerAPI,
  staticClasses,
} from "decky-frontend-lib";
import { useEffect, useState, VFC } from "react";
import { FaGamepad } from "react-icons/fa";
import { LAST_MENU_POSITION, ROMMY_ROUTE, patchMenu, readMenuEntries } from "./patches/menuPatch";

type RommConfig = {
  url?: string;
  name?: string;
  site_url?: string;
  rommy_url?: string;
};

type UpdateInfo = {
  success?: boolean;
  current?: string;
  latest?: string;
  tag?: string;
  update_available?: boolean;
  release_url?: string;
  asset_name?: string;
  asset_url?: string;
  error?: string;
};

type ServerStatus = {
  running?: boolean;
  pid?: number | null;
  port_open?: boolean;
  rommy_path?: string;
  log_path?: string;
};

const DEFAULT_SITE_URL = "http://localhost:8085/";
let currentSiteUrl = DEFAULT_SITE_URL;
let currentMenuPosition = 3;

function readMenuPositionOptions() {
  try {
    const entries = (readMenuEntries()?.filter((entry) => entry.visible) ?? []);
    if (!entries.length) {
      return [
        ...Array.from({ length: 8 }, (_, i) => ({ data: i + 1, label: `${i + 1}` })),
        { data: LAST_MENU_POSITION, label: "9" },
      ];
    }
    return [
      ...entries.map((entry, i) => ({ data: entry.position, label: `${i + 1}` })),
      { data: LAST_MENU_POSITION, label: `${entries.length + 1}` },
    ];
  } catch {
    return [
      ...Array.from({ length: 8 }, (_, i) => ({ data: i + 1, label: `${i + 1}` })),
      { data: LAST_MENU_POSITION, label: "9" },
    ];
  }
}

const Content: VFC<{ serverAPI: ServerAPI }> = ({ serverAPI }) => {
  const [config, setConfig] = useState<RommConfig>({});
  const [status, setStatus] = useState("");
  const [version, setVersion] = useState("");
  const [update, setUpdate] = useState<UpdateInfo | null>(null);
  const [checkingUpdate, setCheckingUpdate] = useState(false);
  const [installingUpdate, setInstallingUpdate] = useState(false);
  const [menuPositionOptions] = useState(readMenuPositionOptions);
  const [menuPosition, setMenuPosition] = useState<number>(currentMenuPosition);
  const [server, setServer] = useState<ServerStatus>({});
  const [serverBusy, setServerBusy] = useState<string>("");
  const [sudoPassword, setSudoPassword] = useState<string>("");

  const refresh = async () => {
    const res = await serverAPI.callPluginMethod<{}, RommConfig>("get_config", {});
    if (res.success && res.result) {
      const cfg = res.result as RommConfig;
      setConfig(cfg);
      currentSiteUrl = cfg.rommy_url || cfg.site_url || DEFAULT_SITE_URL;
    }
  };

  const loadVersion = async () => {
    const res = await serverAPI.callPluginMethod<{}, { version?: string }>("get_version", {});
    if (res.success && res.result) {
      setVersion((res.result as any).version || "");
    }
  };

  const loadMenuPosition = async () => {
    const res = await serverAPI.callPluginMethod<{ key: string; default: any }, any>("get_setting", {
      key: "menuPosition",
      default: 3,
    });
    if (res.success) {
      const v = Number((res as any).result ?? 3);
      if (!Number.isNaN(v) && v > 0) {
        setMenuPosition(v);
        currentMenuPosition = v;
      }
    }
  };

  const refreshServerStatus = async () => {
    const res = await serverAPI.callPluginMethod<{}, ServerStatus>("server_status", {});
    if (res.success && res.result) setServer(res.result as ServerStatus);
  };

  useEffect(() => {
    refresh();
    loadVersion();
    loadMenuPosition();
    refreshServerStatus();
  }, []);

  const runServerAction = async (action: "start_server" | "stop_server" | "restart_server" | "install_server" | "clear_server_config", label: string) => {
    setServerBusy(action);
    setStatus(`${label}...`);
    const args: any = {};
    if (action === "start_server" || action === "stop_server" || action === "restart_server" || action === "clear_server_config") {
      args.password = sudoPassword;
    }
    const res = await serverAPI.callPluginMethod<any, any>(action, args);
    setServerBusy("");
    if (res.success && res.result) {
      const r = (res.result as any) || {};
      if (r.success === false) setStatus((r.error || `${label} failed.`) + (r.checked ? `\nChecked: ${JSON.stringify(r.checked)}` : ""));
      else setStatus(r.message || `${label} complete.`);
    } else {
      const err = (res.result as any)?.error || (res as any)?.error || JSON.stringify(res);
      setStatus(`${label} failed: ${err}\nRaw: ${JSON.stringify(res)}`);
    }
    await refreshServerStatus();
  };

  const checkForUpdate = async () => {
    setCheckingUpdate(true);
    setStatus("Checking for updates...");
    const res = await serverAPI.callPluginMethod<{}, UpdateInfo>("check_for_update", {});
    setCheckingUpdate(false);
    if (res.success && res.result) {
      const info = res.result as UpdateInfo;
      setUpdate(info);
      if (!info.success) {
        setStatus(info.error || "Failed to check for updates.");
      } else if (info.update_available) {
        setStatus(`Update available: v${info.latest}`);
      } else {
        setStatus("You're on the latest version.");
      }
    } else {
      const err = (res.result as any)?.error || (res as any)?.error || JSON.stringify(res);
      setStatus(`Failed to check for updates: ${err}`);
    }
  };

  const installUpdate = async () => {
    if (installingUpdate) return;
    setInstallingUpdate(true);
    setStatus("Downloading and installing update...");
    const res = await serverAPI.callPluginMethod<{}, any>("install_update", {});
    if (res.success && res.result) {
      const r = (res.result as any) || {};
      if (r.success) {
        setStatus(r.message || `Installed v${r.latest}. Restarting plugin loader...`);
      } else {
        setInstallingUpdate(false);
        setStatus(r.error || "Failed to install update.");
      }
    } else {
      setInstallingUpdate(false);
      const err = (res.result as any)?.error || (res as any)?.error || JSON.stringify(res);
      setStatus(`Failed to install update: ${err}`);
    }
  };

  const updateAvailable = !!(update && update.success && update.update_available);

  return (
    <div>
      <PanelSection title="Rommy">
        <PanelSectionRow>
          <div style={{ fontSize: "12px", lineHeight: "1.4" }}>
            <div><b>Rommy URL:</b> {config.rommy_url || config.site_url || DEFAULT_SITE_URL}</div>
          </div>
        </PanelSectionRow>
        {status ? (
          <PanelSectionRow>
            <div style={{ fontSize: "12px", opacity: 0.9, whiteSpace: "pre-wrap" }}>{status}</div>
          </PanelSectionRow>
        ) : null}
      </PanelSection>

      <PanelSection title="Server">
        <PanelSectionRow>
          <div style={{ fontSize: "12px", lineHeight: "1.4" }}>
            <div><b>Status:</b> {server.running ? "Running" : "Stopped"}{server.pid ? ` (pid ${server.pid})` : ""}</div>
            {server.rommy_path ? <div style={{ marginTop: "4px" }}><b>Path:</b> {server.rommy_path}</div> : null}
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField
            label="Sudo password (optional)"
            bIsPassword={true}
            value={sudoPassword}
            onChange={(e: any) => setSudoPassword(e?.target?.value ?? "")}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={!!serverBusy} onClick={() => runServerAction("start_server", "Starting server")}>
            {serverBusy === "start_server" ? "Starting..." : "Start Server"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={!!serverBusy} onClick={() => runServerAction("stop_server", "Stopping server")}>
            {serverBusy === "stop_server" ? "Stopping..." : "Stop Server"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={!!serverBusy} onClick={() => runServerAction("restart_server", "Restarting server")}>
            {serverBusy === "restart_server" ? "Restarting..." : "Restart Server"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={!!serverBusy} onClick={() => runServerAction("install_server", "Installing server")}>
            {serverBusy === "install_server" ? "Installing..." : "Install Server"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={!!serverBusy} onClick={() => runServerAction("clear_server_config" as any, "Clearing config")}>
            {serverBusy === "clear_server_config" ? "Clearing..." : "Clear Config (Reset Setup)"}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Menu Position">
        <PanelSectionRow>
          <DropdownItem
            layout="below"
            rgOptions={menuPositionOptions}
            selectedOption={(menuPositionOptions.find((o) => o.data >= menuPosition) ?? menuPositionOptions[menuPositionOptions.length - 1])?.data ?? LAST_MENU_POSITION}
            onChange={(option: any) => {
              const v = Number(option.data);
              setMenuPosition(v);
              currentMenuPosition = v;
              serverAPI.callPluginMethod("save_setting", { key: "menuPosition", value: v });
            }}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Updates">
        <PanelSectionRow>
          <div style={{ fontSize: "12px", lineHeight: "1.4" }}>
            <div><b>Installed version:</b> {version ? `v${version}` : "(unknown)"}</div>
            {update?.success && update.latest ? (
              <div style={{ marginTop: "4px" }}>
                <b>Latest release:</b> v{update.latest}
              </div>
            ) : null}
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={checkingUpdate || installingUpdate} onClick={checkForUpdate}>
            {checkingUpdate ? "Checking..." : "Check for Update"}
          </ButtonItem>
        </PanelSectionRow>
        {updateAvailable ? (
          <PanelSectionRow>
            <ButtonItem layout="below" disabled={installingUpdate} onClick={installUpdate}>
              {installingUpdate ? "Installing..." : `Install Update (v${update?.latest})`}
            </ButtonItem>
          </PanelSectionRow>
        ) : null}
      </PanelSection>
    </div>
  );
};

const RommyRoute: VFC = () => {
  useEffect(() => {
    Navigation.NavigateToExternalWeb(currentSiteUrl || DEFAULT_SITE_URL);
    const t = setTimeout(() => {
      try { Navigation.NavigateBack(); } catch {}
    }, 250);
    return () => clearTimeout(t);
  }, []);
  return <div style={{ padding: "24px", color: "#fff" }}>Opening Rommy...</div>;
};

export default definePlugin((serverApi: ServerAPI) => {
  let unpatchMenu = () => {};

  const loadConfig = async () => {
    try {
      const res = await serverApi.callPluginMethod<{}, RommConfig>("get_config", {});
      if (res.success && res.result) {
        const cfg = res.result as RommConfig;
        currentSiteUrl = cfg.rommy_url || cfg.site_url || DEFAULT_SITE_URL;
      }
    } catch (e) {
      console.error("[decky-rommy] Failed to fetch config", e);
    }
  };

  const loadMenuPosition = async () => {
    try {
      const res = await serverApi.callPluginMethod<{ key: string; default: any }, any>("get_setting", {
        key: "menuPosition",
        default: 3,
      });
      if (res.success) {
        const v = Number((res as any).result ?? 3);
        if (!Number.isNaN(v) && v > 0) currentMenuPosition = v;
      }
    } catch (e) {
      console.error("[decky-rommy] Failed to load menu position", e);
    }
  };

  void loadConfig();

  serverApi.routerHook.addRoute(ROMMY_ROUTE, () => <RommyRoute />);

  // Add a "Rommy" entry to the Steam main menu (like Decky Chromium does).
  void (async () => {
    await loadMenuPosition();
    try {
      unpatchMenu = patchMenu(() => currentSiteUrl, () => currentMenuPosition);
    } catch (e) {
      console.error("[decky-rommy] Failed to patch main menu", e);
    }
  })();

  return {
    title: <div className={staticClasses.Title}>Rommy v0.1.39</div>,
    content: <Content serverAPI={serverApi} />,
    icon: <FaGamepad />,
    onDismount() {
      serverApi.routerHook.removeRoute(ROMMY_ROUTE);
      try {
        unpatchMenu();
      } catch (e) {
        console.error("[decky-rommy] Failed to unpatch main menu", e);
      }
    },
  };
});
