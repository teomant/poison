import {project, storageKey} from './scenario-view.mjs';
import {dishCount, renderFeast, renderLetters} from './game-ui.mjs';

const $ = id => document.getElementById(id);
const scope = `banquet:${new URL('./', import.meta.url).pathname}:`;
const settingsKey = `${scope}settings`;
const views = ['feast', 'letters'];

let catalog;
let assets;
let selected;
let game = null;
let loading = false;
let pendingConfirmation;
const memoryStorage = new Map();

function read(key) {
  try {
    return memoryStorage.get(key) ?? JSON.parse(localStorage.getItem(key));
  } catch {
    return memoryStorage.get(key) ?? null;
  }
}

function store(key, value) {
  memoryStorage.set(key, value);
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    $('storage-notice').hidden = false;
  }
}

function progressKey(entry, player) {
  return scope + storageKey(entry, player);
}

function getProgress(entry, player) {
  return read(progressKey(entry, player));
}

function activePlayer() {
  return document.querySelector('input[name="screen"]:checked').value === 'common' ? null : Number($('player-number').value);
}

function saveSettings(active) {
  store(settingsKey, {id: selected.id, player: activePlayer(), active});
}

async function fetchJson(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function updateOpenButton() {
  const hasProgress = getProgress(selected, activePlayer())?.step > 0;
  $('open-scenario').textContent = hasProgress ? 'Продолжить пир' : 'Открыть пир';
  $('restart-scenario').hidden = !hasProgress;
}

function updateScreenChoice(player = activePlayer()) {
  document.querySelector(`input[name="screen"][value="${player === null ? 'common' : 'personal'}"]`).checked = true;
  $('player-field').hidden = player === null;
  if (player !== null) {
    $('player-number').value = Number.isInteger(player) && player >= 1 && player <= selected.player_count ? player : 1;
  }
  updateOpenButton();
}

function setScenario(entry, player = activePlayer()) {
  selected = entry;
  document.querySelector(`input[name="table-size"][value="${entry.player_count}"]`).checked = true;
  $('scenario-title').textContent = entry.title;
  $('scenario-prologue').textContent = entry.prologue;
  $('copy-code').textContent = entry.id;
  $('copy-status').textContent = '';
  $('scenario-code').value = '';
  showError('code-error');
  showError('open-error');

  const options = Array.from({length: entry.player_count}, (_, index) => new Option(`Игрок № ${index + 1}`, index + 1));
  $('player-number').replaceChildren(...options);
  updateScreenChoice(player);
  saveSettings(false);
}

function chooseRandom(players) {
  const group = catalog.filter(entry => entry.player_count === players);
  const alternatives = group.filter(entry => entry.id !== selected?.id);
  const candidates = alternatives.length ? alternatives : group;
  setScenario(candidates[Math.floor(Math.random() * candidates.length)]);
}

function showError(id, message = '') {
  $(id).hidden = !message;
  $(id).textContent = message;
  if (id === 'code-error') $('scenario-code').setAttribute('aria-invalid', String(Boolean(message)));
}

function findCode() {
  const code = $('scenario-code').value.trim().toUpperCase();
  const entry = catalog.find(item => item.id === code);
  if (!entry) {
    showError('code-error', code ? 'Сценария с таким кодом нет в игровом каталоге.' : 'Введите код сценария.');
    $('scenario-code').focus();
    return false;
  }
  setScenario(entry);
  return true;
}

function populateTableSizes() {
  const sizes = [...new Set(catalog.map(entry => entry.player_count))].sort((a, b) => a - b);
  for (const size of sizes) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'radio';
    input.name = 'table-size';
    input.value = size;
    input.setAttribute('aria-label', `Игроков: ${size}`);
    const number = document.createElement('span');
    number.textContent = size;
    label.append(input, number);
    $('table-size').append(label);
  }
}

function updateTab(view) {
  const personal = view.player !== null;
  const tab = personal ? game.tab : 'feast';
  $('game-tabs').hidden = !personal;
  $('feast-panel').hidden = tab !== 'feast';
  $('letters-panel').hidden = tab !== 'letters';
  if (personal) {
    $('feast-panel').setAttribute('role', 'tabpanel');
    $('feast-panel').setAttribute('aria-labelledby', 'tab-feast');
  } else {
    $('feast-panel').removeAttribute('role');
    $('feast-panel').removeAttribute('aria-labelledby');
  }
  for (const name of views) {
    const button = $(`tab-${name}`);
    button.setAttribute('aria-selected', name === tab);
    button.tabIndex = name === tab ? 0 : -1;
  }
  const count = view.messages?.length ?? 0;
  $('letter-count').textContent = count;
  $('letter-count').hidden = count === 0;
  $('tab-letters').setAttribute('aria-label', count ? `Письма, получено ${count}` : 'Письма');
}

