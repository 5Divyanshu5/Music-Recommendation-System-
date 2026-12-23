// elements
const startBtn = document.getElementById('start-btn');
const welcomePage = document.getElementById('welcome-page');
const searchPage = document.getElementById('search-page');
const searchBar = document.getElementById('search-bar');
const resultsDiv = document.getElementById('results');
const spinnerTemplate = document.getElementById('spinner-template');
const suggestionsEl = document.getElementById('suggestions');

// ===== Page transition with effects =====
startBtn.addEventListener('click', () => {
  // add exit animation to welcome
  welcomePage.classList.add('slide-out-up');
  // after animation, hide welcome and show search with enter animation
  setTimeout(() => {
    welcomePage.classList.add('hidden');
    welcomePage.classList.remove('slide-out-up');
    searchPage.classList.remove('hidden');
    // add slide-in animation
    searchPage.classList.add('slide-in-up');
    // remove slide-in after it finishes so further animations work cleanly
    setTimeout(() => searchPage.classList.remove('slide-in-up'), 700);
  }, 620);
});

// ===== Search handling =====
searchBar.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') handleSearch();
});

// ===== Autocomplete: fetch and filter songs =====
let SONGS_CACHE = [];
let songsLoaded = false;

async function ensureSongsLoaded() {
  if (songsLoaded) return;
  try {
    const res = await fetch('/api/songs');
    const data = await res.json();
    SONGS_CACHE = data.items || [];
    songsLoaded = true;
  } catch (e) {
    console.error('Failed to load songs', e);
  }
}

searchBar.addEventListener('input', async () => {
  const q = (searchBar.value || '').trim().toLowerCase();
  if (!q) { suggestionsEl.classList.add('hidden'); suggestionsEl.innerHTML = ''; return; }
  await ensureSongsLoaded();

  const matches = SONGS_CACHE.filter(s => s.song && s.song.toLowerCase().includes(q)).slice(0, 20);
  if (!matches.length) { suggestionsEl.classList.add('hidden'); suggestionsEl.innerHTML = ''; return; }

  suggestionsEl.innerHTML = matches.map(m => `
    <div class="item" data-song="${escapeHtml(m.song)}">
      <div class="song">${escapeHtml(m.song)}</div>
      <div class="artist">${escapeHtml(m.artist)}</div>
    </div>
  `).join('');
  suggestionsEl.classList.remove('hidden');
});

// Show initial list on focus/click
searchBar.addEventListener('focus', async () => {
  await ensureSongsLoaded();
  const initial = SONGS_CACHE.slice(0, 30);
  suggestionsEl.innerHTML = initial.map(m => `
    <div class="item" data-song="${escapeHtml(m.song)}">
      <div class="song">${escapeHtml(m.song)}</div>
      <div class="artist">${escapeHtml(m.artist)}</div>
    </div>
  `).join('');
  suggestionsEl.classList.remove('hidden');
});

suggestionsEl.addEventListener('click', (e) => {
  const item = e.target.closest('.item');
  if (!item) return;
  const song = item.getAttribute('data-song');
  searchBar.value = song;
  suggestionsEl.classList.add('hidden');
  handleSearch();
});

document.addEventListener('click', (e) => {
  if (!suggestionsEl.contains(e.target) && e.target !== searchBar) {
    suggestionsEl.classList.add('hidden');
  }
});

function handleSearch() {
  const query = (searchBar.value || '').trim();
  if (!query) {
    // subtle shake effect
    searchBar.style.transform = 'translateX(-6px)';
    setTimeout(()=> searchBar.style.transform = '', 120);
    return;
  }
  // hide suggestions and show loading
  suggestionsEl.classList.add('hidden');
  showLoading();
  recommendMusic(query);
}

// Show inline spinner while fetching
function showLoading() {
  resultsDiv.innerHTML = '';
  const spinner = spinnerTemplate.cloneNode(true);
  spinner.id = '';
  spinner.classList.remove('hidden');
  resultsDiv.appendChild(spinner);
}

