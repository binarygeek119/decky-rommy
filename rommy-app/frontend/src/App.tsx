import React, { useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, assetUrl, pickCover, pickScreenshots, platformName } from './api'
import { platformIconUrl } from './platformIcons'

const RECENTLY_VIEWED_KEY = 'rommy_recently_viewed'
function getRecentlyViewed(): any[] { try { return JSON.parse(localStorage.getItem(RECENTLY_VIEWED_KEY) || '[]') } catch { return [] } }
function pushRecentlyViewed(rom: any) {
  try {
    const items = getRecentlyViewed().filter((r: any) => String(r.id) !== String(rom.id))
    items.unshift({ id: rom.id, name: rom.name || rom.fs_name, platform_name: rom.platform_name || rom.platform_slug, url_cover: rom.url_cover, path_cover_small: rom.path_cover_small, path_cover_large: rom.path_cover_large, merged_screenshots: rom.merged_screenshots })
    localStorage.setItem(RECENTLY_VIEWED_KEY, JSON.stringify(items.slice(0, 15)))
  } catch {}
}

function useAsync<T>(fn: () => Promise<T>, deps: any[]) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { let alive = true; setLoading(true); setError(null); fn().then(d=>{ if(alive){ setData(d); setLoading(false)} }).catch(e=>{ if(alive){ setError(String(e.message||e)); setLoading(false)} }); return ()=>{alive=false} }, deps) // eslint-disable-line
  return { data, loading, error, setData }
}