function renderStep() {
  const {scenario, step, player, tab} = game;
  const view = project(scenario, step, player);
  game.view = view;
  $('game-title').textContent = view.title;
  $('game-mode').textContent = player === null ? 'Общий экран' : `Игрок № ${player}`;
  $('game-copy-status').textContent = '';
  const phase = view.current
    ? `Стадия ${view.stage} из ${view.stageCount} · Блюдо ${view.current.number} из ${dishCount(view)}`
    : view.type === 'final' ? 'Финал пира' : 'Подготовка';
  $('game-heading-detail').textContent = phase;
  $('step-status').textContent = `Шаг ${step + 1} из ${view.totalSteps}`;
  $('previous-step').disabled = step === 0;
  $('next-step').disabled = step === view.totalSteps - 1;
  $('feast-panel').replaceChildren(renderFeast(view, assets));
  $('letters-panel').replaceChildren(renderLetters(view, assets));
  updateTab(view);
  store(progressKey(scenario, player), {step, tab});
}

async function openGame(restart = false) {
  if (loading) return;
  const entry = selected;
  const player = activePlayer();
  loading = true;
  $('open-scenario').disabled = true;
  showError('open-error');
  try {
    const scenario = await fetchJson(entry.path);
    if (scenario.id !== entry.id || scenario.player_count !== entry.player_count || scenario.schema_version !== entry.schema_version || scenario.data_revision !== entry.data_revision) {
      throw new Error('Сценарий не соответствует каталогу');
    }
    if (selected !== entry || activePlayer() !== player) return;
    const saved = restart ? null : getProgress(scenario, player);
    const step = Number.isInteger(saved?.step) && saved.step >= 0 && saved.step < scenario.timeline.length ? saved.step : 0;
    game = {scenario, player, step, tab: player !== null && saved?.tab === 'letters' ? 'letters' : 'feast'};
    $('game-code').value = scenario.id;
    $('game-code').size = scenario.id.length + 1;
    $('feast-panel').replaceChildren();
    renderStep();
    $('setup').hidden = true;
    $('game').hidden = false;
    $('game-footer').hidden = false;
    const url = new URL(location.href);
    if (url.searchParams.has('code') && url.searchParams.get('code')?.toUpperCase() !== entry.id) {
      url.searchParams.delete('code');
      history.replaceState(null, '', url);
    }
    saveSettings(true);
    window.scrollTo(0, 0);
    $('game-title').focus({preventScroll: true});
  } catch {
    game = null;
    saveSettings(false);
    showError('open-error', 'Не удалось открыть сценарий. Проверьте соединение и попробуйте снова.');
  } finally {
    loading = false;
    $('open-scenario').disabled = false;
  }
}

function setupScreen() {
  game = null;
  $('game').hidden = true;
  $('game-footer').hidden = true;
  $('feast-panel').replaceChildren();
  $('letters-panel').replaceChildren();
  $('letter-count').textContent = '';
  $('setup').hidden = false;
  updateOpenButton();
  saveSettings(false);
  window.scrollTo(0, 0);
  $('setup-title').focus({preventScroll: true});
}

function confirm(title, message, acceptLabel, action) {
  $('confirmation-title').textContent = title;
  $('confirmation-text').textContent = message;
  $('confirmation-accept').textContent = acceptLabel;
  const dialog = $('confirmation');
  dialog.returnValue = '';
  pendingConfirmation = action;
  dialog.showModal();
}

function nextStep() {
  const view = game.view;
  if (game.step >= view.totalSteps - 1) return;
  if (view.type === 'before') {
    confirm('Завершить торги?', 'Победители должны записать тайные действия. После подтверждения все увидят, кто попробовал блюдо.', 'Открыть подачу', () => moveStep(1));
  } else if (view.step === view.totalSteps - 2) {
    confirm('Открыть финал?', 'После подтверждения станут видны заказы всех игроков.', 'Открыть заказы', () => moveStep(1));
  } else {
    confirm('Перейти к следующей подаче?', 'Сверьте номер шага с остальными игроками. Следующий шаг откроет сведения для очередных торгов.', 'Перейти', () => moveStep(1));
  }
}

