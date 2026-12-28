import {
  ButtonItem,
  definePlugin,
  PanelSection,
  PanelSectionRow,
  ServerAPI,
  staticClasses,
  TextField,
} from "decky-frontend-lib";
import { useEffect, useState, VFC } from "react";
import { FaGamepad } from "react-icons/fa";

type RommConfig = {
  url?: string;
  name?: string;
  site_url?: string;
};

const Content: VFC<{ serverAPI: ServerAPI }> = ({ serverAPI }) => {
  const [config, setConfig] = useState<RommConfig>({});
  const [url, setUrl] = useState("");
  const [name, setName] = useState("RomM");
  const [status, setStatus] = useState("");

  const refresh = async () => {
    const res = await serverAPI.callPluginMethod<{}, RommConfig>("get_config", {});
    if (res.success && res.result) {
      const cfg = res.result as RommConfig;
      setConfig(cfg);
      setUrl(cfg.url || "");
      setName(cfg.name || "RomM");
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const save = async () => {
    setStatus("Saving...");
    const res = await serverAPI.callPluginMethod<{ url: string; name: string }, any>("set_romm_url", {
      url: url.trim(),
      name: (name || "RomM").trim(),
    });
    if (res.success) {
      const r = (res.result as any) || {};
      if (r.success === false) {
        setStatus(r.error || "Failed to save.");
      } else {
        setStatus(r.warning || "Saved.");
        await refresh();
      }
    } else {
      const err = (res.result as any)?.error || (res as any)?.error || JSON.stringify(res);
      setStatus(`Failed to save: ${err}`);
    }
  };

  const syncSite = async () => {
    setStatus("Syncing site...");
    const res = await serverAPI.callPluginMethod<{}, any>("sync_site", {});
    if (res.success) {
      const r = (res.result as any) || {};
      if (r.success === false) {
        setStatus(r.error || "Failed to sync site.");
      } else {
        setStatus("Site synced.");
        await refresh();
      }
    } else {
      const err = (res.result as any)?.error || (res as any)?.error || JSON.stringify(res);
      setStatus(`Failed to sync site: ${err}`);
    }
  };

  return (
    <div>
      <PanelSection title="RomM">
        <PanelSectionRow>
          <div style={{ fontSize: "12px", lineHeight: "1.4" }}>
            <div><b>Site URL:</b> {config.site_url || "(unknown)"}</div>
            <div style={{ opacity: 0.8, marginTop: "6px" }}>
              The RomM landing page is served by decky-web-server. Set your RomM server URL below.
            </div>
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField
            label="RomM server URL"
            value={url}
            onChange={(e) => setUrl(e?.target?.value ?? "")}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField
            label="Display name"
            value={name}
            onChange={(e) => setName(e?.target?.value ?? "")}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={save}>Save</ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={syncSite}>Re-sync Site</ButtonItem>
        </PanelSectionRow>
        {status ? (
          <PanelSectionRow>
            <div style={{ fontSize: "12px", opacity: 0.9 }}>{status}</div>
          </PanelSectionRow>
        ) : null}
      </PanelSection>
    </div>
  );
};

export default definePlugin((serverApi: ServerAPI) => {
  return {
    title: <div className={staticClasses.Title}>RomM</div>,
    content: <Content serverAPI={serverApi} />,
    icon: <FaGamepad />,
  };
});
