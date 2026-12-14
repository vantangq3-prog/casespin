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
  rarities: {},
  inventory: [],
  currentCase: null,
  isSpinning: false,
  tonConnectUI: null,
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
  const res = await fetch(`${API_BASE}/api${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...body, initData: getInitData() }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || data.message || 'Ошибка');
  return data;
}

// ====================== Init ======================
async function init() {
  try {
    // Load user
    const userData = await api('/user');
    state.user = userData;
    updateBalanceUI(userData.balance);
    
    if (userData.is_admin || userData.user_id === ADMIN_ID) {
      document.getElementById('adminTab').style.display = 'block';
    }

    // Load cases
    const casesRes = await fetch(`${API_BASE}/api/cases`);
    const casesData = await casesRes.json();
    state.cases = casesData.cases;
    state.rarities = casesData.rarities;
    renderCases();

    // Inventory
    await loadInventory();

    // Settings user id
    if (document.getElementById('settingsUserId')) {
      document.getElementById('settingsUserId').textContent = state.user.user_id || '—';
    }

  } catch (e) {
    console.error(e);
    // Fallback for testing outside Telegram
    state.user = { user_id: 8272019704, balance: 100, is_admin: true, wallet_linked: false };
    updateBalanceUI(100);
    document.getElementById('adminTab').style.display = 'block';
    if (document.getElementById('settingsUserId')) {
      document.getElementById('settingsUserId').textContent = '8272019704';
    }
    
    // Load cases anyway
    try {
      const casesRes = await fetch(`${API_BASE}/api/cases`);
      const casesData = await casesRes.json();
      state.cases = casesData.cases;
      state.rarities = casesData.rarities;
      renderCases();
    } catch(err) {
      // Demo cases
      state.cases = [
        {id:'starter', name:'Starter Case', description:'Базовый', price:10, image:'📦'},
        {id:'shadow', name:'Shadow Case', description:'Тёмный', price:25, image:'🌑'},
        {id:'mono', name:'Monochrome', description:'Премиум', price:50, image:'◼️'},
        {id:'void', name:'Void Case', description:'Легендарный', price:100, image:'🕳️'},
      ];
      renderCases();
    }
  }
}

function updateBalanceUI(bal) {
  document.getElementById('balanceValue').textContent = Number(bal).toFixed(1);
}

// ====================== Navigation ======================
document.querySelectorAll('.nav-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    haptic('light');
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    
    if (btn.dataset.tab === 'inventory') loadInventory();
    if (btn.dataset.tab === 'admin') loadAdmin();
    if (btn.dataset.tab === 'tasks') loadTasks();
    if (btn.dataset.tab === 'upgrade') loadUpgrade();
    if (btn.dataset.tab === 'cases') loadDailyStatus();
  });
});

// ====================== Cases ======================
function renderCases() {
  const grid = document.getElementById('casesGrid');
  grid.innerHTML = state.cases.map(c => `
    <div class="case-card" data-id="${c.id}">
      <div class="case-emoji">${c.image || '📦'}</div>
      <div class="case-name">${c.name}</div>
      <div class="case-desc">${c.description || ''}</div>
      <div class="case-price">${c.price} GRAM</div>
    </div>
  `).join('');

  grid.querySelectorAll('.case-card').forEach(card => {
    card.addEventListener('click', () => {
      haptic('medium');
      openCaseModal(card.dataset.id);
    });
  });
}

function openCaseModal(caseId) {
  const c = state.cases.find(x => x.id === caseId);
  if (!c) return;
  state.currentCase = c;

  document.getElementById('modalCaseEmoji').textContent = c.image || '📦';
  document.getElementById('modalCaseName').textContent = c.name;
  document.getElementById('modalCaseDesc').textContent = c.description || '';
  document.getElementById('modalCasePrice').textContent = c.price;

  document.getElementById('rouletteContainer').style.display = 'none';
  document.getElementById('resultCard').style.display = 'none';
  document.getElementById('openCaseBtn').style.display = 'block';
  document.getElementById('openAgainBtn').style.display = 'none';
  document.getElementById('openCaseBtn').disabled = false;

  document.getElementById('caseModal').classList.add('open');
}

document.getElementById('closeModal').addEventListener('click', () => {
  document.getElementById('caseModal').classList.remove('open');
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
  btn.disabled = true;
  state.isSpinning = true;
  haptic('medium');

  try {
    const res = await api('/open', { case_id: state.currentCase.id });
    
    // Update balance
    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);

    // Build roulette
    await playRoulette(res.item);

    // Show result
    showResult(res.item);
    
    // Refresh inventory silently
    loadInventory();

  } catch (e) {
    toast(e.message || 'Ошибка открытия', true);
    btn.disabled = false;
  } finally {
    state.isSpinning = false;
  }
}

async function playRoulette(wonItem) {
  const container = document.getElementById('rouletteContainer');
  const track = document.getElementById('rouletteTrack');
  container.style.display = 'block';
  document.getElementById('openCaseBtn').style.display = 'none';

  // Generate items for track
  const items = [];
  const allItems = state.currentCase.items || [
    {name: 'Item', rarity: 'common'},
    {name: 'Rare', rarity: 'rare'},
    {name: 'Epic', rarity: 'epic'},
    {name: 'Legend', rarity: 'legendary'},
  ];

  // 40 random + the winning one near the end
  for (let i = 0; i < 45; i++) {
    if (i === 38) {
      items.push(wonItem);
    } else {
      const rnd = allItems[Math.floor(Math.random() * allItems.length)];
      items.push({
        name: rnd.name,
        rarity: rnd.rarity || 'common',
        color: state.rarities[rnd.rarity]?.color || '#888'
      });
    }
  }

  track.innerHTML = items.map(it => `
    <div class="roulette-item">
      <div class="rarity-dot" style="background:${it.color || state.rarities[it.rarity]?.color || '#888'}"></div>
      <div class="item-name">${it.name}</div>
    </div>
  `).join('');

  // Reset position
  track.style.transition = 'none';
  track.style.transform = 'translateX(0)';
  
  await new Promise(r => setTimeout(r, 50));

  // Calculate final position (item 38 centered)
  const itemWidth = 80;
  const windowWidth = document.querySelector('.roulette-window').offsetWidth;
  const targetIndex = 38;
  const offset = (targetIndex * itemWidth) - (windowWidth / 2) + (itemWidth / 2);
  
  track.style.transition = 'transform 4.5s cubic-bezier(0.15, 0.85, 0.25, 1)';
  track.style.transform = `translateX(-${offset}px)`;

  haptic('heavy');
  await new Promise(r => setTimeout(r, 4600));
}

function showResult(item) {
  const card = document.getElementById('resultCard');
  const rarityEl = document.getElementById('resultRarity');
  const nameEl = document.getElementById('resultName');

  const rarityInfo = state.rarities[item.rarity] || { name: item.rarity, color: '#fff' };
  
  rarityEl.textContent = rarityInfo.name || item.rarity_name || item.rarity;
  rarityEl.style.color = item.color || rarityInfo.color || '#a8b4ff';
  nameEl.textContent = item.name;

  // add icon circle if missing
  let icon = card.querySelector('.result-icon');
  if (!icon) {
    icon = document.createElement('div');
    icon.className = 'result-icon';
    card.insertBefore(icon, rarityEl);
  }
  icon.textContent = (item.name || '🎁').split(' ')[0] || '🎁';

  card.style.display = 'block';
  document.getElementById('openAgainBtn').style.display = 'block';
  
  haptic('rigid');
  toast('Получено: ' + item.name);
}

// ====================== Inventory ======================
async function loadInventory() {
  try {
    const data = await api('/inventory');
    state.inventory = data.items || [];
    renderInventory();
  } catch (e) {
    console.error(e);
  }
}

function renderInventory() {
  const grid = document.getElementById('inventoryGrid');
  const count = document.getElementById('invCount');
  count.textContent = `${state.inventory.length} предметов`;

  if (!state.inventory.length) {
    grid.innerHTML = '<div class="empty-state">Пока пусто. Открой кейс!</div>';
    return;
  }

  grid.innerHTML = state.inventory.map(it => {
    const r = state.rarities[it.rarity] || {};
    return `
      <div class="inv-item">
        <div class="inv-rarity" style="color:${r.color || '#aaa'}">${r.name || it.rarity}</div>
        <div class="inv-name">${it.item_name}</div>
      </div>
    `;
  }).join('');
}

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
    // Fallback demo button
    const btn = document.createElement('button');
    btn.className = 'btn primary full';
    btn.textContent = 'Подключить кошелёк (демо)';
    btn.onclick = () => handleWalletConnected('EQDemoAddress1234567890abcdef');
    container.appendChild(btn);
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
}

function shortenAddress(addr) {
  if (!addr || addr.length < 12) return addr;
  return addr.slice(0, 6) + '…' + addr.slice(-4);
}

// Gift button + modal
document.getElementById('giftBtn')?.addEventListener('click', () => {
  haptic('medium');
  document.getElementById('giftModal').classList.add('open');
  updateGiftWalletUI();
  initGiftTonConnect();
  
  // Show user id in settings
  if (state.user) {
    document.getElementById('settingsUserId').textContent = state.user.user_id || '—';
  }
});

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
    document.getElementById('statBalance').textContent = stats.total_balance;

    const usersData = await api('/admin/users');
    const list = document.getElementById('adminUsersList');
    list.innerHTML = (usersData.users || []).map(u => `
      <div class="user-row">
        <div>
          <div>${u.first_name || u.username || '—'}</div>
          <div class="user-id">${u.user_id}</div>
        </div>
        <div style="font-family:var(--mono)">${Number(u.balance).toFixed(1)}</div>
      </div>
    `).join('');
  } catch (e) {
    console.error(e);
  }
}

document.getElementById('setBalanceBtn').addEventListener('click', async () => {
  const uid = parseInt(document.getElementById('adminUserId').value);
  const bal = parseFloat(document.getElementById('adminBalance').value);
  if (!uid || isNaN(bal)) {
    toast('Заполни ID и баланс', true);
    return;
  }
  try {
    await api('/admin/set-balance', { user_id: uid, balance: bal });
    toast(`Баланс ${uid} = ${bal}`);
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
      var btn = t.claimed
        ? '<button class="btn secondary" disabled style="padding:6px 12px;font-size:12px">✓</button>'
        : '<button class="btn primary" style="padding:6px 12px;font-size:12px" onclick="claimTask(\'' + t.id + '\')">Забрать</button>';
      return '<div class="task-card"><div class="task-info"><div class="task-title">' + t.title + '</div><div class="task-desc">' + t.desc + '</div></div><div class="task-reward">+' + t.reward + ' GRAM</div>' + btn + '</div>';
    }).join('');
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


let selectedUpgradeId = null;
const RARITY_NEXT = {common:'uncommon', uncommon:'rare', rare:'epic', epic:'legendary', legendary:null};
const RARITY_LABEL = {common:'Обычный', uncommon:'Необычный', rare:'Редкий', epic:'Уникальный', legendary:'Легендарный'};

async function loadUpgrade() {
  await loadInventory();
  selectedUpgradeId = null;
  const panel = document.getElementById('upgradeSelected');
  if (panel) panel.style.display = 'none';
  const list = document.getElementById('upgradeList');
  const empty = document.getElementById('upgradeEmpty');
  if (!list) return;
  if (!state.inventory.length) {
    list.innerHTML = '';
    if (empty) empty.style.display = 'block';
    return;
  }
  if (empty) empty.style.display = 'none';
  list.innerHTML = state.inventory.map(function(it) {
    var r = state.rarities[it.rarity] || {};
    return '<div class="upgrade-item" data-id="' + it.id + '" onclick="selectUpgrade(' + it.id + ')"><div class="up-rarity" style="color:' + (r.color || '#aaa') + '">' + (r.name || it.rarity) + '</div><div class="up-name">' + it.item_name + '</div></div>';
  }).join('');
}

function selectUpgrade(invId) {
  selectedUpgradeId = invId;
  document.querySelectorAll('.upgrade-item').forEach(function(el) {
    el.classList.toggle('selected', String(el.dataset.id) === String(invId));
  });
  var item = state.inventory.find(function(x) { return x.id === invId; });
  if (!item) return;
  var next = RARITY_NEXT[item.rarity];
  var panel = document.getElementById('upgradeSelected');
  panel.style.display = 'block';
  document.getElementById('upFromName').textContent = item.item_name;
  if (next) {
    document.getElementById('upToName').textContent = (item.item_name.split(' ')[0] || '🎁') + ' ★';
    document.getElementById('upChance').textContent = 'Шанс 35% → ' + (RARITY_LABEL[next] || next);
  } else {
    document.getElementById('upToName').textContent = 'Максимум';
    document.getElementById('upChance').textContent = 'Уже максимальная редкость';
  }
  var btn = document.getElementById('confirmUpgradeBtn');
  btn.disabled = !next;
  btn.onclick = function() { doUpgrade(invId); };
  document.getElementById('cancelUpgradeBtn').onclick = function() {
    selectedUpgradeId = null;
    panel.style.display = 'none';
    document.querySelectorAll('.upgrade-item').forEach(function(el) { el.classList.remove('selected'); });
  };
}

async function doUpgrade(invId) {
  try {
    const res = await api('/upgrade', { inv_id: invId });
    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);
    if (res.upgraded) {
      toast('Улучшено: ' + res.item.name + '!');
      haptic('rigid');
    } else {
      toast('Не повезло — подарок на месте');
      haptic('light');
    }
    loadUpgrade();
  } catch (e) {
    toast(e.message || 'Ошибка', true);
  }
}
