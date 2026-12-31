// Icon filename list (from /icons) + fuzzy matching
const ICONS: string[] = ["3DO Interactive Multiplayer.png", "APF Imagination Machine.png", "Aamber Pegasus 02.png", "Aamber Pegasus.png", "Acorn Archimedes.png", "Acorn Atom 01.png", "Acorn Electron 01.png", "Alf TV Game 01.png", "American Laser Games.png", "Amiga CD32.png", "Amiga.png", "Amstrad CPC 03.png", "Amstrad GX4000 01.png", "Amstrad GX4000 03.png", "Android 01.png", "Another Arcade Emulator.png", "Apogee BK-01.png", "Apple II.png", "Apple IIGS.png", "Apple PiPPiN.png", "Apps.png", "Arcade.png", "Atari 2600.png", "Atari 400 800 XL XE.png", "Atari 5200.png", "Atari 7800.png", "Atari Falcon 030 01.png", "Atari G42.png", "Atari Jaguar CD.png", "Atari Jaguar.png", "Atari Lynx 01.png", "Atari Pong.png", "Atari ST.png", "Atari System 1.png", "Atari System 2.png", "Atari XE.png", "BBC Microcomputer System.png", "Bally Astrocade 02.png", "Bandai Super Vision 8000.png", "Big Fish Games.png", "Big Fish Hidden Object Games.png", "Big Fish.png", "Camputers Lynx.png", "Capcom Play System II.png", "Capcom Play System III.png", "Capcom Play System.png", "Casio Loopy.png", "Casio PV-1000.png", "Casio PV-2000.png", "Cave 02.png", "Coleco ADAM.png", "Coleco Gemini.png", "Coleco.png", "Colecovision.png", "Commodore 128.png", "Commodore 64.png", "Commodore CDTV.png", "Commodore MAX Machine.png", "Commodore PET 01.png", "Commodore PET.png", "Commodore Plus 4.png", "Commodore VIC-20.png", "Console Hacks.png", "Crystal System.png", "DICE.png", "DINA.png", "Daphne 01.png", "Deezer.png", "Demul 01.png", "Dragon 32-64.png", "Dragon 32.png", "Dragon 64.png", "EA Origin.png", "EACA EG2000 Colour Genie.png", "Elektronika BK.png", "Emerson Arcadia 2001.png", "Enterprise.png", "Entex Adventure Vision 01.png", "Epoch Game Pocket Computer.png", "Epoch Super Cassette Vision.png", "Examu eX-BOARD.png", "Exelvision EXL 100.png", "Exidy Sorcerer Computer 02.png", "Fairchild Channel F.png", "Favourite 01.png", "Fightcade 01.png", "Final Burn Alpha 03.png", "Flash Games 01.png", "Fujitsu FM Towns II.png", "Fujitsu FM Towns Marty.png", "Fujitsu FM Towns.png", "Fujitsu FM-7.png", "Funtech Super Acan.png", "Future Pinball.png", "GCE Vectrex 01.png", "GCE Vectrex.png", "GOG.png", "Gaelco.png", "Game Wave Family Entertainment System.png", "Gamepark GP32 02.png", "Gamepark GP32.png", "Games.png", "HBMAME.png", "Hacks And Fan-Made.png", "Hartung Game Master.png", "Hector HRX.png", "Hyper Neo Geo 64.png", "IBM PC.png", "Infocom.png", "Intellivision 01.png", "Intertec Superbrain.png", "Interton VC 4000.png", "Jukebox 01.png", "Jupiter Ace.png", "Konix Multi-System.png", "LVIV PC-01.png", "LaserDisc Arcade.png", "LaserDisc.png", "Lightgun Games.png", "Locomalito.png", "MAME.png", "MESS.png", "MS-DOS.png", "MUGEN.png", "Mac OS.png", "Macintoch.png", "Magnavox Odyssey.png", "Matra And Hachette Alice.png", "Mattel Aquarius.png", "Mattel HyperScan.png", "Mega Duck.png", "Memotech MTX512.png", "Microsoft MSX.png", "Microsoft MSX2+.png", "Microsoft MSX2.png", "Microsoft Xbox 360.png", "Microsoft Xbox LIVE Arcade.png", "Microsoft Xbox One.png", "Microsoft Xbox.png", "NEC PC-8801.png", "NEC PC-9801.png", "NEC PC-Fx.png", "NEC Turbo Duo 01.png", "NEC Turbo Duo 02.png", "NEC Turbo Duo.png", "NUON.png", "Namco System 22.png", "Nesica X Live.png", "Nintendo 3DS.png", "Nintendo 64 01.png", "Nintendo 64DD 01.png", "Nintendo Color TV Game.png", "Nintendo DS.png", "Nintendo Entertainment System.png", "Nintendo Famicom 01.png", "Nintendo Famicom Disk System 01.png", "Nintendo Game & Watch.png", "Nintendo Game Boy Advance 01.png", "Nintendo Game Boy Color.png", "Nintendo Game Boy.png", "Nintendo GameCube 01.png", "Nintendo Playchoice-10.png", "Nintendo Playchoice.png", "Nintendo Pokemon Mini.png", "Nintendo Stellaview.png", "Nintendo Sufami Turbo.png", "Nintendo Super Gameboy 2.png", "Nintendo Super Gameboy.png", "Nintendo Super System 01.png", "Nintendo Switch 01.png", "Nintendo Virtual Boy.png", "Nintendo Virtual Console.png", "Nintendo Wii U.png", "Nintendo Wii.png", "Nintendo Wiiware.png", "Nokia N-Gage.png", "OUYA.png", "OpenBOR.png", "Oric Atmos.png", "Othello Multivision.png", "PC Engine CD-Rom System 01.png", "PC Engine.png", "PC Games.png", "PSiKYO.png", "Philips CD-i.png", "Philips VG 5000.png", "Philips Videopac+.png", "Pinball Arcade.png", "Pinball FX 2.png", "PolyGame Master 01.png", "PolyGame Master.png", "PopCap.png", "Ports.png", "RCA Studio II.png", "Radio-86RK Mikrosha.png", "SNK Neo Geo AES 02.png", "SNK Neo Geo Pocket Color.png", "SNK Neo Geo Pocket.png", "SORD M5.png", "Sam Coup.png", "Sammy Atomiswave 02.png", "ScummVM.png", "Sega 32X.png", "Sega CD.png", "Sega Dreamcast Indies.png", "Sega Dreamcast VMU.png", "Sega Dreamcast.png", "Sega Game Gear 02.png", "Sega Game Gear.png", "Sega Genesis.png", "Sega Hikaru.png", "Sega Mark II.png", "Sega Mark III.png", "Sega Master System.png", "Sega Mega CD.png", "Sega Mega Drive.png", "Sega Model 1.png", "Sega Model 2.png", "Sega Model 3.png", "Sega Naomi 2 GD Rom System.png", "Sega Naomi 2.png", "Sega Naomi GD Rom System.png", "Sega Naomi.png", "Sega Nomad.png", "Sega Pico 01.png", "Sega SC-3000.png", "Sega SG-1000 II.png", "Sega SG-1000.png", "Sega ST-V.png", "Sega Saturn 01.png", "Sega System 1.png", "Sega System 16.png", "Sega System 18.png", "Sega System 24.png", "Sega System 32.png", "Sega Triforce.png", "Sega X Board.png", "Sega Y Board.png", "Sharp MZ-2500.png", "Sharp X1.png", "Sharp X68000.png", "Sinclair ZX Spectrum.png", "Sinclair ZX-81.png", "Sony PSP.png", "Sony Playstation 03.png", "Sony Playstation 2.png", "Sony Playstation 3.png", "Sony Playstation 4.png", "Sony Playstation Vita.png", "Sony PocketStation.png", "Spectravideo.png", "Spotify.png", "Steam.png", "Super Famicom 02.png", "Super Grafx.png", "Super Nintendo Entertainment System 02.png", "Swan Crystal.png", "Taito Type X.png", "Taito Type X2.png", "Taito Type X3.png", "Taito Type X7.png", "Taito Type XZero.png", "Tamagotchi 02.png", "Tamagotchi.png", "Tandy TRS-80.png", "Tapwave Zodiac.png", "Technos.png", "Telegames Personal Arcade.png", "Texas Instruments TI 99-4A.png", "Tiger Game Com.png", "Tomy Tutor.png", "Touhou 01.png", "Touhou Project.png", "Touhou.png", "Turbografx-16 01.png", "Turbografx-16.png", "Turbografx-CD.png", "Vector-06C.png", "View-Master Interactive Vision 1200.png", "Visual Pinball.png", "Vtech CreatiVision 01.png", "Vtech CreatiVision 02.png", "Vtech CreatiVision.png", "Vtech Socrates 01.png", "Vtech Socrates.png", "Watara Supervision.png", "Windows 01.png", "Windows.png", "WoW Action Max.png", "WonderSwan 01.png", "WonderSwan Color 01.png", "XaviXPORT.png", "ZiNc 01.png", "ZiNc 02.png", "ZiNc.png", "iOS.png"];

