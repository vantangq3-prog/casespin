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
  const windowEl = document.querySelector('.roulette-window');
  container.style.display = 'block';
  document.getElementById('openCaseBtn').style.display = 'none';

  // Серверный выигрыш всегда вставляем в отдельную целевую ячейку.
  // Все остальные ячейки — только визуальные элементы рулетки.
  const allItems = (state.currentCase.items || []).filter(Boolean);
  const fallbackItems = [
    { name: 'Обычный подарок', rarity: 'common' },
    { name: 'Редкий подарок', rarity: 'rare' },
    { name: 'Эпический подарок', rarity: 'epic' },
    { name: 'Легендарный подарок', rarity: 'legendary' },
  ];
  const pool = allItems.length ? allItems : fallbackItems;
  const targetIndex = 46;
  const items = [];

  for (let i = 0; i < 56; i++) {
    if (i === targetIndex) {
      items.push({ ...wonItem, isWinner: true });
    } else {
      const rnd = pool[Math.floor(Math.random() * pool.length)];
      items.push({
        ...rnd,
        color: rnd.color || state.rarities[rnd.rarity]?.color || '#888',
        isWinner: false
      });
    }
  }

  track.innerHTML = items.map(it => `
    <div class="roulette-item${it.isWinner ? ' roulette-winner' : ''}">
      <div class="rarity-dot" style="background:${it.color || state.rarities[it.rarity]?.color || '#888'}"></div>
      <div class="item-name"></div>
    </div>
  `).join('');

  // Не вставляем названия через HTML: это также защищает разметку от спецсимволов.
  track.querySelectorAll('.roulette-item').forEach((el, i) => {
    el.querySelector('.item-name').textContent = items[i].name || 'Подарок';
  });

  // Сбрасываем старую позицию и измеряем реальные размеры карточек.
  track.style.transition = 'none';
  track.style.transform = 'translate3d(0, 0, 0)';
  track.querySelectorAll('.roulette-item').forEach(el => el.classList.remove('selected'));
  void track.offsetWidth;

  const winnerEl = track.children[targetIndex];
  const windowRect = windowEl.getBoundingClientRect();
  const winnerRect = winnerEl.getBoundingClientRect();
  const offset = winnerRect.left + winnerRect.width / 2
    - (windowRect.left + windowRect.width / 2);

  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));

  track.style.transition = 'transform 6.4s cubic-bezier(0.10, 0.82, 0.18, 1)';
  track.style.transform = `translate3d(-${offset}px, 0, 0)`;

  haptic('heavy');

  // Ждём фактического завершения CSS-перехода, а не угадываем позицию по таймеру.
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
    const fallback = setTimeout(finish, 7000);
    track.addEventListener('transitionend', onEnd);
  });

  winnerEl.classList.add('selected');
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


// ========== UPGRADE (RubUP / MoonUp style) ==========
let upgradeState = {
  multi: 4,
  stakeAmount: 100,
  selectedInvId: null,
  isSpinning: false,
};

const HOUSE_EDGE = 0.08; // 8% house edge like typical upgraders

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

function calcChance(multi) {
  // classic formula: chance ≈ (1 / multi) * (1 - house_edge)
  const raw = 1 / multi;
  const chance = Math.max(0.5, Math.min(95, raw * (1 - HOUSE_EDGE) * 100));
  return Math.round(chance * 10) / 10;
}

function updateUpgradeUI() {
  const multi = upgradeState.multi;
  const chance = calcChance(multi);
  const chanceEl = document.getElementById('chanceValue');
  if (chanceEl) chanceEl.textContent = chance;

  // multi buttons
  document.querySelectorAll('.multi-btn[data-multi]').forEach(btn => {
    const m = btn.dataset.multi;
    btn.classList.toggle('active', String(m) === String(multi));
  });

  const amountDisp = document.getElementById('stakeAmountDisplay');
  if (amountDisp) amountDisp.textContent = upgradeState.stakeAmount;

  const slider = document.getElementById('stakeSlider');
  if (slider) slider.value = upgradeState.stakeAmount;

  // dial label
  const label = document.getElementById('dialLabel');
  if (label) {
    label.textContent = multi ? `×${multi}` : 'Выберите цель';
  }

  // stake body
  const stakeBody = document.getElementById('stakeBody');
  if (stakeBody) {
    if (upgradeState.selectedInvId) {
      const item = state.inventory.find(x => x.id === upgradeState.selectedInvId);
      if (item) {
        stakeBody.innerHTML = `<div class="sel-item-name">${item.item_name}</div><div class="sel-item-price">${upgradeState.stakeAmount} GRAM</div>`;
      }
    } else {
      stakeBody.innerHTML = `<div class="sel-plus">+</div><div class="sel-hint">Выбрать<br>скины или ₽</div>`;
    }
  }

  // target body
  const targetBody = document.getElementById('targetBody');
  if (targetBody) {
    const targetVal = Math.round(upgradeState.stakeAmount * multi);
    targetBody.innerHTML = `<div class="sel-item-name">Цель ×${multi}</div><div class="sel-item-price">${targetVal} GRAM</div>`;
  }

  // button state
  const btn = document.getElementById('doUpgradeBtn');
  const btnText = document.getElementById('upgradeBtnText');
  if (btn && btnText) {
    const canPlay = upgradeState.stakeAmount >= 10 && state.user && state.user.balance >= upgradeState.stakeAmount;
    btn.disabled = !canPlay || upgradeState.isSpinning;
    if (canPlay) {
      btnText.innerHTML = `Улучшить<br><small>шанс ${chance}%</small>`;
    } else {
      btnText.innerHTML = `Улучшить<br><small>недостаточно GRAM</small>`;
    }
  }
}

