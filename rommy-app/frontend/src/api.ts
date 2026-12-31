export type Platform = any;
export type Rom = any;

const BASE = '/api';

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function post<T>(path: string, body: any): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const t = await res.text();
    throw new Error(t || `${res.status}`);
  }
  return res.json();
}

async function del<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(`${res.status}`);
  return res.json();
}

async function put<T>(path: string, body: any): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text() || `${res.status}`);
  return res.json();
}

export const api = {
  health: () => get<any>('/health'),
  user: () => get<any>('/user'),
  users: () => get<any>('/users'),
  config: () => get<any>('/config'),
  saveConfig: (payload:any) => put<any>('/config', payload),
  ps2GameIdsStatus: () => get<any>('/ps2/gameids/status'),
  ps2GameIdsUpdate: () => post<any>('/ps2/gameids/update', {}),
  biosConfig: () => get<any>('/bios/config'),
  biosItems: () => get<any>('/bios/items'),
  biosRomm: () => get<any>('/bios/romm'),
  biosFirmwareDownload: (firmware_id:number, file_name:string) => post<any>('/bios/firmware/download', { firmware_id, file_name }),
  biosFirmwareSync: (target:string) => post<any>('/bios/firmware/sync', { target }),
  biosInstall: (item_id: string) => post<any>('/bios/install', { item_id }),
  romSaves: (romId: number | string) => get<any>(`/roms/${romId}/saves`),
  downloadRomSave: (romId: number | string, target?: string) => post<any>(`/roms/${romId}/saves/download`, { target }),
  savesPull: (target?: string) => post<any>('/saves/sync/pull', { target }),
  savesPush: (target?: string) => post<any>('/saves/sync/push', { target }),
  platforms: () => get<any>('/platforms'),
  featured: () => get<any>('/featured'),
  roms: (params: Record<string, any> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') q.set(k, String(v)); });
    const qs = q.toString();
    return get<any>(`/roms${qs ? `?${qs}` : ''}`);
  },
  rom: (id: number | string) => get<any>(`/roms/${id}`),
  localStatus: (id: number | string) => get<any>(`/library/status/${id}`),
  romRa: (id: number | string) => get<any>(`/roms/${id}/ra`),
  downloads: () => get<any>('/downloads'),
  enqueueDownload: (rom_id: number, file_name?: string, format?: string) => post<any>('/downloads', { rom_id, file_name, format }),
  deleteLocalRom: (rom_id: number | string) => del<any>(`/roms/${rom_id}/local`),
  cancelDownload: (id: number) => del<any>(`/downloads/${id}`),
  clearDownloads: () => del<any>('/downloads'),
  retryDownload: (id: number) => post<any>(`/downloads/${id}/retry`, {}),
  overrides: () => get<any>('/overrides'),
  setOverride: (platform_key: string, batocera_folder: string) => put<any>(`/overrides/${encodeURIComponent(platform_key)}`, { batocera_folder }),
  deleteOverride: (platform_key: string) => del<any>(`/overrides/${encodeURIComponent(platform_key)}`),
};

export function assetUrl(path?: string | null): string | undefined {
  if (!path) return undefined;
  // Local app URLs (cached assets, icons, etc.) - serve directly
  if (path.startsWith('/api/cache/') || path.startsWith('/icons/')) return path;
  // RomM-local paths (e.g. /assets/romm/...) need proxying (auth/CORS)
  if (path.startsWith('/')) return `/api/assets/proxy?url=${encodeURIComponent(path)}`;
  // External absolute URLs: load directly (public CDNs like mobygames/launchbox/screenscraper)
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  // Relative RomM paths (e.g. users/.../avatar.png or roms/.../manual.pdf) - proxy via backend
  let p = path.replace(/^\/+/, '')
  // RomM resource paths are served under /assets/romm/resources/
  if (p.startsWith('roms/') || p.startsWith('bios/') || p.startsWith('users/')) {
    // users avatars are handled via /api/users/{id}/avatar; but keep fallback
    if (!p.startsWith('users/')) p = 'assets/romm/resources/' + p
  }
  return `/api/assets/proxy?url=${encodeURIComponent('/' + p)}`;
}

export function pickCover(rom: any): string | undefined {
  return assetUrl(rom?.url_cover || rom?.cover_url || rom?.path_cover_large || rom?.path_cover_small || rom?.cover?.url);
}

export function pickScreenshots(rom: any): string[] {
  const candidates = [
    rom?.merged_screenshots,
    rom?.url_screenshots,
    rom?.path_screenshots,
    rom?.screenshots,
  ];
  for (const shots of candidates) {
    if (Array.isArray(shots) && shots.length) {
      return shots.map((s: any) => assetUrl(typeof s === 'string' ? s : (s?.url || s?.path))).filter(Boolean) as string[];
    }
  }
  // fall back to single screenshot fields
  const single = rom?.metadatum?.screenshot_url || rom?.screenshot_url;
  if (single) return [assetUrl(single)].filter(Boolean) as string[];
  return [];
}

export function platformName(p: any): string {
  return p?.name || p?.slug || p?.fs_slug || 'Unknown';
}
