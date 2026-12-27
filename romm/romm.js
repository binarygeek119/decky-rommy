async function loadConfig() {
  const grid = document.getElementById('grid');
  const status = document.getElementById('status');
  try {
    const res = await fetch('./config.json', { cache: 'no-store' });
    const data = await res.json();
    const url = (data.url || '').trim();
    const name = (data.name || 'RomM').trim();

    if (!url) {
      status.textContent = 'Not configured';
      grid.innerHTML = '<div class="empty">No RomM server configured. Set the RomM URL in the plugin settings, or set the ROMM_URL environment variable for the server.</div>';
      return;
    }

    status.textContent = 'Configured';
    grid.innerHTML = '';

    let favicon = '';
    try { favicon = 'https://www.google.com/s2/favicons?domain=' + encodeURIComponent(new URL(url).hostname) + '&sz=64'; } catch {}

    const a = document.createElement('a');
    a.className = 'card card-feature';
    a.href = url;
    a.dataset.url = url;
    a.innerHTML = `
      <div class="thumb">
        <img class="icon" src="${favicon}" alt="" onerror="this.style.display='none'">
        <div class="thumb-label"></div>
      </div>
      <div class="info">
        <div class="title"></div>
        <div class="url"></div>
        <div class="hint">Open your RomM library</div>
      </div>`;
    a.querySelector('.title').textContent = name;
    a.querySelector('.url').textContent = url;
    a.querySelector('.thumb-label').textContent = name;
    grid.appendChild(a);

    // Also show a plain "Open in browser" secondary card.
    const b = document.createElement('a');
    b.className = 'card';
    b.href = url;
    b.dataset.url = url;
    b.innerHTML = `
      <div class="thumb thumb-alt">
        <div class="thumb-action">Open</div>
      </div>
      <div class="info">
        <div class="title">Open RomM</div>
        <div class="url"></div>
      </div>`;
    b.querySelector('.url').textContent = url;
    grid.appendChild(b);
  } catch (e) {
    status.textContent = 'Error';
    grid.innerHTML = '<div class="empty">Failed to load RomM configuration.</div>';
  }
}

function pollGamepad() {
  const pads = navigator.getGamepads ? navigator.getGamepads() : [];
  for (const gp of pads) {
    if (!gp) continue;
    if (gp.buttons?.[6]?.pressed) window.scrollBy({ top: -20, behavior: 'auto' }); // L2
    if (gp.buttons?.[7]?.pressed) window.scrollBy({ top: 20, behavior: 'auto' });  // R2
    if (gp.buttons?.[4]?.pressed) window.scrollBy({ top: -20, behavior: 'auto' }); // L1
    if (gp.buttons?.[5]?.pressed) window.scrollBy({ top: 20, behavior: 'auto' });  // R1
  }
  requestAnimationFrame(pollGamepad);
}

window.addEventListener('keydown', (e) => {
  if (e.key === 'PageUp') { e.preventDefault(); window.scrollBy({ top: -300, behavior: 'smooth' }); }
  if (e.key === 'PageDown') { e.preventDefault(); window.scrollBy({ top: 300, behavior: 'smooth' }); }
});

loadConfig();
requestAnimationFrame(pollGamepad);