function moveStep(change) {
  game.step += change;
  renderStep();
  window.scrollTo(0, 0);
  $('game-title').focus({preventScroll: true});
}

function setTab(tab, focus = false) {
  if (game.player === null) return;
  game.tab = tab;
  updateTab(game.view);
  store(progressKey(game.scenario, game.player), {step: game.step, tab});
  if (focus) $(`tab-${tab}`).focus();
}

async function copyScenarioCode(code, field, status) {
  try {
    await navigator.clipboard.writeText(code);
    status.textContent = 'Код скопирован.';
  } catch {
    if (field.closest('[hidden]')) return;
    field.value = code;
    field.focus({preventScroll: true});
    field.select();
    status.textContent = 'Код выделен. Скопируйте его вручную.';
  }
}

function registerEvents() {
  $('table-size').addEventListener('change', event => chooseRandom(Number(event.target.value)));
  $('random-scenario').addEventListener('click', () => chooseRandom(selected.player_count));
  $('scenario-code').addEventListener('input', () => showError('code-error'));
  $('code-form').addEventListener('submit', event => {
    event.preventDefault();
    findCode();
  });
  document.querySelector('.screen-choice').addEventListener('change', () => {
    updateScreenChoice();
    saveSettings(false);
  });
  $('player-number').addEventListener('change', () => {
    updateOpenButton();
    saveSettings(false);
  });
  $('open-scenario').addEventListener('click', () => {
    if (!$('scenario-code').value.trim() || findCode()) openGame();
  });
  $('restart-scenario').addEventListener('click', () => {
    if ($('scenario-code').value.trim() && !findCode()) return;
    confirm('Начать сценарий заново?', 'Этот экран вернётся к первому шагу.', 'Начать заново', () => openGame(true));
  });
  $('copy-code').addEventListener('click', () => copyScenarioCode(selected.id, $('scenario-code'), $('copy-status')));
  $('copy-game-code').addEventListener('click', () => copyScenarioCode(game.scenario.id, $('game-code'), $('game-copy-status')));
  $('back-to-setup').addEventListener('click', setupScreen);
  document.querySelector('.brand').addEventListener('click', event => {
    if (!game || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setupScreen();
  });
  $('previous-step').addEventListener('click', () => moveStep(-1));
  $('next-step').addEventListener('click', nextStep);
  $('confirmation').addEventListener('close', () => {
    const action = pendingConfirmation;
    pendingConfirmation = null;
    if ($('confirmation').returnValue === 'confirm') action?.();
  });
  for (const tab of views) $(`tab-${tab}`).addEventListener('click', () => setTab(tab));
  $('game-tabs').addEventListener('keydown', event => {
    const target = {Home: 'feast', End: 'letters', ArrowRight: game.tab === 'feast' ? 'letters' : 'feast', ArrowLeft: game.tab === 'feast' ? 'letters' : 'feast'}[event.key];
    if (!target) return;
    event.preventDefault();
    setTab(target, true);
  });
}

async function start() {
  try {
    [catalog, assets] = await Promise.all([fetchJson('./release_catalog.json'), fetchJson('./assets/manifest.json')]);
    const saved = read(settingsKey);
    const code = new URL(location.href).searchParams.get('code')?.trim().toUpperCase();
    const linked = catalog.find(item => item.id === code);
    const remembered = catalog.find(item => item.id === saved?.id);
    const entry = linked ?? remembered ?? catalog.find(item => item.player_count === 4) ?? catalog[0];
    if (!entry) throw new Error('Пустой каталог');
    populateTableSizes();
    registerEvents();
    setScenario(entry, entry === remembered ? saved.player : null);
    $('setup').hidden = false;
    $('status').hidden = true;
    if (code && !linked) {
      $('scenario-code').value = code;
      showError('code-error', 'Сценария с таким кодом нет в игровом каталоге.');
    } else if (entry === remembered && saved.active) {
      await openGame();
    }
  } catch {
    $('status').textContent = 'Не удалось загрузить каталог. Обновите страницу или попробуйте позже.';
  }
}

start();