const MANUAL: Record<string, string> = {
  nes: 'Nintendo Entertainment System.png',
  fds: 'Nintendo Famicom Disk System 01.png',
  snes: 'Super Nintendo Entertainment System 02.png',
  'snes-msu1': 'Super Nintendo Entertainment System 02.png',
  sfc: 'Super Famicom 02.png',
  sufami: 'Nintendo Sufami Turbo.png',
  satellaview: 'Nintendo Stellaview.png',
  n64: 'Nintendo 64 01.png',
  n64dd: 'Nintendo 64DD 01.png',
  gamecube: 'Nintendo GameCube 01.png',
  gc: 'Nintendo GameCube 01.png',
  wii: 'Nintendo Wii.png',
  wiiu: 'Nintendo Wii U.png',
  switch: 'Nintendo Switch 01.png',
  gb: 'Nintendo Game Boy.png',
  gbc: 'Nintendo Game Boy Color.png',
  gba: 'Nintendo Game Boy Advance 01.png',
  nds: 'Nintendo DS.png',
  '3ds': 'Nintendo 3DS.png',
  virtualboy: 'Nintendo Virtual Boy.png',
  pokemini: 'Nintendo Pokemon Mini.png',
  gameandwatch: 'Nintendo Game & Watch.png',
  mastersystem: 'Sega Master System.png',
  megadrive: 'Sega Genesis.png',
  genesis: 'Sega Genesis.png',
  'megadrive-msu': 'Sega Genesis.png',
  'sg-1000': 'Sega SG-1000.png',
  gamegear: 'Sega Game Gear.png',
  sega32x: 'Sega 32X.png',
  segacd: 'Sega CD.png',
  saturn: 'Sega Saturn 01.png',
  dreamcast: 'Sega Dreamcast.png',
  pico: 'Sega Pico 01.png',
  stv: 'Sega ST-V.png',
  psx: 'Sony Playstation 03.png',
  ps1: 'Sony Playstation 03.png',
  ps2: 'Sony Playstation 2.png',
  ps3: 'Sony Playstation 3.png',
  psp: 'Sony PSP.png',
  psvita: 'Sony Playstation Vita.png',
  atari2600: 'Atari 2600.png',
  atari5200: 'Atari 5200.png',
  atari7800: 'Atari 7800.png',
  atari800: 'Atari 400 800 XL XE.png',
  atarist: 'Atari ST.png',
  atarilynx: 'Atari Lynx 01.png',
  atarijaguar: 'Atari Jaguar.png',
  atarijaguarcd: 'Atari Jaguar CD.png',
  pcengine: 'PC Engine.png',
  pcenginecd: 'PC Engine CD-Rom System 01.png',
  supergrafx: 'Super Grafx.png',
  pcfx: 'NEC PC-Fx.png',
  pc88: 'NEC PC-8801.png',
  pc98: 'NEC PC-9801.png',
  neogeo: 'SNK Neo Geo AES 02.png',
  neogeopocket: 'SNK Neo Geo Pocket.png',
  neogeopocketcolor: 'SNK Neo Geo Pocket Color.png',
  msx: 'Microsoft MSX.png',
  msx1: 'Microsoft MSX.png',
  msx2: 'Microsoft MSX2.png',
  xbox: 'Microsoft Xbox.png',
  xbox360: 'Microsoft Xbox 360.png',
  dos: 'MS-DOS.png',
  windows: 'Windows.png',
  scummvm: 'ScummVM.png',
  apple2: 'Apple II.png',
  apple2gs: 'Apple IIGS.png',
  macintosh: 'Macintoch.png',
  x68000: 'Sharp X68000.png',
  fm7: 'Fujitsu FM-7.png',
  x1: 'Sharp X1.png',
  c64: 'Commodore 64.png',
  c128: 'Commodore 128.png',
  amiga: 'Amiga.png',
  amigacd32: 'Amiga CD32.png',
  zxspectrum: 'Sinclair ZX Spectrum.png',
  zx81: 'Sinclair ZX-81.png',
  amstradcpc: 'Amstrad CPC 03.png',
  acpc: 'Amstrad CPC 03.png',
  gx4000: 'Amstrad GX4000 01.png',
  bbc: 'BBC Microcomputer System.png',
  archimedes: 'Acorn Archimedes.png',
  'acorn-archimedes': 'Acorn Archimedes.png',
  electron: 'Acorn Electron 01.png',
  'acorn-electron': 'Acorn Electron 01.png',
  colecovision: 'Colecovision.png',
  intellivision: 'Intellivision 01.png',
  vectrex: 'GCE Vectrex.png',
  odyssey2: 'Magnavox Odyssey.png',
  wonderswan: 'WonderSwan 01.png',
  wonderswancolor: 'WonderSwan Color 01.png',
  arcade: 'Arcade.png',
  mame: 'MAME.png',
  '3do': '3DO Interactive Multiplayer.png',
  android: 'Android 01.png',
};

