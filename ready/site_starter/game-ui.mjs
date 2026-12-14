function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function letterClues(parent, text, cues, assets) {
  if (!cues.length) {
    parent.append(document.createTextNode(text));
    return;
  }
  const byPhrase = new Map(cues.map(cue => [cue.phrase, cue]));
  const phrases = [...byPhrase.keys()].sort((a, b) => b.length - a.length);
  const escaped = phrases.map(phrase => phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const pattern = new RegExp('(' + escaped.join('|') + ')', 'gu');
  for (const part of text.split(pattern)) {
    const cue = byPhrase.get(part);
    const mark = cue && letterMark(assets, cue);
    if (!mark) {
      parent.append(document.createTextNode(part));
      continue;
    }
    const lastWord = part.lastIndexOf(' ') + 1;
    const decorated = element('span', undefined, 'letter-clue');
    decorated.append(document.createTextNode(part.slice(lastWord)), mark);
    parent.append(document.createTextNode(part.slice(0, lastWord)), decorated);
  }
}

function appendMarkup(parent, text, cues, assets) {
  for (const part of text.split(/(\*\*[^*\n]+\*\*|\*[^*\n]+\*)/u)) {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      const strong = element('strong');
      letterClues(strong, part.slice(2, -2), cues, assets);
      parent.append(strong);
    } else if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      parent.append(element('em', part.slice(1, -1)));
    } else {
      parent.append(document.createTextNode(part));
    }
  }
}

function richText(text, cues = [], assets) {
  const content = element('div', undefined, 'prose');
  for (const line of text.split(/\n\n+/u)) {
    const paragraph = element('p');
    appendMarkup(paragraph, line, cues, assets);
    content.append(paragraph);
  }
  return content;
}

function section(title, className = '') {
  const card = element('section', undefined, `panel ${className}`);
  card.append(element('h2', title));
  return card;
}

const traitLabels = {
  robe: 'Наряд',
  banner: 'Знамя',
  item: 'Предмет',
  emblem: 'Эмблема',
  jewel: 'Украшение',
  hat: 'Головной убор',
  relationship: 'Связь',
};

const roleLabels = {
  patron: 'Наниматель',
  main: 'Главная цель',
  side1: 'Первая второстепенная цель',
  side2: 'Вторая второстепенная цель',
  ally: 'Союзник нанимателя',
};

export function dishCount(view) {
  return view.stageLengths.reduce((total, length) => total + length, 0);
}

function guestName(view, id) {
  return `№ ${view.guestNumbers[id]} ${view.names[id]}`;
}

function guestList(view, ids) {
  return ids.map(id => guestName(view, id)).join(', ') || '—';
}

function budgetPolicy(view) {
  const limit = view.budget.carryLimit;
  if (limit === 0) return 'Перед новой выдачей верните остаток нанимателю.';
  if (Number.isFinite(limit)) return `Перед новой выдачей оставьте до ${limit} монет. Остальное верните нанимателю.`;
  return 'Остаток переносится полностью.';
}

function briefing(view) {
  const card = section('Перед первой подачей', 'phase-panel');
  card.append(
    element('p', view.prologue),
    element('p', `За столом ${view.playerCount} игроков. В зале ${view.guests.length} гостей. В меню ${dishCount(view)} блюд на ${view.stageCount} стадии.`),
    element('p', `Выдачи по стадиям · ${view.budget.incomeByStage.join(' / ')} монет на игрока. ${budgetPolicy(view)}`, 'income-schedule'),
    element('p', `При финальном подсчёте сумма от ${view.hurtThreshold} означает ранение, от ${view.threshold} — гибель гостя.`),
  );
  return card;
}

function traitSwatch(assets, field, value) {
  const color = assets.swatches?.[field]?.[value];
  if (!color) return null;
  const swatch = element('span', undefined, 'trait-swatch');
  swatch.style.backgroundColor = color;
  swatch.dataset.colorField = field;
  swatch.setAttribute('aria-hidden', 'true');
  return swatch;
}

