// ====================== Config ======================
const API_BASE = window.location.origin; // backend на том же домене или поменяй
const ADMIN_ID = 8272019704;

// ====================== Telegram ======================
const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
  tg.setHeaderColor('#0c0e1a');
  tg.setBackgroundColor('#0c0e1a');
  // Haptic
  window.haptic = (type = 'light') => {
    try { tg.HapticFeedback.impactOccurred(type); } catch(e) {}
  };
} else {
  window.haptic = () => {};
}

// ====================== State ======================
let state = {
  user: null,
  cases: [],
  uniqueGifts: [],
  regularGifts: [],
  rarities: {},
  inventory: [],
  currentCase: null,
  isSpinning: false,
  tonConnectUI: null,
  caseOpenCount: 1,
  caseTurbo: false,
  caseStripIndex: 0,
};

// ====================== Utils ======================
function toast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast show' + (isError ? ' error' : '');
  setTimeout(() => el.classList.remove('show'), 2800);
}

function getInitData() {
  return tg?.initData || '';
}

async function api(path, body = {}) {
  let res;
  try {
    res = await fetch(`${API_BASE}/api${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...body, initData: getInitData() }),
    });
  } catch (error) {
    throw new Error('Нет соединения с сервером. Проверь интернет и попробуй ещё раз.');
  }
  const raw = await res.text();
  let data = {};
  try { data = raw ? JSON.parse(raw) : {}; }
  catch (_) { throw new Error('Сервер вернул некорректный ответ. Попробуй обновить приложение.'); }
  if (!res.ok) throw new Error(data.detail || data.message || `Ошибка сервера (${res.status})`);
  return data;
}

// ====================== Init ======================
async function init() {
  // Authenticate first. Never fabricate a demo user, balance, or admin session.
  try {
    const userData = await api('/user');
    state.user = userData;
    updateBalanceUI(userData.balance);
    if (userData.is_admin) document.getElementById('adminTab').style.display = 'flex';
    updateProfileBonusUI();
    if (document.getElementById('settingsUserId')) {
      document.getElementById('settingsUserId').textContent = userData.user_id || '—';
    }
  } catch (error) {
    console.error('TonGift authentication failed:', error);
    updateBalanceUI(0);
    const grid = document.getElementById('casesGrid');
    if (grid) grid.innerHTML = '<div class="empty-state">Открой TonGift внутри Telegram, чтобы войти в аккаунт.</div>';
    toast(error.message || 'Не удалось войти в TonGift', true);
    return;
  }

  // Catalog failure should not erase a successfully authenticated session.
  try {
    const response = await fetch(`${API_BASE}/api/cases`);
    if (!response.ok) throw new Error(`Каталог временно недоступен (${response.status})`);
    const casesData = await response.json();
    state.cases = Array.isArray(casesData.cases) ? casesData.cases : [];
    state.uniqueGifts = casesData.unique_gifts || [];
    state.regularGifts = casesData.regular_gifts || [];
    state.rarities = casesData.rarities || {};
    renderCases();
    if (!state.cases.length) {
      document.getElementById('casesGrid').innerHTML = '<div class="empty-state">Пока нет доступных кейсов.</div>';
    }
  } catch (error) {
    console.error('TonGift catalog failed:', error);
    document.getElementById('casesGrid').innerHTML = '<div class="empty-state">Не удалось загрузить каталог. Попробуй обновить приложение позже.</div>';
    toast(error.message || 'Ошибка каталога', true);
  }

  loadLive();
  if (!window.__tonGiftLiveTimer) window.__tonGiftLiveTimer = setInterval(() => {
    if (document.visibilityState === 'visible') loadLive();
  }, 30000);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') loadLive();
  });
  await loadInventory();
}
function updateBalanceUI(bal) {
  document.getElementById('balanceValue').textContent = Number(bal || 0).toFixed(2);
}

// ====================== Navigation ======================
document.querySelectorAll('.nav-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    haptic('light');
    if (state.isSpinning) {
      toast('Дождись завершения открытия кейса');
      return;
    }
    if (btn.dataset.tab !== 'cases' && document.getElementById('caseModal')?.classList.contains('open')) {
      resetCaseModal();
    }
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    
    if (btn.dataset.tab === 'inventory') loadInventory();
    if (btn.dataset.tab === 'admin') loadAdmin();
    if (btn.dataset.tab === 'tasks') loadTasks();
    if (btn.dataset.tab === 'upgrade') {
      document.getElementById('gamesLobby')?.removeAttribute('hidden');
      document.getElementById('upgradePlayScreen')?.setAttribute('hidden', '');
      startGameCardSpin();
    }
    if (btn.dataset.tab === 'cases') { loadDailyStatus(); loadLive(); }
    if (btn.dataset.tab === 'profile') { loadProfile(); updateProfileBonusUI(); }
  });
});


// ====================== Games lobby ======================
let gameCardSpinTimer = null;
function startGameCardSpin() {
  const ring = document.querySelector('.feature-orbit');
  if (ring) ring.classList.add('is-spinning');
}
document.getElementById('openUpgradeGame')?.addEventListener('click', () => {
  haptic('medium');
  document.getElementById('gamesLobby')?.setAttribute('hidden', '');
  document.getElementById('upgradePlayScreen')?.removeAttribute('hidden');
  loadUpgrade();
});
document.getElementById('upgradeBackBtn')?.addEventListener('click', () => {
  if (upgradeState.isSpinning) return toast('Дождись завершения апгрейда');
  document.getElementById('upgradePlayScreen')?.setAttribute('hidden', '');
  document.getElementById('gamesLobby')?.removeAttribute('hidden');
  startGameCardSpin();
});

// ====================== Cases ======================
function renderCases() {
  const grid = document.getElementById('casesGrid');
  const featured = document.getElementById('featuredCase');
  const first = state.cases[0];
  if (featured && first) {
    const preview = (first.items || []).slice(0, 5);
    const price = Number(first.price || 0);
    featured.innerHTML = `
      <section class="featured-case-card" data-featured-case="${escapeUpgradeText(first.id)}">
        <div class="featured-case-head">
          <div class="featured-case-icon">${caseIconSvg(first.name, first.image)}</div>
          <div class="featured-case-title-wrap"><span class="featured-case-kicker">TON GIFT • CASES</span><h2>${escapeUpgradeText(first.name)}</h2><p>${escapeUpgradeText(first.description || 'Открой и получи подарок')}</p></div>
          <span class="featured-case-count">${(first.items || []).length} <small>призов</small></span>
        </div>
        <div class="featured-case-roulette">
          <span class="featured-case-pointer">⌄</span>
          <div class="featured-case-items">${preview.map((item, index) => `<div class="featured-case-item ${index === 2 ? 'featured-selected' : ''}"><span>${casePrizeArt(item, 'featured-prize-image')}</span></div>`).join('')}</div>
          <span class="featured-case-pointer bottom">⌃</span>
        </div>
        <button type="button" class="featured-case-open" data-open-featured="${escapeUpgradeText(first.id)}">Открыть · ${price === 0 ? 'БЕСПЛАТНО' : price.toFixed(2) + ' GRAM'}</button>
      </section>
      <div class="featured-prizes-title">Что может выпасть</div>
      <div class="featured-prizes-grid">${(first.items || []).map(item => {
        const rarity = state.rarities[item.rarity] || {};
        const itemName = escapeUpgradeText(item.name || 'Подарок');
        const cost = item.kind === 'balance' ? 'На баланс' : (Number(item.price_stars || 0) > 0 ? (Number(item.price_stars) / 33).toFixed(2) + ' GRAM' : '');
        return `<article class="featured-prize-card"><div class="featured-prize-art">${casePrizeArt(item, 'featured-prize-image')}</div><strong>${itemName}</strong>${cost ? `<span>${cost}</span>` : ''}<i style="background:${rarity.color || '#7888ff'}"></i></article>`;
      }).join('')}</div>`;
    featured.querySelector('[data-open-featured]')?.addEventListener('click', () => { haptic('medium'); openCaseModal(first.id); });
  } else if (featured) featured.innerHTML = '';
  const rest = state.cases.slice(1);
  grid.innerHTML = rest.map(c => `
    <div class="case-card" data-id="${escapeUpgradeText(c.id)}" role="button" tabindex="0">
      <div class="case-emoji case-icon-art" aria-hidden="true">${caseIconSvg(c.name, c.image)}</div>
      <div class="case-name">${escapeUpgradeText(c.name)}</div>
      <div class="case-desc">${escapeUpgradeText(c.description || '')}</div>
      <div class="case-card-meta">${(c.items || []).length} призов</div>
      <div class="case-price">${Number(c.price || 0).toFixed(2)} GRAM</div>
    </div>
  `).join('');
  grid.querySelectorAll('.case-card').forEach(card => {
    const activate = () => { haptic('medium'); openCaseModal(card.dataset.id); };
    card.addEventListener('click', activate);
    card.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); activate(); }
    });
  });
}

function caseIconSvg(name, fallback = '') {
  const value = String(name || '').toLowerCase();
  let art = '<path d="M12 3 21 8v8l-9 5-9-5V8l9-5Z"/><path d="m3 8 9 5 9-5M12 13v8M8 5l9 5"/>';
  if (/heart|серд|люб/.test(value)) art = '<path d="M20.8 8.8c0 5-8.8 11-8.8 11s-8.8-6-8.8-11A4.8 4.8 0 0 1 12 6a4.8 4.8 0 0 1 8.8 2.8Z"/>';
  else if (/rose|роз|цвет|flower|букет/.test(value)) art = '<path d="M12 20v-8m0 2c-5 0-7-3-7-6 4 0 7 2 7 6Zm0-3c0-4 3-7 7-7 0 4-2 7-7 7Zm0-2c-4-1-5-4-4-7 4 1 6 3 4 7Z"/>';
  else if (/diamond|брилл|алмаз/.test(value)) art = '<path d="m3 8 4-5h10l4 5-9 13L3 8Z"/><path d="M3 8h18M7 3l5 18 5-18M7 3l-4 5m14-5 4 5"/>';
  else if (/ring|кольц/.test(value)) art = '<circle cx="12" cy="14" r="7"/><path d="m9 6 3-3 3 3-3 3-3-3Z"/>';
  else if (/cake|торт/.test(value)) art = '<path d="M4 12h16v8H4zM4 12c0-2 2-3 4-2 2-2 6-2 8 0 2-1 4 0 4 2M8 4v3m4-4v4m4-3v3"/>';
  else if (/trophy|куб|champ|побед/.test(value)) art = '<path d="M7 4h10v5a5 5 0 0 1-10 0V4ZM7 6H4v2a4 4 0 0 0 4 4m9-6h3v2a4 4 0 0 1-4 4m-4 1v4m-4 3h8"/>';
  else if (/bear|мишка|teddy/.test(value)) art = '<circle cx="7" cy="6" r="3"/><circle cx="17" cy="6" r="3"/><circle cx="12" cy="12" r="8"/><circle cx="9" cy="11" r="1"/><circle cx="15" cy="11" r="1"/><path d="M10 15q2 2 4 0"/>';
  else if (/snow|снег|зим|ice/.test(value)) art = '<path d="M12 2v20M4 7l16 10M20 7 4 17M8 4l4 3 4-3M8 20l4-3 4 3"/>';
  return '<svg viewBox="0 0 24 24" class="case-vector-icon" aria-hidden="true" focusable="false"><defs><linearGradient id="caseIconGradient" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#70d7ff"/><stop offset="1" stop-color="#8374ff"/></linearGradient></defs><g fill="url(#caseIconGradient)" fill-opacity=".2" stroke="url(#caseIconGradient)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+art+'</g></svg>';
}

function uniqueGiftImageMarkup(gift, className = 'unique-gift-image') {
  if (!gift) return '';
  const inventoryItemId = String(gift.item_id || '');
  const rawId = inventoryItemId.startsWith('market:') ? inventoryItemId : String(gift.id || gift.item_id || '');
  const giftName = String(gift.name || gift.item_name || '').trim();
  const giftEmojiKey = giftName.split(/\s+/)[0].replace(/[\uFE0E\uFE0F]/g, '');
  const normalizeGiftEmoji = value => String(value || '').trim().split(/\s+/)[0].replace(/[\uFE0E\uFE0F]/g, '');
  const catalogGift = [...(state.regularGifts || []), ...(state.uniqueGifts || [])].find(candidate => {
    const candidateName = String(candidate.name || '').trim();
    return String(candidate.id || '') === rawId ||
      String(candidate.slug || '') === rawId.replace(/^market:/, '') ||
      candidateName === giftName ||
      (giftEmojiKey && normalizeGiftEmoji(candidateName) === giftEmojiKey);
  });
  const slug = String(gift.slug || catalogGift?.slug ||
    (rawId.startsWith('market:') ? rawId.slice(7) : '')).toLowerCase();
  const imageUrl = gift.image_url || catalogGift?.image_url;
  if (imageUrl) {
    const src = imageUrl.startsWith('http') ? imageUrl : API_BASE + imageUrl;
    return '<img class="' + className + '" src="' + src + '" alt="' +
      giftName.replace(/[&<>"']/g, '') +
      '" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">';
  }
  if (!slug || !/^[a-z0-9-]+$/.test(slug)) return '';
  const url = 'https://fragment.com/file/gifts/' + slug + '/thumb.webp';
  return '<img class="' + className + '" src="' + url + '" alt="' +
    (giftName || 'Уникальный подарок').replace(/[&<>"']/g, '') +
    '" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">';
}
function gramImageMarkup(className = 'gram-prize-image') {
  return '<img class="' + className + '" src="/ton-symbol.svg?v=1" alt="TON / GRAM" loading="eager" decoding="async">';
}
function casePrizeArt(item, className = 'case-unique-image') {
  if (item?.kind === 'balance' || String(item?.id || '').startsWith('gram_')) return gramImageMarkup('gram-prize-image ' + className);
  return uniqueGiftImageMarkup(item, className) || giftEmoji(item?.name);
}
function giftEmoji(name) {
  return caseIconSvg(name);
}

function renderCaseStrip() {
  const c = state.currentCase;
  const strip = document.getElementById('caseStripItems');
  if (!c || !strip) return;
  const items = c.items || [];
  if (!items.length) { strip.innerHTML = ''; return; }
  const center = ((state.caseStripIndex % items.length) + items.length) % items.length;
  strip.innerHTML = [-2,-1,0,1,2].map(offset => {
    const idx = (center + offset + items.length) % items.length;
    const item = items[idx];
    return `<button class="case-strip-item ${offset === 0 ? 'is-selected' : ''}" data-index="${idx}" aria-label="${String(item.name || 'Предмет').replace(/"/g,'&quot;')}">
      <span>${casePrizeArt(item, "case-unique-image")}</span>
    </button>`;
  }).join('');
  strip.querySelectorAll('.case-strip-item').forEach(button => button.addEventListener('click', () => {
    state.caseStripIndex = Number(button.dataset.index);
    renderCaseStrip();
  }));
}

function openCaseModal(caseId) {
  const c = state.cases.find(x => x.id === caseId);
  if (!c) return;
  state.currentCase = c;
  state.caseStripIndex = 0;
  const featuredCase = state.cases[0];
  document.getElementById('caseModal')?.classList.toggle('rubup-inspired-case', !!featuredCase && featuredCase.id === c.id);
  renderCaseStrip();

  document.getElementById('modalCaseEmoji').innerHTML = caseIconSvg(c.name, c.image);
  document.getElementById('modalCaseName').textContent = c.name;
  document.getElementById('modalCaseDesc').textContent = c.description || '';
  const prizesEl = document.getElementById('casePrizes');
  if (prizesEl) {
    const poolWeight = (c.items || []).reduce((sum, item) =>
      sum + Number(state.rarities[item.rarity]?.weight || 1), 0);
    const sortedItems = [...(c.items || [])].sort((a, b) =>
      Number(state.rarities[b.rarity]?.weight || 1) - Number(state.rarities[a.rarity]?.weight || 1)
    );
    prizesEl.innerHTML = sortedItems.map(item => {
      const weight = Number(state.rarities[item.rarity]?.weight || 1);
      const chance = poolWeight ? weight / poolWeight * 100 : 0;
      const rarity = state.rarities[item.rarity] || {};
      const safeName = String(item.name || 'Подарок').replace(/[&<>"]/g, ch =>
        ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));
      const priceStars = Number(item.price_stars || 0);
      const priceText = item.kind === 'balance'
        ? '<span class="case-prize-price">Сразу на баланс</span>'
        : (priceStars > 0 ? `<span class="case-prize-price">${(priceStars / 33).toFixed(2)} GRAM</span>` : '');
      return `<div class="case-prize-tile" title="${safeName}">
        <span class="case-prize-chance">${chance.toFixed(2)}%</span>
        <span class="case-prize-art">${casePrizeArt(item, "case-unique-image")}</span>
        <span class="case-prize-name">${safeName}</span>
        ${priceText}
        <span class="case-prize-rarity" style="background:${rarity.color || '#87976a'}"></span>
      </div>`;
    }).join('');
  }
  document.querySelector('.case-prizes-wrap').style.display = 'block';
  document.getElementById('rouletteContainer').style.display = 'none';
  document.getElementById('resultCard').style.display = 'none';
  document.querySelector('.case-actions').style.display = 'flex';
  document.querySelector('.case-controls').style.display = 'flex';
  document.getElementById('openCaseBtn').disabled = false;
  document.getElementById('openCaseBtn').style.display = 'block';
  document.getElementById('openAgainBtn').style.display = 'none';
  document.getElementById('doneCaseBtn').style.display = 'none';
  document.getElementById('openCaseBtn').textContent = `Открыть за ${c.price * state.caseOpenCount} GRAM`;
  document.getElementById('openCaseBtn').style.display = 'block';
  document.getElementById('openAgainBtn').style.display = 'none';
  document.getElementById('doneCaseBtn').style.display = 'none';
  document.getElementById('openCaseBtn').disabled = false;
  document.getElementById('closeModal').textContent = '← Назад';
  document.getElementById('caseModal').classList.add('open');
}

document.getElementById('caseMultipliers').querySelectorAll('[data-count]').forEach(button => {
  button.addEventListener('click', () => {
    state.caseOpenCount = Number(button.dataset.count);
    document.querySelectorAll('.case-multiplier').forEach(el => el.classList.toggle('active', el === button));
    if (state.currentCase) document.getElementById('openCaseBtn').textContent =
      `Открыть за ${state.currentCase.price * state.caseOpenCount} GRAM`;
  });
});
document.getElementById('caseTurboBtn').addEventListener('click', () => {
  state.caseTurbo = !state.caseTurbo;
  const button = document.getElementById('caseTurboBtn');
  button.classList.toggle('active', state.caseTurbo);
  button.setAttribute('aria-pressed', String(state.caseTurbo));
});
document.getElementById('caseStripPrev').addEventListener('click', () => {
  if (!state.currentCase?.items?.length) return;
  state.caseStripIndex = (state.caseStripIndex - 1 + state.currentCase.items.length) % state.currentCase.items.length;
  renderCaseStrip();
});
document.getElementById('caseStripNext').addEventListener('click', () => {
  if (!state.currentCase?.items?.length) return;
  state.caseStripIndex = (state.caseStripIndex + 1) % state.currentCase.items.length;
  renderCaseStrip();
});
document.getElementById('caseBattleBtn').addEventListener('click', () => toast('Режим батлов скоро появится'));

function resetCaseModal() {
  if (state.isSpinning) return false;
  document.getElementById('caseModal').classList.remove('open');
  document.querySelector('.case-prizes-wrap').style.display = 'none';
  document.getElementById('rouletteContainer').style.display = 'none';
  document.getElementById('resultCard').style.display = 'none';
  document.querySelector('.case-actions').style.display = 'flex';
  document.querySelector('.case-controls').style.display = 'flex';
  const openBtn = document.getElementById('openCaseBtn');
  openBtn.style.display = 'block';
  openBtn.disabled = false;
  document.getElementById('openAgainBtn').style.display = 'none';
  document.getElementById('doneCaseBtn').style.display = 'none';
  state.currentCase = null;
  return true;
}
document.getElementById('closeModal').addEventListener('click', () => {
  if (!resetCaseModal()) toast('Дождись завершения открытия');
});

document.getElementById('openCaseBtn').addEventListener('click', doOpenCase);
document.getElementById('openAgainBtn').addEventListener('click', () => {
  document.getElementById('rouletteContainer').style.display = 'none';
  document.getElementById('resultCard').style.display = 'none';
  document.getElementById('openAgainBtn').style.display = 'none';
  document.getElementById('openCaseBtn').style.display = 'block';
  doOpenCase();
});

async function doOpenCase() {
  if (state.isSpinning || !state.currentCase) return;
  const btn = document.getElementById('openCaseBtn');
  const actions = document.querySelector('.case-actions');
  const controls = document.querySelector('.case-controls');
  btn.disabled = true;
  state.isSpinning = true;
  haptic('medium');
  try {
    // One atomic request prevents partial ×2…×5 openings if the balance is insufficient.
    const res = await api('/open', { case_id: state.currentCase.id, quantity: state.caseOpenCount });
    const wonItems = Array.isArray(res.items) && res.items.length ? res.items : [res.item];
    state.user = state.user || {};
    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);
    if (Array.isArray(res.inventory)) {
      state.inventory = res.inventory;
      renderInventory();
    } else {
      await loadInventory();
    }
    document.querySelector('.case-prizes-wrap').style.display = 'none';
    actions.style.display = 'none';
    controls.style.display = 'none';
    await playRoulette(wonItems[wonItems.length - 1]);
    await loadInventory();
    showResult(wonItems);
    loadProfile();
  } catch (e) {
    toast(e.message || 'Ошибка открытия', true);
    btn.disabled = false;
    btn.style.display = 'block';
    document.querySelector('.case-prizes-wrap').style.display = 'block';
    actions.style.display = 'flex';
    controls.style.display = 'flex';
    document.getElementById('rouletteContainer').style.display = 'none';
    document.getElementById('resultCard').style.display = 'none';
  } finally {
    state.isSpinning = false;
  }
}

async function playRoulette(wonItem) {
  const container = document.getElementById('rouletteContainer');
  const track = document.getElementById('rouletteTrack');
  const windowEl = document.querySelector('.roulette-window');
  container.style.display = 'block';
  document.getElementById('openCaseBtn').style.display = 'none';

  const allItems = (state.currentCase.items || []).filter(Boolean);
  const fallbackItems = [
    { name: 'Обычный подарок', rarity: 'common' },
    { name: 'Редкий подарок', rarity: 'rare' },
    { name: 'Эпический подарок', rarity: 'epic' },
    { name: 'Легендарный подарок', rarity: 'legendary' },
  ];
  const pool = allItems.length ? allItems : fallbackItems;
  const targetIndex = 54;
  const totalItems = 64;
  const items = [];

  for (let i = 0; i < totalItems; i++) {
    if (i === targetIndex) {
      items.push({ ...wonItem, isWinner: true });
    } else {
      const rnd = pool[Math.floor(Math.random() * pool.length)];
      items.push({ ...rnd, isWinner: false });
    }
  }

  track.innerHTML = items.map(it => {
    const rarity = state.rarities[it.rarity] || {};
    const color = it.color || rarity.color || '#7887ff';
    const art = casePrizeArt(it, 'roulette-gift-image');
    const safeName = escapeUpgradeText(it.name || 'Подарок');
    return `
      <div class="roulette-item${it.isWinner ? ' roulette-winner' : ''}" style="--roulette-rarity:${color}">
        <div class="roulette-art">${art}</div>
        <div class="roulette-item-name">${safeName}</div>
      </div>
    `;
  }).join('');

  track.style.transition = 'none';
  track.style.transform = 'translate3d(0, 0, 0)';
  track.querySelectorAll('.roulette-item').forEach(el => el.classList.remove('selected'));
  void track.offsetWidth;

  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const winnerEl = track.children[targetIndex];
  const windowRect = windowEl.getBoundingClientRect();
  const winnerRect = winnerEl.getBoundingClientRect();
  const offset = winnerRect.left + winnerRect.width / 2
    - (windowRect.left + windowRect.width / 2);

  track.style.transition = `transform ${state.caseTurbo ? 1.25 : 7.2}s cubic-bezier(0.08, 0.78, 0.12, 1)`;
  track.style.transform = `translate3d(-${offset}px, 0, 0)`;
  haptic('heavy');

  await new Promise(resolve => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      track.removeEventListener('transitionend', onEnd);
      clearTimeout(fallback);
      resolve();
    };
    const onEnd = event => {
      if (event.target === track && event.propertyName === 'transform') finish();
    };
    const fallback = setTimeout(finish, state.caseTurbo ? 2100 : 7800);
    track.addEventListener('transitionend', onEnd);
  });

  winnerEl.classList.add('selected');
  haptic('rigid');
}

function showResult(input) {
  const items = Array.isArray(input) ? input : [input];
  const item = items[items.length - 1];
  if (!item) return;
  const card = document.getElementById('resultCard');
  const rarityEl = document.getElementById('resultRarity');
  const nameEl = document.getElementById('resultName');
  const rarityInfo = state.rarities[item.rarity] || { name: item.rarity, color: '#fff' };
  rarityEl.textContent = items.length > 1 ? `Открыто кейсов: ${items.length}` : (rarityInfo.name || item.rarity_name || item.rarity);
  rarityEl.style.color = item.color || rarityInfo.color || '#a8b4ff';
  nameEl.innerHTML = items.map((gift, index) =>
    `<div class="result-item-line"><span>${escapeUpgradeText(gift.name || 'Подарок')}</span>${items.length > 1 ? `<small>#${index + 1}</small>` : ''}</div>`
  ).join('');
  const art = document.getElementById('resultGiftArt');
  art.innerHTML = (casePrizeArt(item, 'result-gift-image')) + (items.length > 1 ? `<span class="result-extra-count">+${items.length - 1}</span>` : '');
  art.setAttribute('aria-label', items.map(g => g.name).join(', '));
  const resultLabel = card.querySelector('.result-label');
  if (resultLabel) resultLabel.textContent = item.kind === 'balance'
    ? 'GRAM зачислены на баланс'
    : (items.length > 1 ? 'Все подарки добавлены в инвентарь' : 'Добавлено в инвентарь');
  card.style.display = 'block';
  document.getElementById('openCaseBtn').style.display = 'none';
  document.getElementById('openAgainBtn').style.display = 'block';
  document.getElementById('doneCaseBtn').style.display = 'block';
  haptic('rigid');
  toast(item.kind === 'balance' ? `Получено ${item.name} на баланс` : (items.length > 1 ? `Открыто ${items.length} кейсов` : 'Подарок добавлен в инвентарь'));
}

document.getElementById('doneCaseBtn').addEventListener('click', resetCaseModal);


// Profile, live activity and global header controls
async function loadProfile() {
  try {
    const data = await api('/profile');
    const u = data.user || {};
    const display = u.first_name || (u.username ? '@' + u.username : 'Пользователь');
    document.getElementById('profileName').textContent = display;
    document.getElementById('profileHandle').textContent = u.username ? '@' + u.username : 'TonGift';
    document.getElementById('profileBalance').textContent = Number(u.balance || 0).toFixed(2) + ' GRAM';
    document.getElementById('profileOpens').textContent = data.opens ?? 0;
    document.getElementById('profileItems').textContent = data.items ?? 0;
    document.getElementById('profileWins').textContent = data.wins === null ? '—' : data.wins;
    const avatar = document.getElementById('profileAvatar');
    if (avatar) {
      if (u.photo_url) avatar.innerHTML = '<img src="' + escapeUpgradeText(u.photo_url) + '" alt="Аватар" referrerpolicy="no-referrer">';
      else avatar.textContent = '👤';
    }
    const history = document.getElementById('profileHistory');
    history.innerHTML = (data.history || []).map(x => {
      const amount = Number(x.amount || 0);
      const amountLabel = (amount > 0 ? '+' : '') + amount.toFixed(2) + ' GRAM';
      const dateLabel = x.created_at ? new Date(String(x.created_at).replace(' ', 'T') + (String(x.created_at).endsWith('Z') ? '' : 'Z')).toLocaleString('ru-RU', {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}) : '';
      return '<div class="history-row"><span>💠 ' + escapeUpgradeText(x.description || 'Операция') + '<small>' + escapeUpgradeText(dateLabel) + '</small></span><strong class="' + (amount > 0 ? 'history-positive' : amount < 0 ? 'history-negative' : '') + '">' + amountLabel + '</strong></div>';
    }).join('') || '<div class="empty-state">История пока пуста</div>';
  } catch(e) { toast(e.message || 'Не удалось загрузить профиль', true); }
}
async function loadLive() {
  try {
    const data = await api('/live');
    const events = data.events || [];
    document.getElementById('liveTrack').innerHTML = events.map(x => '<div class="live-user"><div class="live-user-art">🎁</div><strong>'+escapeUpgradeText(x.first_name || (x.username ? '@'+x.username : 'Игрок'))+'</strong><span>'+escapeUpgradeText(x.item_name || 'Подарок')+'</span></div>').join('') || '<span class="live-empty">Пока нет открытий</span>';
    const online = Number(data.online_count || 0);
    document.getElementById('onlineCount').textContent = online + ' онлайн';
  } catch(e) { console.warn('LIVE unavailable', e); }
}
document.getElementById('profileAvatarBtn')?.addEventListener('click', () => document.querySelector('[data-tab="profile"]')?.click());
document.getElementById('headerBack')?.addEventListener('click', () => {
  if (document.getElementById('caseModal')?.classList.contains('open')) document.getElementById('closeModal')?.click();
  else document.querySelector('[data-tab="cases"]')?.click();
});
document.getElementById('topupBtn')?.addEventListener('click', () => toast('Пополнение подключается после настройки платёжного провайдера'));


// ====================== Inventory ======================
async function loadInventory() {
  const grid = document.getElementById('inventoryGrid');
  try {
    const data = await api('/inventory');
    state.inventory = Array.isArray(data.items) ? data.items : [];
    renderInventory();
    return state.inventory;
  } catch (e) {
    console.error('Inventory load failed:', e);
    if (grid) grid.innerHTML = '<div class="inventory-load-error">Не удалось загрузить инвентарь. Нажми, чтобы повторить.</div><button type="button" class="btn secondary" id="inventoryRetry">Повторить</button>';
    document.getElementById('inventoryRetry')?.addEventListener('click', loadInventory);
    return [];
  }
}

function renderInventory() {
  const grid = document.getElementById('inventoryGrid');
  const count = document.getElementById('invCount');
  const filter = state.inventoryFilter || 'all';
  const allItems = state.inventory || [];
  const visible = allItems.filter(item => {
    const unique = String(item.item_id || '').startsWith('market:');
    if (filter === 'unique') return unique;
    if (filter === 'daily') return item.case_id === 'daily';
    if (filter === 'regular') return !unique && item.case_id !== 'daily';
    return true;
  });
  if (count) count.textContent = String(allItems.length);
  document.querySelectorAll('#inventoryFilters [data-filter]').forEach(button => {
    button.classList.toggle('active', button.dataset.filter === filter);
  });
  if (!visible.length) {
    grid.innerHTML = allItems.length
      ? '<div class="empty-state">В этой категории пока нет подарков.</div>'
      : '<div class="inventory-empty"><div class="inventory-empty-art">🎁</div><strong>Здесь пока пусто</strong><span>Открой кейс — и твои подарки появятся здесь</span><button type="button" class="btn primary" id="inventoryGoCases">Открыть кейсы</button></div>';
    document.getElementById('inventoryGoCases')?.addEventListener('click', () => document.querySelector('[data-tab="cases"]')?.click());
    return;
  }
  grid.innerHTML = visible.map(item => {
    const rarity = state.rarities[item.rarity] || {};
    const stars = Number(item.price_stars || 0);
    const payout = stars > 0 ? (stars / STARS_PER_GRAM).toFixed(2) : null;
    const itemId = Number(item.id);
    return `
      <article class="inv-item">
        <div class="inv-card-top"><span class="inv-rarity" style="color:${rarity.color || '#aaa'}">${escapeUpgradeText(rarity.name || item.rarity || 'Подарок')}</span><span class="inv-card-id">#${itemId}</span></div>
        <div class="inv-art">${(item.kind === "balance" || String(item.item_id || "").startsWith("gram_") ? gramImageMarkup("inventory-unique-image") : uniqueGiftImageMarkup(item, "inventory-unique-image") || giftEmoji(item.item_name))}</div>
        <div class="inv-name">${escapeUpgradeText(item.item_name)}</div>
        <div class="inv-price">${stars > 0 ? stars + ' ⭐' : 'Цена не указана'}</div>
        <div class="inv-actions">
          ${payout ? `<button class="btn secondary inv-sell-btn" data-inv-id="${itemId}">Продать · ${payout} GRAM</button>` : '<div class="inv-no-price">Продажа недоступна</div>'}
          <button type="button" class="inv-exchange-btn" data-exchange-id="${itemId}">✦ Улучшить</button>
        </div>
        <div class="inv-withdraw-note" title="Отправка подарков ещё не подключена">Вывод скоро</div>
      </article>
    `;
  }).join('');
  grid.querySelectorAll('.inv-sell-btn').forEach(button => {
    button.addEventListener('click', () => sellInventoryItem(Number(button.dataset.invId), button));
  });
  grid.querySelectorAll('.inv-exchange-btn').forEach(button => {
    button.addEventListener('click', () => exchangeInventoryItem(Number(button.dataset.exchangeId)));
  });
}

let pendingUpgradeInvId = null;
function exchangeInventoryItem(invId) {
  if (!Number.isInteger(invId) || !state.inventory.some(item => Number(item.id) === invId)) return;
  pendingUpgradeInvId = invId;
  document.querySelector('[data-tab="upgrade"]')?.click();
  document.getElementById('openUpgradeGame')?.click();
  haptic('light');
}

async function sellInventoryItem(invId, button) {
  if (!Number.isInteger(invId) || invId <= 0) return;
  button.disabled = true;
  try {
    const result = await api('/inventory/sell', { inv_id: invId });
    state.user = state.user || {};
    state.user.balance = result.new_balance;
    updateBalanceUI(result.new_balance);
    toast(`Продано за ${Number(result.payout).toFixed(2)} GRAM`);
    haptic('medium');
    await loadInventory();
    if (document.querySelector('[data-tab="profile"]')?.classList.contains('active')) loadProfile();
  } catch (error) {
    button.disabled = false;
    toast(error.message || 'Не удалось продать подарок', true);
  }
}

// Inventory category filters
document.querySelectorAll('#inventoryFilters [data-filter]').forEach(button => {
  button.addEventListener('click', () => {
    state.inventoryFilter = button.dataset.filter || 'all';
    renderInventory();
  });
});

// ====================== Gift / Wallet / TON Connect ======================
function initTonConnect() {
  // Main TON Connect will be initialized when gift modal opens
}

function initGiftTonConnect() {
  const container = document.getElementById('giftTonConnectButton');
  if (!container || container.dataset.inited) return;
  container.dataset.inited = '1';

  try {
    state.tonConnectUI = new TON_CONNECT_UI.TonConnectUI({
      manifestUrl: window.location.origin + '/tonconnect-manifest.json',
      buttonRootId: 'giftTonConnectButton',
    });

    state.tonConnectUI.onStatusChange(wallet => {
      if (wallet) {
        handleWalletConnected(wallet.account.address);
      }
    });
  } catch (e) {
    console.warn('TON Connect init failed', e);
    toast('Не удалось запустить TON Connect. Обнови приложение и попробуй снова.', true);
  }
}

async function handleWalletConnected(address) {
  try {
    const res = await api('/link-wallet', { address });
    
    state.user.wallet_linked = true;
    state.user.wallet_address = address;
    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);
    updateGiftWalletUI();
    updateProfileBonusUI();

    if (res.bonus_given) {
      toast(`+${res.bonus_amount} GRAM за привязку!`);
      haptic('rigid');
      document.getElementById('giftClaimBtn').style.display = 'none';
    } else {
      toast('Кошелёк привязан');
    }
  } catch (e) {
    toast(e.message || 'Ошибка привязки', true);
  }
}

function updateGiftWalletUI() {
  const status = document.getElementById('giftLinkStatus');
  const addrRow = document.getElementById('giftAddressRow');
  const addrEl = document.getElementById('giftWalletAddress');
  const claimBtn = document.getElementById('giftClaimBtn');

  if (!status) return;

  if (state.user?.wallet_linked) {
    status.textContent = 'привязан ✓';
    status.style.color = '#44ff88';
    if (addrRow) {
      addrRow.style.display = 'flex';
      addrEl.textContent = shortenAddress(state.user.wallet_address || '');
    }
    if (claimBtn) claimBtn.style.display = 'none';
  } else {
    status.textContent = 'не привязан';
    status.style.color = '';
    if (addrRow) addrRow.style.display = 'none';
  }
  updateProfileBonusUI();
}

function shortenAddress(addr) {
  if (!addr || addr.length < 12) return addr;
  return addr.slice(0, 6) + '…' + addr.slice(-4);
}

// Gift button + modal
function openGiftBonus() {
  haptic('medium');
  document.getElementById('giftModal').classList.add('open');
  updateGiftWalletUI();
  updateProfileBonusUI();
  initGiftTonConnect();
  if (state.user && document.getElementById('settingsUserId')) {
    document.getElementById('settingsUserId').textContent = state.user.user_id || '—';
  }
}
document.getElementById('giftBtn')?.addEventListener('click', openGiftBonus);
document.getElementById('profileBonusBtn')?.addEventListener('click', openGiftBonus);

function updateProfileBonusUI() {
  const telegram = document.getElementById('bonusTelegramStatus');
  const wallet = document.getElementById('bonusWalletStatus');
  const button = document.getElementById('profileBonusBtn');
  const modalTelegram = document.getElementById('giftTelegramStatus');
  const telegramLinked = Boolean(state.user?.user_id && getInitData());
  if (telegram) telegram.textContent = telegramLinked ? 'Привязан ✓' : 'Открой в Telegram';
  if (modalTelegram) modalTelegram.textContent = telegramLinked ? 'Привязан ✓' : 'Не подтверждён';
  if (wallet) wallet.textContent = state.user?.wallet_linked ? 'Привязан ✓' : 'Не привязан';
  if (button) {
    button.disabled = Boolean(state.user?.wallet_linked);
    button.textContent = state.user?.wallet_linked ? 'Бонус уже получен' : 'Привязать кошелёк и получить бонус';
  }
}

document.getElementById('closeGiftModal')?.addEventListener('click', () => {
  document.getElementById('giftModal').classList.remove('open');
});

document.getElementById('giftClaimBtn')?.addEventListener('click', () => {
  if (state.user?.wallet_linked) {
    toast('Бонус уже получен');
  } else {
    toast('Сначала подключи кошелёк', true);
  }
});

// ====================== Admin ======================
async function loadAdmin() {
  try {
    const stats = await api('/admin/stats');
    document.getElementById('statUsers').textContent = stats.users;
    document.getElementById('statOpens').textContent = stats.opens;
    document.getElementById('statBalance').textContent = Number(stats.total_balance || 0).toFixed(2);

    const usersData = await api('/admin/users');
    const list = document.getElementById('adminUsersList');
    list.innerHTML = (usersData.users || []).map(u => `
      <button type="button" class="user-row admin-user-select" data-user-id="${Number(u.user_id)}">
        <span><span class="admin-user-name">${escapeUpgradeText(u.first_name || (u.username ? '@' + u.username : '—'))}</span><small class="user-id">${Number(u.user_id)}</small></span>
        <strong>${Number(u.balance || 0).toFixed(2)} GRAM</strong>
      </button>
    `).join('') || '<div class="empty-state">Пользователей пока нет</div>';
    list.querySelectorAll('.admin-user-select').forEach(row => row.addEventListener('click', () => {
      document.getElementById('adminUserId').value = row.dataset.userId;
      document.getElementById('adminBalance').focus();
    }));

    const prices = document.getElementById('adminCasePrices');
    if (prices) prices.innerHTML = (state.cases || []).map(c => `
      <div class="admin-price-row">
        <label>${escapeUpgradeText(c.name)}<small>${escapeUpgradeText(c.id)}</small></label>
        <input type="number" min="0.01" step="0.01" value="${Number(c.price || 0).toFixed(2)}" data-case-price="${escapeUpgradeText(c.id)}">
        <button type="button" class="btn secondary save-case-price" data-case-id="${escapeUpgradeText(c.id)}">Сохранить</button>
      </div>
    `).join('') || '<div class="empty-state">Нет доступных кейсов</div>';
    prices?.querySelectorAll('.save-case-price').forEach(button => button.addEventListener('click', async () => {
      const id = button.dataset.caseId;
      const input = prices.querySelector('[data-case-price="' + CSS.escape(id) + '"]');
      const price = Number(input?.value);
      if (!Number.isFinite(price) || price <= 0) { toast('Укажи корректную цену', true); return; }
      button.disabled = true;
      try {
        await api('/admin/set-case-price', { case_id: id, price });
        const current = state.cases.find(item => item.id === id);
        if (current) current.price = price;
        renderCases();
        toast('Цена кейса обновлена');
      } catch (error) { toast(error.message || 'Не удалось изменить цену', true); }
      finally { button.disabled = false; }
    }));

    const giftList = document.getElementById('adminCaseGiftList');
    if (giftList) {
      const gifts = [...(state.regularGifts || []), ...(state.uniqueGifts || [])].slice(0, 250);
      giftList.innerHTML = gifts.map(g => {
        const unique = g.kind === 'unique' || String(g.id).startsWith('market:');
        const price = unique
          ? Number(g.market_price_gram || 0).toLocaleString('ru-RU') + ' GRAM · Fragment'
          : Number(g.price_stars || 0).toLocaleString('ru-RU') + ' ⭐';
        return `<label class="admin-gift-option"><input type="checkbox" name="adminGiftId" value="${escapeUpgradeText(g.id)}">${uniqueGiftImageMarkup(g, "admin-unique-image")}<span>${escapeUpgradeText(g.name || 'Подарок')}</span><small>${price}</small></label>`;
      }).join('') || '<div class="empty-state">Каталог подарков временно недоступен</div>';
    }
  } catch (e) {
    console.error(e);
    toast(e.message || 'Не удалось загрузить админ-панель', true);
  }
}

document.getElementById('createCaseBtn')?.addEventListener('click', async () => {
  const caseId = document.getElementById('newCaseId')?.value.trim();
  const name = document.getElementById('newCaseName')?.value.trim();
  const description = document.getElementById('newCaseDescription')?.value.trim();
  const price = Number(document.getElementById('newCasePrice')?.value);
  const image = document.getElementById('newCaseImage')?.value.trim() || '🎁';
  const giftIds = [...document.querySelectorAll('input[name="adminGiftId"]:checked')].map(input => input.value);
  if (!caseId || !name || !Number.isFinite(price) || price <= 0 || giftIds.length < 2) {
    toast('Заполни ID, название, цену и выбери минимум 2 подарка', true);
    return;
  }
  const button = document.getElementById('createCaseBtn');
  button.disabled = true;
  try {
    await api('/admin/create-case', { case_id: caseId, name, description, price, image, gift_ids: giftIds });
    const response = await fetch(`${API_BASE}/api/cases`);
    if (!response.ok) throw new Error('Кейс создан, но каталог не обновился. Обнови страницу.');
    const data = await response.json();
    state.cases = data.cases || [];
    state.regularGifts = data.regular_gifts || state.regularGifts;
    state.uniqueGifts = data.unique_gifts || state.uniqueGifts;
    renderCases();
    document.getElementById('newCaseId').value = '';
    document.getElementById('newCaseName').value = '';
    document.getElementById('newCaseDescription').value = '';
    document.querySelectorAll('input[name="adminGiftId"]:checked').forEach(input => { input.checked = false; });
    toast('Кейс создан');
    await loadAdmin();
  } catch (error) { toast(error.message || 'Не удалось создать кейс', true); }
  finally { button.disabled = false; }
});

document.getElementById('setBalanceBtn').addEventListener('click', async () => {
  const uid = parseInt(document.getElementById('adminUserId').value);
  const bal = parseFloat(document.getElementById('adminBalance').value);
  if (!uid || isNaN(bal)) {
    toast('Заполни ID и баланс', true);
    return;
  }
  try {
    const result = await api('/admin/set-balance', { user_id: uid, balance: bal });
    if (state.user && Number(state.user.user_id) === uid) {
      state.user.balance = result.balance;
      updateBalanceUI(result.balance);
    }
    toast(`Баланс ${uid} = ${Number(result.balance).toFixed(2)} GRAM`);
    loadAdmin();
  } catch (e) {
    toast(e.message, true);
  }
});

// ====================== Start ======================
init();

// ====================== Daily ======================
async function loadDailyStatus() {
  try {
    const data = await api('/daily-status');
    let banner = document.getElementById('dailyBanner');
    const grid = document.getElementById('casesGrid');
    if (!grid) return;
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'dailyBanner';
      banner.className = 'daily-banner';
      grid.parentNode.insertBefore(banner, grid);
    }
    if (data.available) {
      banner.innerHTML = '<div class="daily-hero">🎁</div><div class="daily-title">Подарок дня</div><div class="daily-sub">Бесплатный подарок Telegram · раз в сутки</div><button class="btn primary" id="claimDailyBtn">Бесплатно</button>';
      document.getElementById('claimDailyBtn').onclick = claimDaily;
    } else {
      banner.innerHTML = '<div class="daily-hero" style="opacity:0.45">🎁</div><div class="daily-title">Подарок дня</div><div class="daily-sub">Уже получено · возвращайся завтра</div>';
    }
  } catch (e) { console.error(e); }
}

async function claimDaily() {
  try {
    const res = await api('/daily');
    toast('Получено: ' + res.item.name);
    haptic('rigid');
    loadDailyStatus();
    loadInventory();
  } catch (e) {
    toast(e.message || 'Ошибка', true);
  }
}

async function loadTasks() {
  try {
    const data = await api('/tasks');
    const list = document.getElementById('tasksList');
    if (!list) return;
    list.innerHTML = (data.tasks || []).map(function(t) {
      const title = escapeUpgradeText(t.title);
      const desc = escapeUpgradeText(t.desc);
      const reason = escapeUpgradeText(t.reason || '');
      const action = t.claimed
        ? '<button class="btn secondary" disabled style="padding:6px 12px;font-size:12px">✓ Получено</button>'
        : t.available
          ? '<button class="btn primary task-claim-btn" data-task="' + escapeUpgradeText(t.id) + '" style="padding:6px 12px;font-size:12px">Забрать</button>'
          : '<button class="btn secondary" disabled style="padding:6px 12px;font-size:12px">Недоступно</button>';
      return '<div class="task-card"><div class="task-info"><div class="task-title">' + title + '</div><div class="task-desc">' + desc + (reason ? '<small class="task-reason">' + reason + '</small>' : '') + '</div></div><div class="task-reward">+' + Number(t.reward || 0) + ' GRAM</div>' + action + '</div>';
    }).join('');
    list.querySelectorAll('.task-claim-btn').forEach(button => button.addEventListener('click', () => claimTask(button.dataset.task)));
  } catch (e) { console.error(e); }
}

async function claimTask(taskId) {
  try {
    const res = await api('/claim-task', { task_id: taskId });
    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);
    toast('+' + res.reward + ' GRAM');
    haptic('medium');
    loadTasks();
  } catch (e) {
    toast(e.message || 'Ошибка', true);
  }
}





// hook daily after init
setTimeout(function() { try { loadDailyStatus(); } catch(e) {} }, 800);


// ========== GIFT UPGRADE: gift for gift ==========
let upgradeState = {
  multi: 3,
  selectedInvId: null,
  selectedTargetId: null,
  isSpinning: false,
};

const GIFT_MULTIPLIERS = [1.5, 2, 3, 4, 8];
const STARS_PER_GRAM = 33;

function buildDialTicks() {
  const el = document.getElementById('dialTicks');
  if (!el || el.children.length) return;
  let html = '';
  for (let i = 0; i < 60; i++) {
    const major = i % 5 === 0;
    html += `<div class="dial-tick${major ? ' major' : ''}" style="transform:rotate(${i * 6}deg)"></div>`;
  }
  el.innerHTML = html;
}

function escapeUpgradeText(value) {
  return String(value ?? '').replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[ch]));
}

function getSelectedGift() {
  return state.inventory.find(x => Number(x.id) === Number(upgradeState.selectedInvId)) || null;
}

function getEligibleUpgradeTargets() {
  const stake = getSelectedGift();
  if (!stake) return [];
  const stakeValue = Number(stake.price_stars || 0);
  const minValue = stakeValue * upgradeState.multi;
  const regular = (state.regularGifts || []).map(g => ({ ...g, value: Number(g.price_stars || 0), kind: 'regular' }))
    .filter(g => g.value >= minValue && g.value > stakeValue)
    .sort((a,b) => Number(a.price_stars)-Number(b.price_stars));
  const unique = (state.uniqueGifts || []).map(g => ({ ...g, value: Number(g.price_stars || (Number(g.market_price_gram || 0) * STARS_PER_GRAM)), kind: 'unique' }))
    .filter(g => g.value >= minValue)
    .sort((a,b) => Number(a.market_price_gram)-Number(b.market_price_gram));
  regular.sort((a,b) => a.value-b.value);
  return [...regular, ...unique];
}
function getGiftTargetPreview() {
  const eligible = getEligibleUpgradeTargets();
  if (!eligible.length) return null;
  return eligible.find(g => String(g.id) === String(upgradeState.selectedTargetId)) || eligible[0];
}

function updateUpgradeUI() {
  const stake = getSelectedGift();
  const target = getGiftTargetPreview();
  const gramMode = upgradeState.mode === 'gram';
  const slider = document.getElementById('stakeSlider');
  const gramAmount = Math.max(10, Number(slider?.value || 100));
  document.querySelectorAll('.multi-btn[data-multi]').forEach(btn => {
    const val = Number(btn.dataset.multi);
    btn.classList.toggle('active', Number.isFinite(val) && val === upgradeState.multi);
  });

  const chanceEl = document.getElementById('chanceValue');
  const stakeValue = stake ? Number(stake.price_stars || 0) : 0;
  const targetValue = target ? Number(target.value || target.price_stars || target.value_stars || 0) : 0;
  const chance = gramMode ? Math.min(95, (100 / upgradeState.multi) * 0.92)
    : (stake && target && targetValue > 0 ? Math.min(95, 92 * stakeValue / targetValue) : 0);
  const dialEl = document.querySelector('.dial');
  if (dialEl) {
    dialEl.classList.toggle('has-stake', gramMode ? gramAmount > 10 : !!stake);
    dialEl.classList.toggle('gram-mode', gramMode);
    const safeChance = Math.max(0, Math.min(100, chance));
    dialEl.style.setProperty('--win-angle', (safeChance * 3.6) + 'deg');
    dialEl.style.setProperty('--win-half-angle', (safeChance * 1.8) + 'deg');
  }
  if (chanceEl) chanceEl.textContent = chance ? chance.toFixed(1) : '0';

  const label = document.getElementById('dialLabel');
  if (label) label.textContent = gramMode ? `×${upgradeState.multi}` : (stake ? `×${upgradeState.multi}` : 'Выберите подарок');

  const stakeBody = document.getElementById('stakeBody');
  if (stakeBody) {
    const stakePrice = Number(stake?.price_stars || 0);
    stakeBody.innerHTML = stake
      ? `<div class="upgrade-gift-image-frame">${uniqueGiftImageMarkup(stake, "upgrade-selected-gift-image") || giftEmoji(stake.item_name)}</div><div class="sel-item-price">${stakePrice > 0 ? stakePrice.toLocaleString('ru-RU') + ' ⭐' : 'Цена не указана'}</div>`
      : '<div class="sel-plus">+</div><div class="sel-hint">Выбрать подарок<br>из инвентаря</div>';
  }

  const targetBody = document.getElementById('targetBody');
  if (targetBody) {
    const targetStars = Number(target?.price_stars || target?.value_stars || target?.value || 0);
    const targetGram = Number(target?.market_price_gram || 0);
    const targetPrice = targetGram > 0
      ? targetGram.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + ' GRAM'
      : targetStars > 0 ? targetStars.toLocaleString('ru-RU') + ' ⭐' : 'Цена не указана';
    targetBody.innerHTML = target
      ? `<div class="upgrade-gift-image-frame">${uniqueGiftImageMarkup(target, "upgrade-selected-gift-image") || giftEmoji(target.name)}</div><div class="sel-item-price">${targetPrice}</div>`
      : '<div class="sel-plus">?</div><div class="sel-hint">Подарок дороже<br>вашей ставки</div>';
  }

  const amountDisp = document.getElementById('stakeAmountDisplay');
  if (amountDisp) amountDisp.textContent = gramMode ? gramAmount : (stake ? Number(stake.price_stars || 0) : '—');

  const sliderBox = document.querySelector('.amount-box');
  if (sliderBox) sliderBox.style.display = gramMode ? 'block' : 'none';
  const chip = document.querySelector('.balance-chip');
  if (chip) chip.innerHTML = gramMode ? 'СТАВКА: <span id="stakeAmountDisplay">' + gramAmount + '</span> GRAM' : (stake ? 'СТАВКА: <span id="stakeAmountDisplay">' + Number(stake.price_stars || 0) + '</span>' : 'ВЫБЕРИ ПОДАРОК');

  const btn = document.getElementById('doUpgradeBtn');
  const btnText = document.getElementById('upgradeBtnText');
  const canPlay = (gramMode ? gramAmount >= 10 : (!!stake && !!target)) && !upgradeState.isSpinning;
  if (btn) btn.disabled = !canPlay;
  if (btnText) {
    btnText.innerHTML = canPlay
      ? (gramMode ? `Поставить ${gramAmount} GRAM<br><small>выигрыш ${Math.round(gramAmount * upgradeState.multi * 100) / 100} GRAM · шанс ${document.getElementById('chanceValue')?.textContent || '0'}%</small>` : `Апгрейд подарка<br><small>шанс ${document.getElementById('chanceValue')?.textContent || '0'}%</small>`)
      : '<span>Выбери подарок и множитель</span>';
  }
}

function openTargetPicker() {
  const old = document.getElementById('giftUpgradePicker');
  if (old) old.remove();
  const eligible = getEligibleUpgradeTargets();
  const regular = eligible.filter(g => g.kind === 'regular');
  const unique = eligible.filter(g => g.kind === 'unique');
  const renderRows = items => items.map(g => {
    const rarity = g.kind === 'unique' ? 'Уникальный подарок' : (state.rarities?.[g.rarity]?.name || g.rarity);
    return `<button class="gift-picker-item" data-id="${escapeUpgradeText(g.id)}">
      ${uniqueGiftImageMarkup(g, "picker-unique-image")}<span class="gift-picker-name">${escapeUpgradeText(g.name)}</span>
      <span class="gift-picker-rarity">${escapeUpgradeText(rarity)} · ${g.kind === 'unique' ? Number(g.market_price_gram).toLocaleString('ru-RU') + ' GRAM · Fragment' : Number(g.price_stars).toLocaleString('ru-RU') + ' ⭐'}</span>
    </button>`;
  }).join('');
  const overlay = document.createElement('div');
  overlay.id = 'giftUpgradePicker';
  overlay.className = 'gift-upgrade-overlay';
  overlay.innerHTML = `<div class="gift-upgrade-modal">
    <div class="gift-picker-head"><strong>Выбери подарок для получения</strong><button class="gift-picker-close" type="button">✕</button></div>
    <div class="gift-picker-list">
      <div class="gift-picker-section">ОБЫЧНЫЕ ПОДАРКИ</div>
      ${renderRows(regular) || '<div class="gift-picker-empty">Нет подходящих обычных подарков</div>'}
      <div class="gift-picker-section">УНИКАЛЬНЫЕ ПОДАРКИ · ${unique.length}</div>
      ${renderRows(unique) || '<div class="gift-picker-empty">Нет подходящих уникальных подарков</div>'}
      <div class="gift-picker-empty">Рыночный floor Fragment · данные Baltic Assets · CC BY 4.0</div>
    </div>
  </div>`;
  document.body.appendChild(overlay);
  overlay.querySelector('.gift-picker-close').onclick = () => overlay.remove();
  overlay.addEventListener('click', event => { if (event.target === overlay) overlay.remove(); });
  overlay.querySelectorAll('.gift-picker-item').forEach(button => {
    button.onclick = () => {
      upgradeState.selectedTargetId = String(button.dataset.id);
      overlay.remove();
      updateUpgradeUI();
      haptic('light');
    };
  });
}

function openGiftPicker() {
  const old = document.getElementById('giftUpgradePicker');
  if (old) old.remove();
  const overlay = document.createElement('div');
  overlay.id = 'giftUpgradePicker';
  overlay.className = 'gift-upgrade-overlay';
  const rows = state.inventory.map(item => {
    const rarity = state.rarities?.[item.rarity]?.name || item.rarity;
    const value = Number(item.price_stars || 0);
    return `<button class="gift-picker-item" data-id="${Number(item.id)}">
      ${uniqueGiftImageMarkup(item, "picker-unique-image") || '<span class="picker-gift-fallback">🎁</span>'}<span class="gift-picker-name">${escapeUpgradeText(item.item_name)}</span>
      <span class="gift-picker-rarity">${escapeUpgradeText(rarity)} · ${value} ед.</span>
    </button>`;
  }).join('');
  overlay.innerHTML = `<div class="gift-upgrade-modal">
    <div class="gift-picker-head"><strong>Выбери подарок для ставки</strong><button class="gift-picker-close" type="button">✕</button></div>
    <div class="gift-picker-list">${rows || '<div class="gift-picker-empty">Инвентарь пуст. Сначала открой кейс.</div>'}</div>
  </div>`;
  document.body.appendChild(overlay);
  overlay.querySelector('.gift-picker-close').onclick = () => overlay.remove();
  overlay.addEventListener('click', event => { if (event.target === overlay) overlay.remove(); });
  overlay.querySelectorAll('.gift-picker-item').forEach(button => {
    button.onclick = () => {
      upgradeState.selectedInvId = Number(button.dataset.id);
      upgradeState.selectedTargetId = null;
      overlay.remove();
      updateUpgradeUI();
      haptic('light');
    };
  });
}

async function loadUpgrade() {
  await loadInventory();
  buildDialTicks();
  upgradeState.selectedInvId=pendingUpgradeInvId && state.inventory.some(item => Number(item.id) === Number(pendingUpgradeInvId)) ? Number(pendingUpgradeInvId) : null;
  pendingUpgradeInvId=null;
  upgradeState.selectedTargetId=null; upgradeState.multi=3; upgradeState.isSpinning=false; upgradeState.mode='gift';
  const screen=document.querySelector('.upgrade-screen');
  if(screen&&!document.getElementById('upgradeModeSwitch')) { const mode=document.createElement('div'); mode.id='upgradeModeSwitch'; mode.className='multi-row'; mode.innerHTML='<button type="button" class="multi-btn active" id="giftModeBtn">🎁 Подарок</button><button type="button" class="multi-btn" id="gramModeBtn">💎 Ставка GRAM</button>'; screen.insertBefore(mode,document.querySelector('.upgrade-selectors')); }
  const giftBtn=document.getElementById('giftModeBtn'), gramBtn=document.getElementById('gramModeBtn');
  const setMode=mode=>{ upgradeState.mode=mode; const sel=document.querySelector('.upgrade-selectors'); if(sel) sel.style.display=mode==='gram'?'none':'flex'; const box=document.querySelector('.amount-box'); if(box) box.style.display=mode==='gram'?'block':'none'; if(giftBtn) giftBtn.classList.toggle('active',mode==='gift'); if(gramBtn) gramBtn.classList.toggle('active',mode==='gram'); const hint=document.querySelector('.amount-hint'); if(hint) hint.textContent='Ставка от 10 GRAM · выигрыш зависит от множителя'; updateUpgradeUI(); };
  if(giftBtn) giftBtn.onclick=()=>setMode('gift'); if(gramBtn) gramBtn.onclick=()=>setMode('gram');
  document.querySelectorAll('.multi-btn[data-multi]').forEach(btn=>{btn.onclick=()=>{const v=Number(btn.dataset.multi); if(!GIFT_MULTIPLIERS.includes(v))return; upgradeState.multi=v; upgradeState.selectedTargetId=null; updateUpgradeUI(); haptic('light');};});
  const slider=document.getElementById('stakeSlider'); if(slider){slider.min='10';slider.max='5000';slider.step='10';slider.value='100';slider.oninput=updateUpgradeUI;}
  const card=document.getElementById('stakeCard'); if(card)card.onclick=openGiftPicker; const targetCard=document.getElementById('targetCard'); if(targetCard)targetCard.onclick=openTargetPicker; const play=document.getElementById('doUpgradeBtn'); if(play)play.onclick=performUpgrade;
  const old=document.querySelector('.multi-btn[data-multi="gift"]'); if(old)old.style.display='none'; const all=document.getElementById('allSkinsBtn'); if(all)all.style.display='none'; const toggle=document.getElementById('multiToggle'); if(toggle)toggle.style.display='none'; updateUpgradeUI();
}

async function performUpgrade() {
  if (upgradeState.isSpinning) return;
  if (upgradeState.mode !== 'gram' && !getSelectedGift()) {
    toast('Сначала выбери подарок', true);
    return;
  }
  if (upgradeState.mode !== 'gram' && !getGiftTargetPreview()) {
    toast('Для этого множителя нет подходящего подарка', true);
    return;
  }

  upgradeState.isSpinning = true;
  updateUpgradeUI();
  haptic('medium');

  const pointer = document.getElementById('dialPointer');
  const dial = document.querySelector('.dial');
  if (dial) dial.classList.add('spinning');

  try {
    // Win/loss and inventory changes are decided only by the backend.
    const slider=document.getElementById('stakeSlider'); const amount=Math.max(10,Number(slider&&slider.value||100)); const result=upgradeState.mode==='gram' ? await api('/upgrade_balance',{amount:amount,multi:upgradeState.multi}) : await api('/upgrade_gift',{inv_id:upgradeState.selectedInvId,multi:upgradeState.multi,target_id:upgradeState.selectedTargetId});

    const duration = 2200;
    const start = performance.now();
    const chance = Math.max(0, Math.min(100, Number(result.chance ?? document.getElementById('chanceValue')?.textContent ?? 0)));
    const winArc = chance * 3.6;
    if (dial) {
      dial.style.setProperty('--win-angle', winArc + 'deg');
      dial.style.setProperty('--win-half-angle', (winArc / 2) + 'deg');
    }
    const chanceEl = document.getElementById('chanceValue');
    if (chanceEl) chanceEl.textContent = chance.toFixed(1);
    // Blue winning sector is centered at 6 o'clock; the pointer lands there on a win.
    const finalAngle = result.win ? 180 : 180 + (winArc / 2) + Math.min(45, (360 - winArc) / 2);
    function spinFrame(now) {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      if (pointer) {
        pointer.style.transform = `translateX(-50%) rotate(${eased * (720 + finalAngle)}deg)`;
      }
      if (t < 1) {
        requestAnimationFrame(spinFrame);
      } else {
        if (result.win) {
          toast(upgradeState.mode==='gram' ? '🎉 Выигрыш '+result.payout+' GRAM!' : '🎉 Выиграл '+result.target.name+'!');
          haptic('rigid');
        } else {
          toast('Не повезло — подарок проигран');
          haptic('light');
        }
        if(upgradeState.mode!=='gram') upgradeState.selectedInvId=null;
        if(result.new_balance!==undefined){state.user.balance=result.new_balance;updateBalanceUI(result.new_balance);}
        loadInventory();
      }
    }
    requestAnimationFrame(spinFrame);
  } catch (error) {
    toast(error.message || 'Ошибка апгрейда', true);
    upgradeState.isSpinning = false;
    if (dial) dial.classList.remove('spinning');
    if (pointer) {
      pointer.style.transform = 'translateX(-50%)';
      pointer.style.transformOrigin = '';
    }
    updateUpgradeUI();
    return;
  }

  // Keep the controls locked until the result animation completes.
  const waitForAnimation = () => new Promise(resolve => {
    const check = () => {
      if (!upgradeState.isSpinning) resolve();
      else requestAnimationFrame(check);
    };
    requestAnimationFrame(check);
  });
  setTimeout(() => {
    upgradeState.isSpinning = false;
    if (dial) dial.classList.remove('spinning');
    if (pointer) {
      pointer.style.transform = 'translateX(-50%)';
      pointer.style.transformOrigin = '';
    }
    updateUpgradeUI();
  }, 2350);
}