function norm(s: string): string {
  return (s || '').toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, ' ').trim();
}
function tokens(s: string): string[] { return norm(s).split(/\s+/).filter(Boolean); }
function scoreMatch(platform: any, iconName: string): number {
  const iconNorm = norm(iconName.replace(/\.png$/i, '').replace(/\s+\d+$/, ''));
  const iconTokens = new Set(tokens(iconNorm));
  const candidates = [platform?.name, platform?.slug, platform?.fs_slug, platform?.batocera_folder].filter(Boolean);
  let best = 0;
  for (const c of candidates) {
    const cNorm = norm(String(c));
    const cTokens = tokens(cNorm);
    if (!cNorm) continue;
    if (cNorm === iconNorm) return 100;
    if (iconNorm.includes(cNorm) || cNorm.includes(iconNorm)) best = Math.max(best, 70 + Math.min(cNorm.length, iconNorm.length) / 2);
    let overlap = 0;
    for (const t of cTokens) { if (iconTokens.has(t)) overlap++; }
    if (cTokens.length > 0 && overlap >= 1) best = Math.max(best, (overlap / Math.max(cTokens.length, 1)) * 50 + overlap * 8);
  }
  return best;
}
const iconByNorm = new Map<string, string>();
for (const icon of ICONS) {
  const n = norm(icon.replace(/\.png$/i, ''));
  if (!iconByNorm.has(n)) iconByNorm.set(n, icon);
  const n2 = norm(icon.replace(/\.png$/i, '').replace(/\s+\d+$/, ''));
  if (!iconByNorm.has(n2)) iconByNorm.set(n2, icon);
}
export function platformIconUrl(platform: any): string | undefined {
  const candidates = [platform?.slug, platform?.fs_slug, platform?.batocera_folder, platform?.name]
    .filter(Boolean).map((x: string) => String(x).toLowerCase().trim());
  for (const c of candidates) {
    if (MANUAL[c]) return `/icons/${encodeURIComponent(MANUAL[c])}`;
    const c2 = c.replace(/[^a-z0-9]/g, '');
    for (const [k, v] of Object.entries(MANUAL)) {
      if (k.replace(/[^a-z0-9]/g, '') === c2) return `/icons/${encodeURIComponent(v)}`;
    }
  }
  for (const c of [platform?.name, platform?.slug, platform?.fs_slug]) {
    if (!c) continue;
    const n = norm(String(c));
    if (iconByNorm.has(n)) return `/icons/${encodeURIComponent(iconByNorm.get(n)!)}`;
  }
  let bestIcon: string | undefined;
  let bestScore = 0;
  for (const icon of ICONS) {
    const s = scoreMatch(platform, icon);
    if (s > bestScore) { bestScore = s; bestIcon = icon; }
  }
  if (bestIcon && bestScore >= 30) return `/icons/${encodeURIComponent(bestIcon)}`;
  return undefined;
}