async function loadUpgrade() {
  await loadInventory();
  buildDialTicks();
  upgradeState.selectedInvId = null;
  upgradeState.stakeAmount = 100;
  upgradeState.multi = 4;
  upgradeState.isSpinning = false;

  // bind multi buttons
  document.querySelectorAll('.multi-btn[data-multi]').forEach(btn => {
    btn.onclick = () => {
      const m = btn.dataset.multi;
      if (m === 'gift') {
        toast('Режим подарков скоро');
        return;
      }
      upgradeState.multi = parseFloat(m) || 4;
      updateUpgradeUI();
      haptic('light');
    };
  });

  const slider = document.getElementById('stakeSlider');
  if (slider) {
    slider.oninput = () => {
      upgradeState.stakeAmount = parseInt(slider.value, 10) || 100;
      updateUpgradeUI();
    };
  }

  const doBtn = document.getElementById('doUpgradeBtn');
  if (doBtn) {
    doBtn.onclick = () => performUpgrade();
  }

  // quick stake from inventory click (optional)
  const stakeCard = document.getElementById('stakeCard');
  if (stakeCard) {
    stakeCard.onclick = () => {
      if (!state.inventory.length) {
        toast('Сначала открой кейс или поставь сумму слайдером');
        return;
      }
      // pick first item as example
      const item = state.inventory[0];
      upgradeState.selectedInvId = item.id;
      upgradeState.stakeAmount = Math.max(10, Math.min(5000, Math.round((state.user?.balance || 100) * 0.2)));
      updateUpgradeUI();
      haptic('light');
    };
  }

  updateUpgradeUI();
}

async function performUpgrade() {
  if (upgradeState.isSpinning) return;
  const amount = upgradeState.stakeAmount;
  const multi = upgradeState.multi;
  if (!state.user || state.user.balance < amount) {
    toast('Недостаточно GRAM', true);
    return;
  }

  upgradeState.isSpinning = true;
  updateUpgradeUI();
  haptic('medium');

  const dial = document.querySelector('.dial');
  if (dial) dial.classList.add('spinning');

  // animate pointer spin
  const pointer = document.getElementById('dialPointer');
  const chance = calcChance(multi);
  const win = Math.random() * 100 < chance;

  // visual spin ~2.5s
  let angle = 0;
  const duration = 2500;
  const start = performance.now();
  const finalAngle = win ? 180 + Math.random() * 40 : 20 + Math.random() * 60; // just visual

  function spinFrame(now) {
    const t = Math.min(1, (now - start) / duration);
    const ease = 1 - Math.pow(1 - t, 3);
    angle = ease * (720 + finalAngle);
    if (pointer) {
      pointer.style.transform = `translateX(-50%) rotate(${angle}deg)`;
      pointer.style.transformOrigin = '50% -110px';
    }
    if (t < 1) {
      requestAnimationFrame(spinFrame);
    } else {
      finishUpgrade(win, amount, multi);
    }
  }
  requestAnimationFrame(spinFrame);
}

async function finishUpgrade(win, amount, multi) {
  try {
    // call backend — we send amount + multi; backend will deduct and decide
    const res = await api('/upgrade_balance', {
      amount: amount,
      multi: multi,
      inv_id: upgradeState.selectedInvId || 0
    });

    state.user.balance = res.new_balance;
    updateBalanceUI(res.new_balance);

    if (res.win) {
      toast(`🎉 Выигрыш! +${res.payout} GRAM (×${multi})`);
      haptic('rigid');
    } else {
      toast('Не повезло — ставка сгорела');
      haptic('light');
    }
  } catch (e) {
    // fallback local if endpoint not ready yet
    if (win) {
      const payout = Math.round(amount * multi);
      try {
        // try old endpoint or just update UI optimistically
        toast(`🎉 Выигрыш! +${payout} GRAM`);
        state.user.balance = (state.user.balance - amount) + payout;
        updateBalanceUI(state.user.balance);
      } catch (_) {}
    } else {
      state.user.balance = Math.max(0, state.user.balance - amount);
      updateBalanceUI(state.user.balance);
      toast('Не повезло — ставка сгорела');
    }
  }

  upgradeState.isSpinning = false;
  const dial = document.querySelector('.dial');
  if (dial) dial.classList.remove('spinning');
  const pointer = document.getElementById('dialPointer');
  if (pointer) {
    pointer.style.transform = 'translateX(-50%)';
    pointer.style.transformOrigin = '';
  }
  updateUpgradeUI();
  loadInventory();
}