function letterMark(assets, {field, value}) {
  let mark = traitSwatch(assets, field, value);
  if (field === 'emblem') {
    const path = assets.layers.emblem?.[value];
    if (!path) return null;
    mark = element('img', undefined, 'letter-emblem');
    mark.src = new URL('./assets/' + path, import.meta.url);
    mark.alt = '';
    mark.setAttribute('aria-hidden', 'true');
  }
  if (mark) {
    mark.classList.add('letter-clue-icon');
    mark.dataset.cueField = field;
    mark.dataset.cueValue = value;
  }
  return mark;
}

function guestTraits(publicTraits, assets) {
  const list = element('dl', undefined, 'traits');
  list.setAttribute('aria-label', 'Видимые признаки');
  const keys = new Set([...Object.keys(traitLabels), ...Object.keys(publicTraits)]);
  for (const key of keys) {
    if (key === 'seat' || !Object.hasOwn(publicTraits, key)) continue;
    const value = publicTraits[key];
    const row = element('div', undefined, 'trait');
    row.dataset.trait = key;
    const label = traitLabels[key] ?? key;
    row.title = `${label} · ${value}`;
    const description = element('dd');
    const swatch = traitSwatch(assets, key, value);
    if (swatch) description.append(swatch);
    const shortened = key === 'hat' && value === 'без головного убора' ? 'без убора' : value;
    description.append(element('span', shortened));
    row.append(element('dt', label, 'visually-hidden'), description);
    list.append(row);
  }
  return list;
}

function guestsPanel(view, assets) {
  const card = section('Гости пира', 'guests-panel');
  const list = element('ul', undefined, 'guest-grid');
  list.style.setProperty('--guest-columns', Math.ceil(view.guests.length / 2));
  const auctionInfo = view.type === 'before'
    ? new Map(Object.entries(view.current.preferences).flatMap(([key, ids]) => ids.map(id => [id, key])))
    : new Map();
  const ordered = [...view.guests].sort((a, b) => (a.traits.seat ?? Infinity) - (b.traits.seat ?? Infinity));
  for (const guest of ordered) {
    const item = element('li', undefined, 'guest');
    const portrait = element('div', undefined, 'portrait');
    for (const layer of assets.layer_order) {
      const value = layer === 'face' ? guest.portrait_key : guest.traits[layer];
      const path = assets.layers[layer]?.[value];
      if (!path) continue;
      const img = element('img');
      img.alt = '';
      img.src = new URL(`./assets/${path}`, import.meta.url);
      img.dataset.layer = layer;
      portrait.append(img);
    }
    const name = element('h3');
    name.setAttribute('aria-label', `Гость № ${guest.number}, ${guest.name}`);
    name.append(element('span', String(guest.number), 'guest-number'), element('span', guest.name));
    const profile = element('details', undefined, 'guest-profile');
    const profileName = element('summary', undefined, 'guest-profile-name');
    profileName.append(name);
    profile.append(profileName, element('p', guest.title, 'guest-title'));
    item.dataset.guest = guest.id;
    item.append(portrait, profile);
    const tags = element('div', undefined, 'guest-tags');
    if (guest.traits.seat !== undefined) {
      tags.append(element('span', `Место ${guest.traits.seat}`, 'guest-seat'));
    }
    const category = auctionInfo.get(guest.id);
    if (category) tags.append(preferenceBadge(category));
    if (tags.childElementCount) item.append(tags);
    const traits = guestTraits(guest.traits, assets);
    if (traits.childElementCount) item.append(traits);
    list.append(item);
  }
  card.append(list);
  return card;
}

const preferences = {
  love: {label: 'Любит', mark: '✓'},
  interested: {label: 'Заинтересован', mark: '↗'},
  neutral: {label: 'Безразличен', mark: '–'},
  dislike: {label: 'Не любит', mark: '×'},
};