async function recommendMusic(query) {
  // Clear spinner
  resultsDiv.innerHTML = '';

  try {
    showLoading();
    const url = `/api/recommend?song=${encodeURIComponent(query)}`;
    const res = await fetch(url);
    const data = await res.json();
    resultsDiv.innerHTML = '';
    document.body.classList.add('has-results');

    if (!res.ok) {
      resultsDiv.innerHTML = `<p style="text-align:center;color:rgba(255,255,255,0.75)">${escapeHtml(data.error || 'No results')}</p>`;
      return;
    }

    const base = data.base;
    const recs = data.recommendations || [];
    const all = [
      { song: base.song, artist: base.artist, isBase: true },
      ...recs
    ];

    if (!all.length) {
      resultsDiv.innerHTML = `<p style="text-align:center;color:rgba(255,255,255,0.75)">No recommendations for "${escapeHtml(base.song)}"</p>`;
      return;
    }

    all.forEach(async (t, i) => {
      const card = document.createElement('div');
      card.className = 'music-card enter';
      card.style.animation = `fadeUp .35s ease forwards`;
      card.style.animationDelay = `${i * 70}ms`;
      const yt = `https://www.youtube.com/results?search_query=${encodeURIComponent(`${t.song} ${t.artist}`)}`;
      let img = 'https://via.placeholder.com/300x300?text=Album';
      try {
        const artRes = await fetch(`/api/artwork?song=${encodeURIComponent(t.song)}&artist=${encodeURIComponent(t.artist)}`);
        const artData = await artRes.json();
        if (artData && artData.image) img = artData.image;
      } catch (_) {}

      card.innerHTML = `
        <a href="${yt}" target="_blank" rel="noopener" style="color:inherit;text-decoration:none;display:block">
          <img class="album-art" src="${img}" alt="">
          <h4>${escapeHtml(t.song)}</h4>
          <p>${escapeHtml(t.artist)}</p>
          ${t.isBase ? '<span class="badge">You searched</span>' : ''}
        </a>
      `;
      resultsDiv.appendChild(card);
    });

    // Smooth scroll keeping the question/header visible
    const searchCard = document.querySelector('.search-card');
    if (searchCard) {
      const y = searchCard.getBoundingClientRect().top + window.pageYOffset - 90; // keep header visible
      setTimeout(() => window.scrollTo({ top: y, behavior: 'smooth' }), 50);
    }

    // prompt bar removed

  } catch (err) {
    console.error(err);
    resultsDiv.innerHTML = `<p style="text-align:center;color:rgba(255,255,255,0.75)">Network error — try again</p>`;
  }
}

// removed prompt actions

function populateDemoResults(query) {
  const demo = [
    {name:`${query} — Remix`, artist:'Artist A', img:'https://i.scdn.co/image/ab67616d0000b273e3b9d2ef13b99e3f3f3bce69'},
    {name:`${query} — Acoustic`, artist:'Artist B', img:'https://i.scdn.co/image/ab67616d0000b2733e04a1b68e3e4a6dc6b6b7c4'},
    {name:`${query} — Cover`, artist:'Artist C', img:'https://i.scdn.co/image/ab67616d0000b2734d385eeef08b4efdbb9b1a97'},
    {name:`${query} — Live`, artist:'Artist D', img:'https://via.placeholder.com/300x300?text=Live'},
  ];
  resultsDiv.innerHTML = '';
  demo.forEach(d => {
    const card = document.createElement('div');
    card.className = 'music-card';
    card.innerHTML = `
      <img class="album-art" src="${d.img}" alt="">
      <h4>${escapeHtml(d.name)}</h4>
      <p>${escapeHtml(d.artist)}</p>
    `;
    resultsDiv.appendChild(card);
  });
}

/* small HTML escape helper */
function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, (c)=>({
    '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
  })[c]);
}