function SimpleSelect({ value, onChange, options, className='', style }: { value:any, onChange:(v:any)=>void, options:{value:any,label:string}[], className?:string, style?:any }) {
  const [open, setOpen] = useState(false)
  const current = options.find(o => String(o.value) === String(value))
  const label = current?.label ?? options[0]?.label ?? 'Select'
  return (
    <div className={`simple-select ${className}`} style={{ position:'relative', ...(style||{}) }}>
      <button type="button" className="simple-select-btn" onClick={(e) => { e.preventDefault(); e.stopPropagation(); setOpen(true) }}>
        <span className="simple-select-label">{label}</span>
        <span className="simple-select-caret">▾</span>
      </button>
      {open && (
        <div className="simple-select-overlay" onClick={() => setOpen(false)} style={{position:'fixed', inset:0, background:'rgba(0,0,0,0.6)', zIndex:99999, display:'flex', alignItems:'center', justifyContent:'center', padding:'20px'}}>
          <div className="simple-select-modal" onClick={(e)=>e.stopPropagation()} style={{width:'min(520px, 95vw)', maxHeight:'70vh', overflow:'auto', background:'#1b2838', border:'1px solid #2a475e', borderRadius:'6px', boxShadow:'0 10px 30px rgba(0,0,0,0.6)'}}>
            <div style={{padding:'12px 14px', borderBottom:'1px solid #2a475e', color:'#fff', fontWeight:700}}>Select</div>
            {options.map(o => (
              <button type="button" key={String(o.value)} className={`simple-select-item ${String(o.value)===String(value)?'active':''}`} style={{display:'block', width:'100%'}} onClick={() => { onChange(o.value); setOpen(false) }}>
                {o.label}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
function Layout({ children }: { children: React.ReactNode }) {
  const [q, setQ] = useState('')
  const [searchPlatform, setSearchPlatform] = useState('')
  const nav = useNavigate()
  const cachedUser = (() => { try { return JSON.parse(localStorage.getItem('rommy_user_cache') || 'null') } catch { return null } })()
  const user = useAsync(() => api.user(), [])
  const platforms = useAsync(() => api.platforms(), [])
  useEffect(() => { if (user.data) { try { localStorage.setItem('rommy_user_cache', JSON.stringify(user.data)) } catch {} } }, [user.data])
  const u = user.data || cachedUser || {}
  const raName = u?.ra_username || u?.username || 'Profile'
  const avatar = u?.ra_avatar_url || u?.avatar_url || u?.avatar_path
  const plats = ((platforms.data?.items || []) as any[]).filter((p:any)=>Number(p.rom_count||0)>0)
  const loc = useLocation()
  const cfgCheck = useAsync(() => api.config(), [])
  useEffect(() => {
    const base = (cfgCheck.data as any)?.romm?.base_url
    const path = loc.pathname || ''
    if (cfgCheck.data && !String(base || '').trim() && !path.startsWith('/setup') && !path.startsWith('/pair') && !path.startsWith('/settings')) {
      nav('/setup')
    }
  }, [cfgCheck.data, loc.pathname])
  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand"><img src="/logo.png" alt="ROMMY" className="brand-logo-img" /></Link>
          <nav className="nav">
            <NavLink to="/" end className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}><span>ROM STORE</span></NavLink>
            <NavLink to="/bios" className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}><span>BIOS STORE</span></NavLink>
            <NavLink to="/downloads" className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}><span>DOWNLOADS</span></NavLink>
            <NavLink to="/about" className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}><span>ABOUT</span></NavLink>
          </nav>
          <div className="topbar-right">
            <form className="search search-bar" onSubmit={(e) => { e.preventDefault(); if (q.trim()) { const params = new URLSearchParams(); params.set('q', q.trim()); if (searchPlatform) params.set('platform_id', searchPlatform); nav(`/search?${params.toString()}`) } }}>
              <SimpleSelect
                className="search-system"
                value={searchPlatform}
                onChange={(v:any) => setSearchPlatform(String(v))}
                options={[{value:'', label:'All Systems'}, ...plats.map((p:any)=>({ value:String(p.id), label: platformName(p) }))]}
              />
              <input value={q} onChange={e => setQ(e.target.value)} placeholder="search games..." />
              <button type="submit" className="search-btn" aria-label="Search">🔍</button>
            </form>
            <div className="user-pill user-pill-merged">
              <Link className="user-pill-main" to="/profile" title="Profile">
                {avatar ? (
                  <img className="user-pill-avatar-img" src={assetUrl(avatar)} alt={raName} />
                ) : (
                  <span className="user-pill-avatar">{String(raName || 'P').slice(0,1).toUpperCase()}</span>
                )}
                <span className="user-pill-name">{raName || 'Profile'}</span>
              </Link>
              <Link to="/settings" className="icon-btn user-pill-gear" title="Settings" aria-label="Settings"><img src="/gear.png" alt="Settings" style={{width:28,height:28,display:'block'}} /></Link>
            </div>
          </div>
        </div>
      </header>
      <main className="main">{children}</main>
      <footer className="footer"><div className="footer-inner"><span>Rommy</span><span className="muted">All data from your RomM server · Downloads to your roms folder</span></div></footer>
    </div>
  )
}

function PlatformCoverFlow({ platforms }: { platforms: any[] }) {
  const [active, setActive] = useState(0)
  const nav = useNavigate()
  const items = platforms || []
  useEffect(() => { if (active >= items.length) setActive(0) }, [items.length])
  if (!items.length) return null
  const visible = Math.min(7, items.length)
  const half = Math.floor(visible / 2)
  function go(i: number) { const n = items.length; setActive(((i % n) + n) % n) }
  let windowSlots: { item: any; realIndex: number }[] = []
  let centerOffset = 0
  if (items.length <= visible) { windowSlots = items.map((item: any, i: number) => ({ item, realIndex: i })); centerOffset = active }
  else { for (let j = -half; j <= half; j++) { const idx = ((active + j) % items.length + items.length) % items.length; windowSlots.push({ item: items[idx], realIndex: idx }) } centerOffset = half }
  const activePlatform = items[active]
  return (
    <div className="coverflow">
      <div className="coverflow-stage">
        <button className="coverflow-nav coverflow-nav-left" onClick={() => go(active - 1)} aria-label="Previous">‹</button>
        <div className="coverflow-track">
          {windowSlots.map((slot, idx) => {
            const p = slot.item; const realIndex = slot.realIndex; const dist = Math.abs(idx - centerOffset); const isActive = realIndex === active; const icon = platformIconUrl(p)
            return (
              <button key={`${p.id || p.slug || realIndex}-${idx}`} className={`coverflow-card ${isActive ? 'active' : ''} dist-${Math.min(dist,3)}`} onClick={() => isActive ? nav(`/platform/${p.id}`) : go(realIndex)} style={{ zIndex: 10 - dist }} title={platformName(p)}>
                <div className="coverflow-card-inner">{icon ? <img className="coverflow-icon" src={icon} alt={platformName(p)} loading="lazy" /> : <div className="coverflow-fallback">{platformName(p).slice(0,2).toUpperCase()}</div>}</div>
                <div className="coverflow-name">{platformName(p)}</div>
              </button>
            )
          })}
        </div>
        <button className="coverflow-nav coverflow-nav-right" onClick={() => go(active + 1)} aria-label="Next">›</button>
      </div>
      <div className="coverflow-meta">
        <div className="coverflow-active-name">{platformName(activePlatform)}</div>
        <div className="coverflow-active-sub muted"><code>{activePlatform?.batocera_folder || activePlatform?.slug || ''}</code>{activePlatform?.rom_count != null ? <span> · {activePlatform.rom_count} ROMs</span> : null}</div>
        <div className="coverflow-actions"><button className="btn btn-primary btn-small" onClick={() => nav(`/platform/${activePlatform.id}`)}>Browse System</button><span className="muted" style={{fontSize:12}}>{active + 1} / {items.length}</span></div>
      </div>
    </div>
  )
}

function FeaturedCoverFlow({ roms, onDownload }: { roms: any[], onDownload: (r:any)=>void }) {
  const [active, setActive] = useState(0)
  const [paused, setPaused] = useState(false)
  const [activeDetail, setActiveDetail] = useState<any>(null)
  const coversRef = useRef<HTMLDivElement | null>(null)
  const nav = useNavigate()
  const items = roms || []
  useEffect(() => { if (active >= items.length) setActive(0) }, [items.length])
  useEffect(() => {
    const rom = items[active]
    if (!rom?.id) { setActiveDetail(null); return }
    let alive = true
    fetch(`/api/roms/${rom.id}`).then(r => r.json()).then(d => { if (alive) setActiveDetail(d) }).catch(() => { if (alive) setActiveDetail(null) })
    return () => { alive = false }
  }, [active, items])
  useEffect(() => { if (paused || items.length <= 1) return; const t = setInterval(() => setActive(a => (a + 1) % items.length), 45000); return () => clearInterval(t) }, [paused, items.length])
  if (!items.length) return null
  const rom = items[active]
  const detail = (activeDetail && String(activeDetail.id) === String(rom?.id)) ? activeDetail : null
  const mediaRom = detail || rom
  const bg = pickScreenshots(mediaRom)[0] || pickCover(mediaRom) || pickCover(rom)
  const videoUrlRaw = mediaRom?.metadatum?.video_normalized_url || mediaRom?.metadatum?.video_url || mediaRom?.video_url || mediaRom?.video_normalized_url || (mediaRom as any)?.ss_metadata?.video_normalized_url || (mediaRom as any)?.ss_metadata?.video_url
  const youtubeId = (mediaRom as any)?.youtube_video_id || (mediaRom as any)?.metadatum?.youtube_video_id || (mediaRom as any)?.igdb_metadata?.youtube_video_id
  const videoUrl = videoUrlRaw ? assetUrl(videoUrlRaw) : undefined
  const go = (n: number) => setActive((n + items.length) % items.length)
  const scrollCovers = (dir: number) => {
    const el = coversRef.current; if (!el) return
    const amount = dir * Math.max(240, el.clientWidth * 0.7)
    const atEnd = el.scrollLeft + el.clientWidth >= el.scrollWidth - 10
    const atStart = el.scrollLeft <= 10
    if (dir > 0 && atEnd) { el.scrollTo({ left: 0, behavior: 'smooth' }); return }
    if (dir < 0 && atStart) { el.scrollTo({ left: el.scrollWidth, behavior: 'smooth' }); return }
    el.scrollBy({ left: amount, behavior: 'smooth' })
  }
  useEffect(() => {
    const el = coversRef.current; if (!el) return;
    const activeEl = el.querySelector('.featured-cover.active') as HTMLElement | null;
    if (activeEl) {
      const left = activeEl.offsetLeft - (el.clientWidth / 2) + (activeEl.clientWidth / 2);
      el.scrollTo({ left, behavior: 'smooth' });
    }
  }, [active])

  return (
    <div className="featured-flow" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className={`hero featured-hero featured-hero-new ${(videoUrl || youtubeId) ? 'has-video' : 'no-video'}`}>
        <button className="coverflow-nav featured-nav featured-nav-left" onClick={() => go(active - 1)} aria-label="Previous">‹</button>
        <div className="featured-fade featured-fade-new" key={rom.id ?? active}>
          <div className="hero-art hero-art-left">{pickCover(rom) ? <img src={pickCover(rom)} alt={rom.name} /> : <div className="cover-placeholder">No Cover</div>}</div>
          <div className="hero-content hero-content-mid">
            <div className="hero-kicker">FEATURED</div>
            <h1 className="hero-title">{rom.name || rom.fs_name}</h1>
            <div className="hero-meta"><span className="pill">{rom.platform_name || rom.platform_slug || 'Unknown system'}</span>{(rom.metadatum?.first_release_date || rom.first_release_date) ? <span className="muted">{String(rom.metadatum?.first_release_date || rom.first_release_date).slice(0,4)}</span> : null}</div>
            <p className="hero-desc">{(rom.summary || rom.metadatum?.summary || 'No description available from RomM.').slice(0, 280)}</p>
            <div className="hero-actions"><Link className="btn btn-primary" to={`/rom/${rom.id}`}>View Game</Link><button className="btn btn-secondary" onClick={() => onDownload(rom)}>Download</button></div>
          </div>
          <div className="featured-video-wrap">
            {bg && <div className="featured-video-bg" style={{backgroundImage: `url(${bg})`}} />}
            <div className="featured-video-fade" />
            {!videoUrl && !youtubeId && bg ? <img className="featured-video" src={bg} alt="" /> : null}
            {!videoUrl && !youtubeId && !bg ? <div className="featured-video-empty" /> : null}
          </div>
          {(videoUrl || youtubeId) && (
            <div className="featured-video-right">
              {youtubeId ? <iframe className="featured-video" src={`https://www.youtube.com/embed/${youtubeId}?autoplay=1&mute=1&controls=0&loop=1&playlist=${youtubeId}&rel=0&modestbranding=1&cc_load_policy=0&cc_lang_pref=en&iv_load_policy=3&fs=0&disablekb=1&playsinline=1&showinfo=0`} title={rom.name || 'Video'} allow="autoplay; encrypted-media; picture-in-picture" /> : <video className="featured-video" src={videoUrl!} autoPlay muted loop playsInline poster={bg || undefined} />}
            </div>
          )}
        </div>
        <button className="coverflow-nav featured-nav featured-nav-right" onClick={() => go(active + 1)} aria-label="Next">›</button>
      </div>
      <div className="featured-media-bar">
        <button className="coverflow-nav featured-media-nav" onClick={() => scrollCovers(-1)} aria-label="Scroll left">‹</button>
        <div className="featured-covers" ref={coversRef}>
          {items.map((r: any, idx: number) => {
            const cover = pickCover(r); const isActive = idx === active
            return <button key={`${r.id}-${idx}`} className={`featured-cover ${isActive ? 'active' : ''}`} onClick={() => setActive(idx)} title={r.name || r.fs_name}>{cover ? <img src={cover} alt={r.name || ''} loading="lazy" /> : <div className="cover-placeholder small">{(r.name||'?').slice(0,1)}</div>}<div className="featured-cover-name">{r.name || r.fs_name}</div></button>
          })}
        </div>
        <button className="coverflow-nav featured-media-nav" onClick={() => scrollCovers(1)} aria-label="Scroll right">›</button>
      </div>
      <div className="featured-dots"><span className="muted" style={{fontSize:12}}>{active + 1} / {items.length}</span><span className="muted" style={{fontSize:12}}>{paused ? 'Paused' : 'Auto'}</span></div>
    </div>
  )
}

function GameCard({ rom }: { rom: any }) {
  const cover = pickCover(rom)
  return <Link to={`/rom/${rom.id}`} className="game-card"><div className="game-card-cover">{cover ? <img src={cover} alt={rom.name} loading="lazy" /> : <div className="cover-placeholder small">No Cover</div>}</div><div className="game-card-body"><div className="game-card-title" title={rom.name || rom.fs_name}>{rom.name || rom.fs_name}</div><div className="game-card-meta">{rom.platform_name || rom.platform_slug || ''}</div></div></Link>
}
function Shelf({ title, roms }: { title: string, roms: any[] }) {
  if (!roms || roms.length === 0) return null
  return <section className="shelf"><div className="shelf-header"><h2>{title}</h2></div><div className="shelf-row">{roms.map((r:any)=><GameCard key={r.id} rom={r} />)}</div></section>
}

function Home() {
  const nav = useNavigate()
  const cfg = useAsync(() => api.config(), [])
  const featured = useAsync(() => api.featured(), [])
  const recent = useAsync(() => api.roms({ limit: 12, order_by: 'id', order_dir: 'desc' }), [])
  const platforms = useAsync(() => api.platforms(), [])
  const [msg, setMsg] = useState<string | null>(null)
  const featuredItems = (featured.data?.items || []) as any[]
  const romItems = (recent.data?.items || recent.data?.results || recent.data || []) as any[]
  const plats = ((platforms.data?.items || []) as any[]).filter((p:any)=>Number(p.rom_count||0)>0)
  const loc = useLocation()
  const cfgCheck = useAsync(() => api.config(), [])
  useEffect(() => {
    const base = (cfgCheck.data as any)?.romm?.base_url
    const path = loc.pathname || ''
    if (cfgCheck.data && !String(base || '').trim() && !path.startsWith('/setup') && !path.startsWith('/pair') && !path.startsWith('/settings')) {
      nav('/setup')
    }
  }, [cfgCheck.data, loc.pathname])
  const recentlyViewed = useMemo(() => getRecentlyViewed(), [])
  async function doDownload(rom:any){ try{ await api.enqueueDownload(rom.id); nav('/downloads') } catch(e:any){ setMsg('Error: '+(e.message||e)) } }
  return (
    <div>
      <div className="container">
        {featured.loading && <div className="muted">Loading featured from RomM...</div>}
        {featured.error && <div className="error-box">Could not load featured games: {featured.error}</div>}
        {featuredItems.length > 0 && <FeaturedCoverFlow roms={featuredItems} onDownload={doDownload} />}
        {msg && <div className="notice">{msg}</div>}
      </div>
      <div className="container">
        <div className="section-block">
          <div className="section-header shelf-header"><h2>BROWSE BY SYSTEM</h2><span className="muted" style={{fontSize:12}}>{plats.length ? `${plats.length} systems` : ''}</span></div>
          <PlatformCoverFlow platforms={plats} />
          {plats.length === 0 && !platforms.loading && <div className="muted" style={{marginTop:12}}>No platforms found.</div>}
        </div>
        <Shelf title="RECENTLY VIEWED" roms={recentlyViewed} />
        <Shelf title="RECENTLY ADDED TO ROMM" roms={romItems.slice(0,10)} />
      </div>
    </div>
  )
}

function SearchPage() {
  const [sp] = useSearchParams()
  const q = sp.get('q') || ''
  const platformId = sp.get('platform_id') || ''
  const platforms = useAsync(() => api.platforms(), [])
  const roms = useAsync(() => api.roms({ search: q, limit: 80, platform_id: platformId || undefined }), [q, platformId])
  const items = (roms.data?.items || roms.data?.results || roms.data || []) as any[]
  const plats = (platforms.data?.items || []) as any[]
  const selectedPlat = plats.find((p:any)=>String(p.id)===String(platformId))
  return <div className="container page-pad"><div className="breadcrumbs"><Link to="/">Store</Link> <span>/</span> <span>Search</span></div><h1 className="page-title">Search: “{q}”{selectedPlat ? <span className="muted" style={{fontSize:18}}> in {platformName(selectedPlat)}</span> : null}</h1>{roms.loading && <div className="muted">Loading...</div>}{roms.error && <div className="error-box">{roms.error}</div>}<div className="grid">{items.map((r:any)=><GameCard key={r.id} rom={r} />)}</div>{!roms.loading && items.length===0 && <div className="muted">No results.</div>}</div>
}

function PlatformPage() {
  const { id } = useParams(); const [sp] = useSearchParams(); const qParam = sp.get('q') || ''
  const platforms = useAsync(() => api.platforms(), [])
  const [items, setItems] = useState<any[]>([])
  const [offset, setOffset] = useState(0)
  const [hasMore, setHasMore] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [letter, setLetter] = useState('')
  const [genre, setGenre] = useState('')
  const [series, setSeries] = useState('')
  const [company, setCompany] = useState('')
  const sentinelRef = useRef<HTMLDivElement | null>(null)
  const plats = (platforms.data?.items || []) as any[]
  const platform = plats.find((p:any)=>String(p.id)===String(id))
  const limit = 60

  useEffect(() => { setItems([]); setOffset(0); setHasMore(true); setError(null) }, [id, qParam])

  useEffect(() => {
    let alive = true
    async function load() {
      if (!hasMore && offset !== 0) return
      setLoading(true)
      try {
        const data:any = await api.roms({ platform_id: id, search: qParam || undefined, limit, offset })
        const page = (data?.items || data?.results || data || []) as any[]
        if (!alive) return
        setItems(prev => offset === 0 ? page : [...prev, ...page])
        setHasMore(page.length >= limit)
      } catch (e:any) { if (alive) setError(String(e.message||e)) }
      finally { if (alive) setLoading(false) }
    }
    load()
    return () => { alive = false }
  }, [id, qParam, offset])

  useEffect(() => {
    const el = sentinelRef.current
    if (!el) return
    const obs = new IntersectionObserver((entries) => {
      if (entries[0]?.isIntersecting && !loading && hasMore) setOffset(o => o + limit)
    }, { rootMargin: '600px' })
    obs.observe(el)
    return () => obs.disconnect()
  }, [loading, hasMore])

  function normList(v:any): string[] {
    if (Array.isArray(v)) return v.map(x => typeof x === 'string' ? x : (x?.name || '')).filter(Boolean)
    if (typeof v === 'string' && v) return [v]
    return []
  }

  const allGenres = Array.from(new Set(items.flatMap((r:any)=>normList(r.metadatum?.genres || r.genres)))).sort()
  const allSeries = Array.from(new Set(items.flatMap((r:any)=>normList(r.metadatum?.franchises || r.metadatum?.collections)))).sort()
  const allCompanies = Array.from(new Set(items.flatMap((r:any)=>normList(r.metadatum?.companies)))).sort()

  const filtered = items.filter((r:any) => {
    const name = String(r.name || r.fs_name || '')
    if (letter && !name.toUpperCase().startsWith(letter)) return false
    if (genre) {
      const gs = normList(r.metadatum?.genres || r.genres).map(x=>x.toLowerCase())
      const g = genre.toLowerCase()
      if (!gs.some(x => x.includes(g))) return false
    }
    if (series) {
      const ss = normList(r.metadatum?.franchises || r.metadatum?.collections).map(x=>x.toLowerCase())
      if (!ss.some(x => x.includes(series.toLowerCase()))) return false
    }
    if (company) {
      const cs = normList(r.metadatum?.companies).map(x=>x.toLowerCase())
      if (!cs.some(x => x.includes(company.toLowerCase()))) return false
    }
    return true
  })

  const letters = ['#', ...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')]

  return <div className="container page-pad">
    <div style={{position:'sticky', top:64, zIndex:20, background:'var(--bg2)', padding:'10px 12px', marginBottom:6, borderRadius:4}}>
    <div className="breadcrumbs"><Link to="/">Store</Link> <span>/</span> <span>{platform ? platformName(platform) : 'Platform'}</span></div>
    <div className="page-title-row" style={{alignItems:'flex-start', marginBottom:0}}>
      <div>
        <h1 className="page-title">{platform ? platformName(platform) : 'Platform'}</h1>
        <div className="muted">{platform?.batocera_folder ? <>Folder: <code>{platform.batocera_folder}</code></> : null} {items.length ? ` · ${items.length} games loaded` : ''}{qParam ? <> · filter: <code>{qParam}</code> <Link to={`/platform/${id}`} style={{marginLeft:8}}>Clear</Link></> : null}</div>
        <div style={{display:'flex', gap:8, marginTop:10, flexWrap:'wrap'}}>
          <SimpleSelect value={genre} onChange={(v:any)=>setGenre(String(v))} className="search-system" style={{maxWidth:220}} options={[{value:'',label:'All genres'}, ...['Shooter','FPS','Action','Adventure','RPG','Sports','Racing','Puzzle','Platform','Fighting','Strategy','Simulation'].concat(allGenres).filter((v,i,a)=>a.findIndex(x=>x.toLowerCase()===v.toLowerCase())===i).map(g=>({value:g,label:g}))]} />
          <SimpleSelect value={series} onChange={(v:any)=>setSeries(String(v))} className="search-system" style={{maxWidth:220}} options={[{value:'',label:'All series'}, ...allSeries.map(g=>({value:g,label:g}))]} />
          <SimpleSelect value={company} onChange={(v:any)=>setCompany(String(v))} className="search-system" style={{maxWidth:220}} options={[{value:'',label:'All companies'}, ...allCompanies.map(g=>({value:g,label:g}))]} />
        </div>
      </div>
      <div style={{display:'flex', gap:4, flexWrap:'wrap', justifyContent:'flex-end', maxWidth:420}}>
        {letters.map(l => <button key={l} className={`btn btn-small ${letter===l?'btn-primary':'btn-secondary'}`} onClick={()=>setLetter(letter===l?'':l)} style={{minWidth:28, padding:'4px 6px'}}>{l}</button>)}
      </div>
    </div>
    </div>
    {error && <div className="error-box">{error}</div>}
    <div className="grid">{filtered.map((r:any)=><GameCard key={r.id} rom={r} />)}</div>
    {loading && <div className="muted" style={{padding:'16px 0'}}>Loading more...</div>}
    {!loading && filtered.length===0 && <div className="muted">No results.</div>}
    <div ref={sentinelRef} style={{height:1}} />
  </div>
}

function GameDetail() {
  const { id } = useParams(); const nav = useNavigate()
  const { data: rom, loading, error } = useAsync(() => api.rom(Number(id)), [id])
  const cfg = useAsync(() => api.config(), [])
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [local, setLocal] = useState<any>(null); const [ra, setRa] = useState<any>(null)
  const [similar, setSimilar] = useState<any[]>([]); const [recommended, setRecommended] = useState<any[]>([])
  const [romSaves, setRomSaves] = useState<any[]>([])
  const [activeShot, setActiveShot] = useState(0); const [showVideo, setShowVideo] = useState(true); const [achPage, setAchPage] = useState(0)
  const [downloadFormat, setDownloadFormat] = useState(''); const [showFormatPicker, setShowFormatPicker] = useState(false)
  useEffect(() => { setActiveShot(0); setShowVideo(true); setAchPage(0) }, [rom?.id])
  useEffect(() => { if (rom?.id) pushRecentlyViewed(rom) }, [rom?.id])
  useEffect(() => {
    if (!rom?.id) return
    let alive = true
    const load = () => api.localStatus(rom.id).then((st)=>{ if(alive) setLocal(st) }).catch(()=>{ if(alive) setLocal(null) })
    load()
    const t = setInterval(load, 3000)
    return () => { alive = false; clearInterval(t) }
  }, [rom?.id, msg])
  useEffect(() => { if (!rom?.id) return; api.romRa(rom.id).then(setRa).catch(()=>setRa(null)) }, [rom?.id])
  useEffect(() => { if (!rom?.id) return; api.romSaves(rom.id).then((d:any)=>setRomSaves(d?.items||[])).catch(()=>setRomSaves([])) }, [rom?.id])
  useEffect(() => {
    if (!rom?.id) return
    const franchise = (rom?.metadatum?.franchises || [])[0] || (rom?.metadatum?.collections || [])[0]
    const baseName = String(rom?.name || rom?.fs_name_no_tags || '').split(':')[0].split(' - ')[0].replace(/[0-9]+/g,'').trim()
    const q = String(franchise || baseName || '').trim()
    ;(async () => { try {
      let items:any[] = []
      if (q.length >= 2) { const d:any = await api.roms({ search: q, platform_id: rom.platform_id, limit: 12 }); items=((d?.items||d?.results)||[]).filter((r:any)=>String(r.id)!==String(rom.id)); if(items.length<2){ const d2:any = await api.roms({ search: q, limit: 12 }); const extra=((d2?.items||d2?.results)||[]).filter((r:any)=>String(r.id)!==String(rom.id)); if(extra.length>items.length) items=extra } }
      if (items.length < 1 && rom.platform_id) { const d3:any = await api.roms({ platform_id: rom.platform_id, limit: 20 }); items=((d3?.items||d3?.results)||[]).filter((r:any)=>String(r.id)!==String(rom.id)) }
      setSimilar(items.slice(0,8))
    } catch { setSimilar([]) } })()
  }, [rom?.id])
  useEffect(() => { if (!rom?.id || !rom?.platform_id) { setRecommended([]); return } ;(async()=>{ try{ const dr:any = await api.roms({ platform_id: rom.platform_id, limit: 50 }); const pool=((dr?.items||dr?.results)||[]).filter((x:any)=>String(x.id)!==String(rom.id)); pool.sort(()=>Math.random()-0.5); setRecommended(pool.slice(0,5)) }catch{ setRecommended([]) } })() }, [rom?.id, rom?.platform_id])

  async function queueDownload(format?: string) { if(!rom) return; try{ setBusy(true); setMsg(null); await api.enqueueDownload(rom.id, undefined, format || undefined); setMsg('Download queued. See Downloads page.'); setShowFormatPicker(false) } catch(e:any){ setMsg('Error: '+(e.message||e)) } finally { setBusy(false) } }
  async function download() {
    const dcfg:any = (cfg.data as any)?.downloads || {}
    const conversionEnabled = !!dcfg.conversion_enabled
    const formats = Array.isArray((rom as any)?.download_formats) ? (rom as any).download_formats : []
    const platformKey = String((rom as any)?.platform_slug || (rom as any)?.platform_fs_slug || '').toLowerCase()
    const sysCfg = (dcfg.system_formats || {})[platformKey] || {}
    const systemConversionEnabled = sysCfg.enabled !== false
    const defaultFormat = sysCfg.default_format || dcfg.default_format || ''
    const auto = sysCfg.auto_select ?? dcfg.auto_select_default_format ?? false
    if (conversionEnabled && systemConversionEnabled && formats.length > 0) {
      if (auto && defaultFormat && formats.includes(defaultFormat)) { await queueDownload(defaultFormat); return }
      setDownloadFormat(defaultFormat && formats.includes(defaultFormat) ? defaultFormat : ''); setShowFormatPicker(true); return
    }
    await queueDownload(undefined)
  }

  if (loading) return <div className="container page-pad muted">Loading...</div>
  if (error) return <div className="container page-pad error-box">{error}</div>
  if (!rom) return null

  const shots = pickScreenshots(rom)
  const cover = pickCover(rom)
  const files = (rom as any).files || []
  const totalSize = files.reduce((sum:number,f:any)=>sum+Number(f.file_size_bytes||0),0) || Number((rom as any).fs_size_bytes||0)
  const formatBytes = (n:number)=>{ if(!n) return ''; const units=['B','KB','MB','GB','TB']; let i=0,v=n; while(v>=1024&&i<units.length-1){v/=1024;i++} return `${v>=10||i===0?v.toFixed(0):v.toFixed(1)} ${units[i]}` }
  const videoUrlRaw = (rom as any)?.metadatum?.video_normalized_url || (rom as any)?.metadatum?.video_url || (rom as any)?.video_url || (rom as any)?.video_normalized_url || (rom as any)?.ss_metadata?.video_normalized_url || (rom as any)?.ss_metadata?.video_url
  const youtubeId = (rom as any)?.youtube_video_id || (rom as any)?.metadatum?.youtube_video_id || (rom as any)?.igdb_metadata?.youtube_video_id
  const videoUrl = videoUrlRaw ? assetUrl(videoUrlRaw) : undefined
  const hasVideo = !!(videoUrl || youtubeId)
  const mainShot = shots[activeShot] || cover
  const summary = (rom as any).summary || (rom as any).metadatum?.summary || (rom as any).metadatum?.description || 'No description available from RomM.'
  const genres = (rom as any).metadatum?.genres || (rom as any).genres || []
  const companies = (rom as any).metadatum?.companies || []
  const ratings: {label:string,value:string}[] = []
  const avg = (rom as any)?.metadatum?.average_rating ?? (rom as any)?.average_rating
  if (avg) ratings.push({label:'Average', value:`${Math.round(Number(avg))}%`})
  const igdb = (rom as any)?.igdb_metadata?.total_rating ?? (rom as any)?.igdb_metadata?.aggregated_rating
  if (igdb) ratings.push({label:'IGDB', value:`${Math.round(Number(igdb))}%`})
  const lb = (rom as any)?.launchbox_metadata?.community_rating
  if (lb) ratings.push({label:'LaunchBox', value:`${Number(lb).toFixed(1)}/5`})

  return (
    <div className="container page-pad">
      <div className="breadcrumbs"><Link to="/">Store</Link> <span>/</span> {(rom as any).platform_id ? <><Link to={`/platform/${(rom as any).platform_id}`}>{(rom as any).platform_name || (rom as any).platform_slug || 'Platform'}</Link> <span>/</span></> : null}<span>{(rom as any).name || (rom as any).fs_name}</span></div>
      <h1 className="detail-title">{(rom as any).name || (rom as any).fs_name}</h1>
      <div className="detail-layout">
        <div className="detail-main">
          <div className="media-main">
            {showVideo && hasVideo ? (
              youtubeId && !videoUrl ? <iframe className="media-video" src={`https://www.youtube.com/embed/${youtubeId}?rel=0&autoplay=1&mute=1`} title={(rom as any).name || 'Game video'} allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowFullScreen /> : <video className="media-video" src={videoUrl} controls autoPlay muted loop playsInline poster={mainShot || undefined} />
            ) : mainShot ? <img src={mainShot} alt={(rom as any).name} /> : <div className="cover-placeholder hero-ph">No Media</div>}
          </div>
          {(hasVideo || shots.length > 1) && (
            <div className="media-thumbs">
              {hasVideo && <button className={`thumb thumb-video ${showVideo ? 'active' : ''}`} onClick={() => setShowVideo(true)} title="Video">{(cover || mainShot) ? <img src={cover || mainShot} alt="Video" /> : null}<div className="thumb-video-label thumb-video-overlay">▶</div></button>}
              {shots.slice(0,6).map((s,i)=>(<button key={i} className={`thumb ${(!showVideo && i===activeShot)?'active':''}`} onClick={()=>{setActiveShot(i); setShowVideo(false)}}><img src={s} alt="" /></button>))}
            </div>
          )}
          {ratings.length > 0 && <div className="detail-block"><h3>Ratings</h3><div className="ratings-row">{ratings.map(r=>(<div key={r.label} className="rating-box"><div className="rating-value">{r.value}</div><div className="rating-label">{r.label}</div></div>))}</div></div>}
          <div className="detail-block"><h3>About This Game</h3><p className="summary">{summary}</p></div>
          {similar.length > 0 && <div className="detail-block"><h3>More Like This</h3><div className="grid" style={{marginTop:12}}>{similar.map((r:any)=><GameCard key={`sim-${r.id}`} rom={r} />)}</div></div>}
        </div>
        <aside className="detail-side">
          <div className="side-cover">{cover ? <img src={cover} alt={(rom as any).name} /> : <div className="cover-placeholder">No Cover</div>}</div>
          <div className="side-desc">{(summary || '').slice(0,180)}{summary && summary.length>180 ? '…' : ''}</div>
          <div className="side-meta">
            <div className="meta-row"><span className="meta-label">Platform</span><span className="meta-value">{(rom as any).platform_name || (rom as any).platform_slug || '-'}</span></div>
            <div className="meta-row"><span className="meta-label">Batocera folder</span><span className="meta-value"><code>{(rom as any).batocera_folder || '-'}</code></span></div>
            {files.length > 0 && <div className="meta-row"><span className="meta-label">Files</span><span className="meta-value">{files.length}</span></div>}
            {totalSize > 0 && <div className="meta-row"><span className="meta-label">Size</span><span className="meta-value">{formatBytes(totalSize)}</span></div>}
          </div>
          <div className="buy-box">
            <div className="buy-title">Download to roms folder</div>
            <div className="buy-sub">Saves to <code>{(rom as any).batocera_folder || 'system'}</code> folder</div>
            {local?.any_exists && <div className="buy-msg" style={{marginBottom:10}}>✓ Already downloaded locally</div>}
            <div className="buy-actions" style={{display:'flex', gap:0, alignItems:'stretch'}}>
              {local?.any_exists ? (
                <>
                  <button className="btn btn-block" disabled style={{background:'#3a3f45', color:'#c7d5e0', cursor:'default', borderTopRightRadius:0, borderBottomRightRadius:0, opacity:1}}>Downloaded</button>
                  <button className="btn" title="Delete ROM" style={{background:'#8b2e2e', color:'#fff', borderTopLeftRadius:0, borderBottomLeftRadius:0, minWidth:44, padding:'0 12px'}} onClick={()=>setConfirmDelete(true)}>🗑</button>
                </>
              ) : (
                <button className="btn btn-primary btn-block" onClick={download} disabled={busy}>{busy ? 'Queuing...' : 'Download'}</button>
              )}
            </div>
            {confirmDelete && local?.any_exists && (
              <div style={{marginTop:10, padding:'10px', background:'rgba(0,0,0,0.25)', border:'1px solid rgba(255,255,255,0.08)', borderRadius:4}}>
                <div className="muted" style={{marginBottom:8}}>Delete this downloaded ROM? Are you sure?</div>
                <div style={{display:'flex', gap:8}}>
                  <button className="btn btn-small" style={{background:'#8b2e2e', color:'#fff'}} onClick={async()=>{ try{ await api.deleteLocalRom((rom as any).id); setMsg('Deleted local ROM file.'); setConfirmDelete(false); setLocal((prev:any)=>({...(prev||{}), any_exists:false, files:[]})); const st=await api.localStatus((rom as any).id); setLocal(st); } catch(e:any){ setMsg('Error: '+(e.message||e)); setConfirmDelete(false) } }}>Yes</button>
                  <button className="btn btn-secondary btn-small" onClick={()=>setConfirmDelete(false)}>No</button>
                </div>
              </div>
            )}
            {showFormatPicker && Array.isArray((rom as any).download_formats) && (rom as any).download_formats.length > 0 && (
              <div className="format-picker"><div className="muted" style={{fontSize:12, marginBottom:8}}>Select download format</div><SimpleSelect className="search-system" style={{width:'100%', maxWidth:'none', marginBottom:10}} value={downloadFormat} onChange={(v:any)=>setDownloadFormat(String(v))} options={[{value:'', label:'Original'}, ...(((rom as any).download_formats||[]).map((f:string)=>({value:f,label:f})))]} /><div style={{display:'flex', gap:8}}><button className="btn btn-primary btn-small" onClick={()=>queueDownload(downloadFormat||undefined)} disabled={busy}>Download</button><button className="btn btn-secondary btn-small" onClick={()=>setShowFormatPicker(false)}>Cancel</button></div></div>
            )}
            {msg && <div className="buy-msg">{msg} {msg.startsWith('Download queued') ? <Link to="/downloads">Open Downloads</Link> : null}</div>}
          </div>

          <div className="settings-card" style={{marginTop:16}}>
            <h3 style={{marginTop:0}}>Save</h3>
            {romSaves.length > 0 ? (<><div className="muted" style={{fontSize:12, marginBottom:8}}>Latest: {(romSaves[0] as any)?.file_name || (romSaves[0] as any)?.name || 'save'}</div><button className="btn btn-secondary btn-block" onClick={async()=>{ try{ setMsg('Downloading save...'); const r=await api.downloadRomSave((rom as any).id); setMsg(`Save downloaded to ${r.path}`)}catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Download Save</button></>) : <div className="muted">No save found in RomM for this game.</div>}
          </div>

          {((rom as any).path_manual || (rom as any).url_manual || (rom as any).manual_url) && <div className="settings-card" style={{marginTop:16}}><h3 style={{marginTop:0}}>Manual</h3><Link className="btn btn-secondary btn-block" to={`/rom/${(rom as any).id}/manual`}>View Manual</Link></div>}

          {recommended.length > 0 && <div className="settings-card" style={{marginTop:16}}><h3 style={{marginTop:0}}>Game Recommendations</h3><div className="similar-list">{recommended.map((r:any)=>{ const rating=(r as any)?.metadatum?.average_rating ?? (r as any)?.igdb_metadata?.total_rating; return <Link key={r.id} to={`/rom/${r.id}`} className="similar-item">{pickCover(r) ? <img className="similar-cover" src={pickCover(r)} alt={r.name||''} loading="lazy" /> : <div className="similar-cover similar-cover-empty" />}<span className="similar-name">{r.name || r.fs_name}{rating ? <span className="muted" style={{marginLeft:6, fontSize:11}}>({Math.round(Number(rating))}%)</span> : null}</span></Link> })}</div></div>}

          {ra && (ra as any).total > 0 && (() => { const perPage=10; const totalPages=Math.max(1,Math.ceil(((ra as any).achievements||[]).length/perPage)); const page=Math.min(achPage,totalPages-1); const pageItems=((ra as any).achievements||[]).slice(page*perPage,page*perPage+perPage); return (
            <div className="detail-block achievements-block sidebar-ach">
              <div className="ach-header"><h3>RetroAchievements</h3><div className="ach-meta muted">{(ra as any).ra_username ? <span>{(ra as any).ra_username}</span> : <span>Not linked</span>}<span> · {(ra as any).unlocked}/{(ra as any).total}</span></div></div>
              <div className="ach-progress"><div className="ach-progress-bar" style={{width:`${(ra as any).total ? ((ra as any).unlocked/(ra as any).total)*100 : 0}%`}} /></div>
              <div className="ach-grid">{pageItems.map((a:any)=>{ const icon=assetUrl(a.unlocked ? (a.badge_url||a.badge_path||a.badge_url_lock||a.badge_path_lock) : (a.badge_url_lock||a.badge_path_lock||a.badge_url||a.badge_path)); return <div key={a.ra_id} className={`ach-item ${a.unlocked?'unlocked':'locked'}`}><div className="ach-icon">{icon ? <img src={icon} alt={a.title} loading="lazy" /> : <div className="ach-icon-fallback">🏆</div>}</div><div className="ach-info"><div className="ach-title">{a.title}</div><div className="ach-desc">{a.description}</div><div className="ach-points">{a.points?`${a.points} pts`:''}{a.unlock_date?` · Unlocked ${String(a.unlock_date).slice(0,10)}`:''}</div></div></div> })}</div>
              {totalPages>1 && <div className="ach-pager"><button className="btn btn-secondary btn-small" onClick={()=>setAchPage(p=>Math.max(0,p-1))} disabled={page===0}>Prev</button><span className="muted">Page {page+1} / {totalPages}</span><button className="btn btn-secondary btn-small" onClick={()=>setAchPage(p=>Math.min(totalPages-1,p+1))} disabled={page>=totalPages-1}>Next</button></div>}
            </div>
          )})()}
        </aside>
      </div>
    </div>
  )
}

function ManualPage() {
  const { id } = useParams()
  const { data: rom, loading, error } = useAsync(() => api.rom(Number(id)), [id])
  const manual = assetUrl((rom as any)?.path_manual || (rom as any)?.url_manual || (rom as any)?.manual_url)
  return <div className="container page-pad" style={{maxWidth:'1400px'}}><div className="breadcrumbs"><Link to="/">Store</Link> <span>/</span> {id ? <Link to={`/rom/${id}`}>{(rom as any)?.name || 'Game'}</Link> : <span>Game</span>} <span>/</span> <span>Manual</span></div><h1 className="page-title">Manual{(rom as any)?.name ? ` — ${(rom as any).name}` : ''}</h1>{loading && <div className="muted">Loading...</div>}{error && <div className="error-box">{error}</div>}{manual ? <div style={{background:'#111', border:'1px solid #2a475e', borderRadius:4, overflow:'hidden', height:'80vh'}}><iframe src={manual} title="Manual PDF" style={{width:'100%', height:'100%', border:0}} /></div> : (!loading && <div className="muted">No manual available.</div>)}</div>
}

function DownloadsPage() {
  const { data, loading, error, setData } = useAsync(() => api.downloads(), [])
  useEffect(() => { const t = setInterval(async()=>{ try{ setData(await api.downloads()) }catch{} }, 2000); return ()=>clearInterval(t) }, [])
  const items = (data?.items || []) as any[]
  return <div className="container page-pad"><div style={{display:'flex', justifyContent:'space-between', alignItems:'center', gap:16, flexWrap:'wrap'}}><div><h1 className="page-title">Downloads</h1><p className="muted">ROMs download from RomM into your roms folder.</p></div><button className="btn btn-secondary" onClick={async()=>{ await api.clearDownloads(); setData(await api.downloads()) }}>Clear Finished</button></div>{loading && <div className="muted">Loading...</div>}{error && <div className="error-box">{error}</div>}<div className="downloads-list">{items.map((j:any)=>{ const pct=j.bytes_total?Math.min(100,Math.floor((j.bytes_downloaded/j.bytes_total)*100)):0; return <div key={j.id} className="download-row"><div className="download-main"><div className="download-name">{j.rom_name || `ROM #${j.rom_id}`}</div><div className="download-sub muted"><code>{j.system_folder}</code> · {j.file_name} {j.convert_to ? <span className="muted">→ {j.convert_to}</span> : null} · <span className={`status status-${j.status}`}>{j.status}</span></div><div className="progress"><div className="progress-bar" style={{width:`${j.status==='completed'?100:pct}%`}} /></div><div className="download-meta muted">{j.bytes_total ? `${(j.bytes_downloaded/1048576).toFixed(1)} / ${(j.bytes_total/1048576).toFixed(1)} MB (${pct}%)` : (j.bytes_downloaded ? `${(j.bytes_downloaded/1048576).toFixed(1)} MB` : '')}{j.error ? <span className="error-text"> · {j.error}</span> : (j.message ? <span className="muted"> · {j.message}</span> : null)}</div></div><div className="download-actions">{(j.status==='queued'||j.status==='downloading'||j.status==='verifying') && <button className="btn btn-secondary btn-small" onClick={async()=>{ await api.cancelDownload(j.id); setData(await api.downloads()) }}>Cancel</button>}{(j.status==='failed'||j.status==='cancelled') && <button className="btn btn-secondary btn-small" onClick={async()=>{ await api.retryDownload(j.id); setData(await api.downloads()) }}>Retry</button>}</div></div> })}{!loading && items.length===0 && <div className="empty">No downloads yet.</div>}</div></div>
}

function BiosStorePage() {
  const cfg = useAsync(() => api.biosConfig(), [])
  const items = useAsync(() => api.biosItems(), [])
  const rommBios = useAsync(() => api.biosRomm(), [])
  const [msg, setMsg] = useState<string | null>(null)
  const bios = cfg.data as any
  const list = (items.data?.items || []) as any[]
  const firmwareList = (rommBios.data?.firmware || []) as any[]
  const targets = bios?.targets || {}
  const rows = [['EmuDeck','emudeck'],['RetroDECK','retrodeck'],['RetroArch','retroarch'],['LaunchBox (Linux)','launchbox_linux'],['Custom','custom']] as const
  async function install(itemId: string) { try{ setMsg('Installing...'); const r=await api.biosInstall(itemId); setMsg(r.ok ? 'Installed to enabled targets.' : `Finished with errors`); (items as any).setData(await api.biosItems()) } catch(e:any){ setMsg('Error: '+(e.message||e)) } }
  return (
    <div className="container page-pad">
      <h1 className="page-title">BIOS Store</h1>
      <p className="muted">Download BIOS files for emulators that need them. Uses a local/user-provided manifest (no copyrighted BIOS bundled).</p>
      <div className="settings-card">
        <h3>BIOS Targets</h3>
        <div className="muted" style={{marginBottom:10}}>Main folder: <code>{bios?.main_dir || '(not set)'}</code></div>
        <div className="muted" style={{marginBottom:10}}>Manifest: <code>{items.data?.manifest_path || bios?.manifest_path || '(not set)'}</code></div>
        <div className="friends-table-wrap"><table className="friends-table"><thead><tr><th>Emulator</th><th>Enabled</th><th>Root Dir</th><th>Path</th></tr></thead><tbody>
          {rows.map(([label,key]) => (<tr key={key}><td>{label}</td><td className="muted">{String((targets as any)?.[key]?.enabled ?? false)}</td><td><code>{(targets as any)?.[key]?.root || ''}</code></td><td><code>{(targets as any)?.[key]?.path || ''}</code></td></tr>))}
        </tbody></table></div>
      </div>
      <div className="settings-card">
        <h3>Sync Firmware to Targets</h3>
        <div style={{display:'flex', gap:8, flexWrap:'wrap'}}>
          {(['emudeck','retrodeck','retroarch','launchbox_linux','custom'] as const).map((key) => (
            <button key={key} className="btn btn-secondary btn-small" onClick={async()=>{ try{ setMsg(`Syncing firmware to ${key}...`); const r=await api.biosFirmwareSync(key); setMsg(`Queued ${r.queued || 0} firmware downloads, skipped ${r.skipped || 0}. Check Downloads.`)}catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Sync to {key}</button>
          ))}
        </div>
      </div>
      {msg && <div className="notice">{msg}</div>}
      <div className="settings-card">
        <h3>RomM Firmware / BIOS Files</h3>
        {rommBios.loading && <div className="muted">Loading from RomM...</div>}
        {firmwareList.length === 0 && !rommBios.loading ? <div className="muted">No firmware found in RomM.</div> : (
          <div className="downloads-list">{firmwareList.map((f:any)=>(
            <div key={`fw-${f.id}`} className="download-row"><div className="download-main"><div className="download-name">{f.name}</div><div className="download-sub muted"><span>Firmware</span><span>{f.platform_name || ''}</span>{f.fs_size_bytes ? <span>{(Number(f.fs_size_bytes)/1048576).toFixed(1)} MB</span> : null}</div></div><div className="download-actions"><button className="btn btn-primary btn-small" onClick={async()=>{ try{ const r=await api.biosFirmwareDownload(f.id, f.name); setMsg(`Downloaded to ${r.path}`)}catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Download</button></div></div>
          ))}</div>
        )}
      </div>
      <div className="settings-card">
        <h3>Local BIOS Manifest</h3>
        {items.data?.note && <div className="muted" style={{marginBottom:10}}>{items.data.note}</div>}
        {list.length === 0 ? <div className="empty">No BIOS items yet. Add a local BIOS manifest/source (legal/user-provided).{items.data?.missing_manifest ? <> Missing manifest at <code>{items.data?.manifest_path}</code>.</> : null}</div> : (
          <div className="downloads-list">{list.map((b:any)=>(
            <div key={b.id} className="download-row"><div className="download-main"><div className="download-name">{b.name}</div><div className="download-sub muted">{b.system ? <span>{b.system}</span> : null}<span>{b.required ? 'Required' : 'Optional'}</span><span className={`status ${b.installed ? 'status-completed' : (b.partially_installed ? 'status-queued' : 'status-failed')}`}>{b.installed ? 'Installed' : (b.partially_installed ? 'Partial' : 'Missing')}</span></div><div className="muted" style={{fontSize:12}}>{(b.files||[]).map((f:any)=>f.filename).join(', ')}</div></div><div className="download-actions"><button className="btn btn-primary btn-small" onClick={() => install(String(b.id))}>Install</button></div></div>
          ))}</div>
        )}
      </div>
    </div>
  )
}


function PairPage() {
  const nav = useNavigate()
  const [baseUrl, setBaseUrl] = useState('')
  const [userCode, setUserCode] = useState('')
  const [deviceCode, setDeviceCode] = useState('')
  const [pin, setPin] = useState('')
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { (async()=>{ try{ const cfg:any = await api.config(); setBaseUrl(cfg?.romm?.base_url || '') } catch{} })() }, [])

  const start = async () => {
    setBusy(true); setStatus('Starting pairing...')
    try {
      if (baseUrl) await fetch('/api/config', { method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ romm: { base_url: baseUrl } }) })
      const r:any = await fetch('/api/pair/start', { method:'POST' }).then(r=>r.json())
      if (r.detail) throw new Error(r.detail)
      setDeviceCode(r.device_code || '')
      setUserCode(r.user_code || '')
      setPin(r.user_code || '')
      setStatus('Approve this code in RomM (web UI), then click Check/Complete.')
    } catch(e:any) { setStatus(String(e.message||e)) } finally { setBusy(false) }
  }

  const poll = async () => {
    if (!deviceCode) { setStatus('Start pairing first.'); return }
    setBusy(true); setStatus('Checking pairing...')
    try {
      const r:any = await fetch('/api/pair/poll', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ device_code: deviceCode }) }).then(r=>r.json())
      if (r.saved || r.access_token || r.token) {
        setStatus('Paired! API key saved to Rommy config.')
        setTimeout(()=>nav('/'), 800)
      } else {
        setStatus(`Status: ${r.status || r.detail || 'pending'}`)
      }
    } catch(e:any) { setStatus(String(e.message||e)) } finally { setBusy(false) }
  }

  return (
    <div className="container page-pad">
      <h1 className="page-title">Pair Device</h1>
      <div className="settings-card">
        <h3>RomM Connection</h3>
        <div style={{display:'grid', gap:10, gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))'}}>
          <label className="setting-row"><span>RomM Base URL</span><input value={baseUrl} onChange={e=>setBaseUrl(e.target.value)} placeholder="http://romm.local:8080" /></label>
          <label className="setting-row"><span>Pairing PIN / User Code</span><input value={pin || userCode} onChange={e=>setPin(e.target.value)} placeholder="Code will appear after Start" /></label>
        </div>
        <div style={{display:'flex', gap:10, marginTop:12, flexWrap:'wrap'}}>
          <button className="btn btn-primary" disabled={busy} onClick={start}>{busy ? 'Working...' : 'Start Pairing'}</button>
          <button className="btn btn-secondary" disabled={busy || !deviceCode} onClick={poll}>Check / Complete</button>
          <button className="btn btn-secondary" onClick={()=>nav('/settings')}>Open Settings</button>
        </div>
        {status && <div className="muted" style={{marginTop:12}}>{status}</div>}
        <div className="muted" style={{marginTop:10, fontSize:12}}>Start pairing to generate a code, approve it in RomM, then click Check / Complete to save the API key into Rommy.</div>
      </div>
    </div>
  )
}
function SettingsPage({ tab = 'general' as 'general' | 'convert' | 'saves' }) {
  const { data, loading, error } = useAsync(() => api.health(), [])
  const cfg = useAsync(() => api.config(), [])
  const platforms = useAsync(() => api.platforms(), [])
  const ps2ids = useAsync(() => api.ps2GameIdsStatus(), [])
  const [form, setForm] = useState<any>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const plats = (platforms.data?.items || []) as any[]
  useEffect(() => { if (cfg.data && !form) setForm(JSON.parse(JSON.stringify(cfg.data))) }, [cfg.data])
  function setPath(path: string[], value: any) { setForm((prev: any) => { const next = JSON.parse(JSON.stringify(prev || {})); let cur = next; for (let i=0;i<path.length-1;i++){ const k=path[i]; if(typeof cur[k] !== 'object' || cur[k]==null) cur[k]={}; cur = cur[k] } cur[path[path.length-1]] = value; return next }) }
  const [saving, setSaving] = useState(false)
  async function save() { try { setSaving(true); setMsg('Saving...'); const saved = await api.saveConfig(form); setForm(saved); setMsg('Saved. Live config reloaded.'); setTimeout(()=>setMsg(null), 2500) } catch (e:any) { setMsg('Error: ' + (e.message||e)) } finally { setSaving(false) } }
  const dcfg = (form?.downloads || {}) as any
  const sysFormats = dcfg.system_formats || {}
  function setSystemCfg(key: string, patch: any) { const next = { ...(sysFormats[key] || {}), ...patch }; setPath(['downloads','system_formats', key], next) }
  const input = (label:string, value:any, onChange:(v:string)=>void, type='text') => (<label style={{display:'grid', gap:4}}><span className="muted" style={{fontSize:12}}>{label}</span><input type={type} value={value ?? ''} onChange={e=>onChange(e.target.value)} style={{padding:'8px', background:'#0f1922', color:'#fff', border:'1px solid #2a475e', borderRadius:3}} /></label>)
  const check = (label:string, value:any, onChange:(v:boolean)=>void) => (<label style={{display:'flex', gap:8, alignItems:'center'}}><input type="checkbox" checked={!!value} onChange={e=>onChange(e.target.checked)} /><span>{label}</span></label>)

  return (
    <div className="container page-pad">
      <h1 className="page-title">Settings / Status</h1>
      <p className="muted">Edit settings here and save to <code>config.yaml</code> (live reload enabled).</p>
      <div style={{display:'flex', gap:8, margin:'16px 0'}}>
        <Link className={`btn ${tab==='general'?'btn-primary':'btn-secondary'} btn-small`} to="/settings">General</Link>
        <Link className={`btn ${tab==='convert'?'btn-primary':'btn-secondary'} btn-small`} to="/settings/convert">Convert Games</Link>
        <Link className={`btn ${tab==='saves'?'btn-primary':'btn-secondary'} btn-small`} to="/settings/saves">Saves</Link>
      </div>
      {msg && <div className="notice">{msg}</div>}

      {tab === 'general' && (
        <>
          <div className="settings-card"><h3>RomM Connection</h3>{loading && <div className="muted">Checking...</div>}{error && <div className="error-box">{error}</div>}{data && <div className="muted" style={{marginBottom:10}}>RomM reachable: <strong>{String((data as any).romm?.ok)}</strong></div>}{form && <div style={{display:'grid', gap:10, gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))'}}>{input('RomM Base URL', form.romm?.base_url, v=>setPath(['romm','base_url'], v), 'password')}{input('RomM Username', form.romm?.username, v=>setPath(['romm','username'], v))}{input('RomM Password', form.romm?.password, v=>setPath(['romm','password'], v), 'password')}{input('RomM API Key', form.romm?.api_key, v=>setPath(['romm','api_key'], v), 'password')}</div>}</div>
          <div className="settings-card"><h3>Library / Downloads</h3>{form && <div style={{display:'grid', gap:10, gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))'}}>{input('Library Root', form.library?.root, v=>setPath(['library','root'], v))}<div style={{display:'grid', gap:6}}>
  <span className="muted" style={{fontSize:12}}>PS2 Game IDs (source: GitHub)</span>
  <div className="muted" style={{fontSize:12}}>{ps2ids.data?.up_to_date ? 'Up to date' : (ps2ids.data?.update_available ? 'Update available' : (ps2ids.loading ? 'Checking...' : (ps2ids.data?.error ? 'Could not check remote' : 'Status unknown')))}</div>
  {ps2ids.data?.update_available && <button className="btn btn-secondary btn-small" onClick={async()=>{ try{ setMsg('Updating PS2 game IDs...'); await api.ps2GameIdsUpdate(); (ps2ids as any).setData(await api.ps2GameIdsStatus()); setMsg('PS2 game IDs updated.') } catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Update PS2 Game IDs</button>}
  <div className="muted" style={{fontSize:11}}>{ps2ids.data?.local_path || ''}</div>
</div>{input('Max Concurrent Downloads', form.downloads?.max_concurrent, v=>setPath(['downloads','max_concurrent'], Number(v)||1), 'number')}<div style={{display:'grid', gap:8}}>{check('PS2 OPL rename', form.library?.ps2_rename_opl, v=>setPath(['library','ps2_rename_opl'], v))}</div></div>}</div>
          <div className="settings-card"><h3>BIOS Targets</h3>{form && <div style={{display:'grid', gap:10}}>{input('Main BIOS Folder', form.bios?.main_dir, v=>setPath(['bios','main_dir'], v))}{input('Manifest Path', form.bios?.manifest_path, v=>setPath(['bios','manifest_path'], v))}{(['emudeck','retrodeck','retroarch','launchbox_linux','custom'] as const).map(k => (<div key={k} style={{display:'grid', gap:8, gridTemplateColumns:'140px 90px 1fr 1fr', alignItems:'end'}}><strong>{k}</strong>{check('Enabled', (form.bios?.[k]?.enabled ?? form.bios?.targets?.[k]?.enabled), v=>{setPath(['bios',k,'enabled'], v); setPath(['bios','targets',k,'enabled'], v)})}{input('Root Dir', (form.bios?.[k]?.root ?? form.bios?.targets?.[k]?.root) || '', v=>{setPath(['bios',k,'root'], v); setPath(['bios','targets',k,'root'], v)})}{input('Path', (form.bios?.[k]?.path ?? form.bios?.targets?.[k]?.path) || '', v=>{setPath(['bios',k,'path'], v); setPath(['bios','targets',k,'path'], v)})}</div>))}</div>}</div>
          <div style={{margin:'12px 0'}}><button className="btn btn-primary" onClick={save} disabled={saving}>{saving ? 'Saving...' : 'Save Settings'}</button></div>
        </>
      )}

      {tab === 'convert' && (
        <div className="settings-card">
          <h3>Convert Games (per system)</h3>
          {form && (<>
            <div style={{display:'grid', gap:10, gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))', marginBottom:16}}>
              {check('Conversion enabled (global)', form.downloads?.conversion_enabled, v=>setPath(['downloads','conversion_enabled'], v))}
              <label style={{display:'grid', gap:4}}><span className="muted" style={{fontSize:12}}>Default format</span><select value={form.downloads?.default_format || ''} onChange={e=>setPath(['downloads','default_format'], e.target.value)} style={{padding:'8px', background:'#0f1922', color:'#fff', border:'1px solid #2a475e', borderRadius:3}}><option value="">(none / ask)</option>{['chd','rvz','iso','cso','zso','wbfs','nsz','xcz','nsp','xci','z3ds','cia','cci','zar','wua','cue/bin'].map(o => <option key={o} value={o}>{o}</option>)}</select></label>
              {check('Auto-select default format', form.downloads?.auto_select_default_format, v=>setPath(['downloads','auto_select_default_format'], v))}
            </div>
            <div className="friends-table-wrap"><table className="friends-table"><thead><tr><th>System</th><th>Enabled</th><th>Default Format</th><th>Auto Select</th></tr></thead><tbody>
              {plats.map((p:any) => { const key = String(p.slug || p.fs_slug || '').toLowerCase(); const sc = sysFormats[key] || {}; const formatOptions: Record<string,string[]> = { psx:['chd','iso','cue/bin'], ps2:['chd','cso','zso','iso'], psp:['chd','cso','zso','iso'], ngc:['rvz','iso'], wii:['rvz','iso','wbfs'], wiiu:['wua'], '3ds':['z3ds','cia','cci'], switch:['nsz','xcz','nsp','xci'], xbox360:['zar'], dc:['chd'], dreamcast:['chd'], segacd:['chd'], saturn:['chd'] }; const opts = formatOptions[key] || ['chd','iso','rvz','cso','zso','wbfs','nsz']; const current = sc.default_format || ''; return (
                <tr key={p.id}><td>{platformName(p)} <span className="muted" style={{fontSize:12}}>({key})</span></td><td><input type="checkbox" checked={sc.enabled !== false} onChange={e=>setSystemCfg(key,{enabled:e.target.checked})} /></td><td><select value={current} onChange={e=>setSystemCfg(key,{default_format:e.target.value})} style={{padding:'6px', background:'#0f1922', color:'#fff', border:'1px solid #2a475e', borderRadius:3, width:'100%'}}><option value="">(none / ask)</option>{opts.map(o => <option key={o} value={o}>{o}</option>)}{current && !opts.includes(current) && <option value={current}>{current}</option>}</select></td><td><input type="checkbox" checked={!!sc.auto_select} onChange={e=>setSystemCfg(key,{auto_select:e.target.checked})} /></td></tr>
              ) })}</tbody></table></div>
            <div style={{marginTop:12}}><button className="btn btn-primary" onClick={save} disabled={saving}>{saving ? 'Saving...' : 'Save Settings'}</button></div>
          </>)}
        </div>
      )}

      {tab === 'saves' && (
        <div className="settings-card">
          <h3>Saves Sync (RomM ↔ Device)</h3>
          <p className="muted">Sync saves between RomM and your local device. Configure targets below (saved to config).</p>
          {form && (<>
            <div style={{display:'grid', gap:10, gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))', marginBottom:16}}>
              {input('Main Saves Dir', form.saves?.main_dir, v=>setPath(['saves','main_dir'], v))}
              
            </div>
            <div className="friends-table-wrap"><table className="friends-table"><thead><tr><th>Target</th><th>Enabled</th><th>Root Dir</th><th>Path</th></tr></thead><tbody>
              {(['emudeck','retrodeck','retroarch','launchbox_linux','custom'] as const).map(k => (<tr key={k}><td>{k}</td><td><input type="checkbox" checked={!!((form.saves?.[k]?.enabled ?? form.saves?.targets?.[k]?.enabled))} onChange={e=>{setPath(['saves',k,'enabled'], e.target.checked); setPath(['saves','targets',k,'enabled'], e.target.checked)}} /></td><td><input value={(form.saves?.[k]?.root ?? form.saves?.targets?.[k]?.root) || ''} onChange={e=>{setPath(['saves',k,'root'], e.target.value); setPath(['saves','targets',k,'root'], e.target.value)}} style={{padding:'6px', background:'#0f1922', color:'#fff', border:'1px solid #2a475e', borderRadius:3, width:'100%'}} /></td><td><input value={(form.saves?.[k]?.path ?? form.saves?.targets?.[k]?.path) || ''} onChange={e=>{setPath(['saves',k,'path'], e.target.value); setPath(['saves','targets',k,'path'], e.target.value)}} style={{padding:'6px', background:'#0f1922', color:'#fff', border:'1px solid #2a475e', borderRadius:3, width:'100%'}} /></td></tr>))}
            </tbody></table></div>
            <div style={{display:'flex', gap:8, marginTop:12, flexWrap:'wrap'}}>
              <button className="btn btn-primary" onClick={save} disabled={saving}>{saving ? 'Saving...' : 'Save Settings'}</button>
              <button className="btn btn-secondary" onClick={async()=>{ try{ setMsg('Syncing from RomM...'); const r=await api.savesPull(undefined); setMsg(`Pull complete: downloaded ${r.downloaded}, skipped ${r.skipped}${r.errors?.length?`, errors ${r.errors.length}`:''}`)}catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Sync from RomM → Device</button>
              <button className="btn btn-secondary" onClick={async()=>{ try{ setMsg('Syncing to RomM...'); const r=await api.savesPush(undefined); setMsg(`Push complete: uploaded ${r.uploaded}, skipped ${r.skipped}${r.errors?.length?`, errors ${r.errors.length}`:''}`)}catch(e:any){ setMsg('Error: '+(e.message||e)) } }}>Sync from Device → RomM</button>
            </div>
          </>)}
        </div>
      )}
    </div>
  )
}

function ProfilePage() {
  const user = useAsync(() => api.user(), [])
  const users = useAsync(() => api.users(), [])
  const u = user.data as any
  const p = u?.ra_progression || {}
  const results = Array.isArray(p.results) ? p.results : []
  const friendItems = ((users.data?.items || []) as any[]).filter((x: any) => String(x.id) !== String(u?.id))
  return <div className="container page-pad"><h1 className="page-title">Profile</h1>{user.loading && <div className="muted">Loading...</div>}{u && <><div className="settings-card" style={{display:'flex', gap:16, alignItems:'center'}}>{(u.ra_avatar_url || u.avatar_url || u.avatar_path) ? <img className="profile-avatar" src={assetUrl(u.ra_avatar_url || u.avatar_url || u.avatar_path)} alt={u.username || ''} /> : <div className="profile-avatar-fallback">{String(u.ra_username || u.username || '?').slice(0,1).toUpperCase()}</div>}<div><div style={{color:'#fff', fontSize:24, fontWeight:700}}>{u.ra_username || u.username || 'User'}</div>{u.ra_username && <div className="muted">RetroAchievements: <a className="meta-link" href={`https://retroachievements.org/user/${encodeURIComponent(u.ra_username)}`} target="_blank" rel="noreferrer">{u.ra_username}</a></div>}</div></div><div className="settings-card"><h3>RetroAchievements Progress</h3><div className="profile-stats"><div className="profile-stat"><div className="profile-stat-num">{p.total ?? 0}</div><div className="muted">Games Tracked</div></div><div className="profile-stat"><div className="profile-stat-num">{p.total_awarded ?? 0}</div><div className="muted">Achievements Earned</div></div><div className="profile-stat"><div className="profile-stat-num">{p.total_awarded_hardcore ?? 0}</div><div className="muted">Hardcore</div></div><div className="profile-stat"><div className="profile-stat-num">{p.max_possible ?? 0}</div><div className="muted">Max Possible</div></div></div></div><div className="settings-card"><h3>Recent RA Progress</h3><div className="mapping-list">{results.slice(0,30).map((r:any,i:number)=>{ const cover=r.cover_url?assetUrl(r.cover_url):undefined; const title=r.game_title||`RA Game #${r.rom_ra_id}`; const link=r.rom_id?`/rom/${r.rom_id}`:`/search?q=${encodeURIComponent(r.game_title||String(r.rom_ra_id))}`; return <div key={r.rom_ra_id||i} className="mapping-row ra-progress-row">{cover ? <img className="ra-progress-cover" src={cover} alt={title} loading="lazy" /> : <div className="ra-progress-cover ra-progress-cover-empty" />}<span className="mapping-name"><Link className="meta-link" to={link}>{title}</Link>{r.platform_name ? <span className="muted" style={{marginLeft:8,fontSize:12}}>{r.platform_name}</span>:null}</span><span className="muted">{r.num_awarded||0} / {r.max_possible||0} earned</span></div> })}{results.length===0 && <div className="muted">No RA progression data.</div>}</div></div><div className="settings-card"><h3>Friends</h3><div className="friends-table-wrap"><table className="friends-table"><thead><tr><th>Friend</th><th>Source</th><th>What they're up to</th><th>Last active</th></tr></thead><tbody>{friendItems.map((f:any)=>(<tr key={f.id}><td><div className="friend-cell">{(f.ra_avatar_url||f.avatar_url||f.avatar_path)?<img className="friend-avatar" src={assetUrl(f.ra_avatar_url||f.avatar_url||f.avatar_path)} alt={f.username||''} />:<div className="friend-avatar-fallback">{String(f.ra_username||f.username||'?').slice(0,1).toUpperCase()}</div>}<div><div className="friend-name">{f.username||f.ra_username}</div><div className="muted" style={{fontSize:12}}>{f.ra_username?`RA: ${f.ra_username}`:''}</div></div></div></td><td className="muted">{f.source==='retroachievements'?'RetroAchievements':'RomM'}</td><td className="muted">{f.status||(f.ra_games_tracked?`${f.ra_games_tracked} RA games · ${f.ra_total_awarded||0} achievements`:'—')}</td><td className="muted">{f.last_active?String(f.last_active).slice(0,16).replace('T',' '):(f.last_login?String(f.last_login).slice(0,16).replace('T',' '):'—')}</td></tr>))}</tbody></table>{friendItems.length===0 && <div className="muted" style={{padding:'10px 0'}}>No other friends/users found.</div>}</div></div></>}</div>
}

function AboutPage() {
  return <div className="container page-pad"><h1 className="page-title">About Rommy</h1><div className="settings-card"><p style={{lineHeight:1.7, marginTop:0}}>Rommy is a Steam-store-themed web app for browsing your RomM library and downloading ROMs into your roms folder.</p><div className="kv"><div><span className="meta-label">Author</span> <span className="meta-value"><a className="meta-link" href="https://github.com/binarygeek119" target="_blank" rel="noreferrer">binarygeek119</a></span></div><div><span className="meta-label">GitHub</span> <span className="meta-value"><a className="meta-link" href="https://github.com/binarygeek119/decky-rommy" target="_blank" rel="noreferrer">github.com/binarygeek119/decky-rommy</a></span></div><div><span className="meta-label">RomM</span> <span className="meta-value"><a className="meta-link" href="https://romm.app/" target="_blank" rel="noreferrer">romm.app</a></span></div><div><span className="meta-label">System Icons</span> <span className="meta-value"><a className="meta-link" href="https://forums.launchbox-app.com/files/file/368-white-trim-platform-clear-logo-set/" target="_blank" rel="noreferrer">RetroNi</a></span></div><div><span className="meta-label">Steam Integration</span> <span className="meta-value"><a className="meta-link" href="https://decky.xyz/" target="_blank" rel="noreferrer">Decky</a></span></div></div></div></div>
}

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/platform/:id" element={<PlatformPage />} />
        <Route path="/rom/:id" element={<GameDetail />} />
        <Route path="/rom/:id/manual" element={<ManualPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/bios" element={<BiosStorePage />} />
        <Route path="/downloads" element={<DownloadsPage />} />
        <Route path="/setup" element={<SettingsPage tab="general" />} />
        <Route path="/pair" element={<PairPage />} />
        <Route path="/settings" element={<SettingsPage tab="general" />} />
        <Route path="/settings/convert" element={<SettingsPage tab="convert" />} />
        <Route path="/settings/Convert" element={<SettingsPage tab="convert" />} />
        <Route path="/settings/saves" element={<SettingsPage tab="saves" />} />
        <Route path="/settings/Saves" element={<SettingsPage tab="saves" />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/about" element={<AboutPage />} />
      </Routes>
    </Layout>
  )
}