function preferenceBadge(category) {
  const {label, mark} = preferences[category];
  const badge = element('span', undefined, `preference-badge ${category}`);
  badge.dataset.preference = category;
  const icon = element('span', mark, 'preference-mark');
  icon.setAttribute('aria-hidden', 'true');
  badge.append(icon, document.createTextNode(label));
  return badge;
}

function course(view) {
  const dish = view.current;
  const before = view.type === 'before';
  const card = section(dish.name, 'phase-panel course-panel');
  const status = element('p', `Подача № ${dish.number} · ${before ? 'Перед торгами' : 'Завершена'}`, 'eyebrow');
  card.prepend(status);
  if (before) {
    const auction = element('div', undefined, 'auction');
    const markers = element('span', undefined, 'slot-markers');
    markers.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < dish.slots; i++) markers.append(element('i'));
    auction.append(markers, element('strong', `Мест на аукционе: ${dish.slots}`));
    if (dish.exclusiveAllowed) auction.append(element('span', 'Можно сделать две отдельные ставки.', 'auction-note'));
    card.append(auction);
    if (view.atStageStart) {
      card.append(element('p', `Начало стадии. Каждый игрок получает ${view.budget.income} монет.`, 'stage-notice'));
    }
    const groups = element('dl', undefined, 'preference-groups');
    groups.setAttribute('aria-label', 'Известные предпочтения');
    for (const key of Object.keys(preferences)) {
      if (!Object.hasOwn(dish.preferences, key)) continue;
      const group = element('div', undefined, `preference ${key}`);
      const title = element('dt');
      title.append(preferenceBadge(key));
      group.append(title, element('dd', guestList(view, dish.preferences[key])));
      groups.append(group);
    }
    const known = dish.preferences.love.length;
    const unknown = view.guests.length - known - dish.preferences.dislike.length;
    const remaining = view.knownEaterCount - known;
    const forecast = element('p', undefined, 'course-note course-forecast');
    forecast.append(element('strong', `Известны едоки: ${known} из ${view.knownEaterCount}.`));
    if (remaining > 0) forecast.append(document.createTextNode(` Ещё попробуют: ${remaining} из ${unknown} гостей с неясным участием.`));
    card.append(groups, forecast);
  } else {
    const eaters = element('p', undefined, 'eaters');
    eaters.append(element('strong', 'Гости, которые ели'), document.createTextNode(guestList(view, dish.eaters)));
    card.append(eaters);
  }
  return card;
}

function publicEvents(view) {
  const card = section('События пира', 'events-panel');
  if (!view.events.length) {
    card.append(element('p', 'Событий пока нет.', 'muted'));
    return card;
  }
  const events = element('ol', undefined, 'event-list');
  const latestFirst = [...view.events].sort((a, b) => b.beforeDish - a.beforeDish);
  for (const event of latestFirst) {
    const item = element('li');
    item.append(element('span', `Перед подачей № ${event.beforeDish}`, 'eyebrow'), richText(event.text));
    if (event.changes.length) {
      const deltas = element('ul', undefined, 'event-changes');
      deltas.setAttribute('aria-label', 'Изменения у гостей');
      for (const {guestId, field, from, to} of event.changes) {
        const row = element('li', undefined, 'event-change');
        const guest = element('strong', `Гость № ${view.guestNumbers[guestId]}`);
        guest.title = view.names[guestId];
        const label = field === 'seat' ? 'Место' : (traitLabels[field] ?? field);
        const value = field === 'seat' ? n => `№ ${n}` : String;
        const delta = from === null ? `Открылось · ${value(to)}` : `${value(from)} → ${value(to)}`;
        row.append(guest, element('span', label, 'event-change-field'), element('span', delta, 'event-change-values'));
        deltas.append(row);
      }
      item.append(deltas);
    }
    events.append(item);
  }
  card.append(events);
  return card;
}

function dishHistory(view) {
  const card = section('Поданные блюда', 'dishes-panel');
  if (!view.history.length) {
    card.append(element('p', 'Подач пока не было.', 'muted'));
    return card;
  }
  card.append(element('p', 'Номера гостей, которые ели каждое блюдо.', 'muted'));
  const history = element('ol', undefined, 'history-list');
  for (const dish of [...view.history].reverse()) {
    const item = element('li');
    const diners = element('ul', undefined, 'history-diners');
    diners.setAttribute('aria-label', 'Гости, которые ели');
    const sorted = [...dish.eaters].sort((a, b) => view.guestNumbers[a] - view.guestNumbers[b]);
    for (const id of sorted) {
      const diner = element('li', String(view.guestNumbers[id]));
      diner.title = guestName(view, id);
      diners.append(diner);
    }
    item.append(element('strong', `${dish.number}. ${dish.name}`), diners);
    history.append(item);
  }
  card.append(history);
  return card;
}

function finalOrders(view) {
  const card = section('Заказы раскрыты', 'phase-panel');
  card.append(element('p', 'Раскройте тайные действия, сложите эффекты по гостям и подсчитайте очки по правилам.'));
  const example = element('a', 'Пример ручного подсчёта');
  example.href = './rules.html#score-example';
  example.target = '_blank';
  example.rel = 'noopener';
  const help = element('p');
  help.append(example);
  card.append(help);
  const list = element('div', undefined, 'order-grid');
  for (const order of view.orders) {
    const item = element('article', undefined, 'order');
    const seal = element('em', `Печать «${order.signature}»`);
    item.append(element('h3', `Игрок № ${order.player}`), seal);
    const roles = element('dl');
    for (const [key, label] of Object.entries(roleLabels)) {
      const role = order.roles[key];
      if (!role) continue;
      const pair = element('div');
      pair.append(element('dt', label), element('dd', guestName(view, role.id)));
      roles.append(pair);
    }
    item.append(roles);
    if (order.motivation) {
      const story = element('details');
      story.append(element('summary', 'Мотив нанимателя'), richText(order.motivation));
      item.append(story);
    }
    list.append(item);
  }
  card.append(list);
  return card;
}

export function renderFeast(view, assets) {
  const fragment = document.createDocumentFragment();
  const intro = element('details', undefined, 'prologue');
  if (view.type !== 'briefing') {
    intro.append(element('summary', 'Пролог'), element('p', view.prologue));
  }
  const guests = guestsPanel(view, assets);
  const events = publicEvents(view);
  const history = dishHistory(view);
  if (view.current) {
    const layout = element('div', undefined, 'feast-layout');
    const current = course(view);
    current.append(intro);
    layout.append(current, guests, events, history);
    fragment.append(layout);
  } else {
    const supporting = element('div', undefined, 'history-grid');
    if (view.type === 'final') {
      supporting.append(history, events);
      fragment.append(intro, finalOrders(view), supporting, guests);
    } else {
      supporting.append(events, history);
      fragment.append(briefing(view), guests, supporting);
    }
  }
  return fragment;
}

export function renderLetters(view, assets) {
  const fragment = document.createDocumentFragment();
  if (view.player === null) return fragment;
  const post = section('Твоя переписка', 'letters-heading');
  post.append(element('em', `Твоя печать: «${view.signature}»`));
  if (!view.messages.length) post.append(element('p', 'Первое письмо придёт перед первой подачей.', 'muted'));
  fragment.append(post);

  for (const message of [...view.messages].reverse()) {
    const letter = element('article', undefined, 'letter');
    const seal = element('footer', undefined, 'letter-signature');
    const stamp = element('img');
    stamp.alt = '';
    stamp.src = new URL('./seal.svg', import.meta.url);
    stamp.width = 34;
    stamp.height = 34;
    seal.append(element('em', `Печать «${message.signature}»`), stamp);
    const heading = message.beforeDish === 1 ? 'Начало пира' : `К подаче №${message.beforeDish}`;
    letter.append(element('h3', heading, 'eyebrow'), richText(message.text, message.visualCues, assets), seal);
    fragment.append(letter);
  }
  return fragment;
}
