// Pure presentation projection; no game engine, auction state, or hidden-action storage.
// Raw JSON is available in the browser: trusted tabletop use only.
export function project(s, step, player = null) {
  if (!Number.isInteger(step) || step < 0 || step >= s.timeline.length) throw new RangeError('Invalid step');
  if (player !== null && (!Number.isInteger(player) || player < 1 || player > s.player_count)) throw new RangeError('Invalid player');
  const pid = player === null ? null : `P${player}`;
  const node = s.timeline[step];
  const current = s.dishes.find(d => d.id === node.dish_id) ?? null;
  const visibleThrough = node.type === 'final' ? s.dishes.length : current?.index ?? 0;
  const consumedThrough = node.type === 'before' ? visibleThrough - 1 : visibleThrough;
  const names = Object.fromEntries(s.guests.map(g => [g.id,g.name]));
  const guests = s.guests.map((g, index) => ({
    id:g.id,number:index+1,name:g.name,title:g.title,portrait_key:g.portrait_key,traits:{...g.public_initial},
  }));
  const traitsByGuest = new Map(guests.map(g => [g.id,g.traits]));
  const events = s.public_events.filter(e => e.before_dish <= visibleThrough).sort((a,b) => a.before_dish-b.before_dish).map(event => {
    const changes = [];
    for (const {guest_id:guestId,field,value:to} of event.changes) {
      const traits = traitsByGuest.get(guestId);
      const from = traits[field] ?? null;
      traits[field] = to;
      if (from !== to) changes.push({guestId,field,from,to});
    }
    return {beforeDish:event.before_dish,text:event.text,changes};
  });
  const guestNumbers = Object.fromEntries(guests.map(g => [g.id,g.number]));
  // Sort alphabetically; raw food IDs and original menu order must not be exposed.
  const visibleFoods = s.source?.public_menu_mode === 'at_dish' ? s.food_catalog.filter(f => s.dishes.some(d => d.food_id===f.id && d.index<=visibleThrough)) : s.food_catalog;
  const preferences = visibleFoods.map(f => ({name:f.name,byGuest:Object.fromEntries(s.guests.map(g => [g.id,g.preferences[f.id]]))})).sort((a,b)=>a.name.localeCompare(b.name,'ru'));
  const mapDish = (d, revealed) => ({number:d.index,stage:d.stage,name:d.name,slots:d.auction_slots,exclusiveAllowed:!!d.exclusive_allowed,preferences:structuredClone(d.public_preferences),...(revealed?{eaters:[...d.eaters]}:{})});
  const stage = current?.stage ?? (node.type==='final'?s.stage_count:0);
  const atStageStart = node.type==='before' && current.index===1+s.rules.stage_lengths.slice(0,stage-1).reduce((a,b)=>a+b,0);
  const incomeByStage = [...(s.rules.stage_income_by_stage ?? Array(s.stage_count).fill(s.rules.stage_income))];
  return {
    id:s.id,title:s.title,...(s.prologue?{prologue:s.prologue}:{}),playerCount:s.player_count,player,step,totalSteps:s.timeline.length,type:node.type,
    stage,stageCount:s.stage_count,stageLengths:[...s.rules.stage_lengths],stageSlots:[...s.rules.stage_slots],
    atStageStart, budget:{startingMoney:s.rules.starting_money,income:node.type==='final'?null:incomeByStage[Math.max(0,stage-1)],incomeByStage,carryLimit:s.rules.carry_limit,policy:s.rules.budget_policy,tiebreak:s.rules.tiebreak},
    threshold:s.rules.death_threshold,hurtThreshold:s.rules.hurt_threshold,knownEaterCount:s.rules.known_eater_count??4,
    guests,preferences,names,guestNumbers,events,
    current:current?mapDish(current,node.type==='after'):null,
    history:s.dishes.filter(d=>d.index<=consumedThrough).map(d=>mapDish(d,true)),
    ...(pid?{signature:s.orders.find(o=>o.id===pid).signature, messages:s.messages.filter(m=>m.actual_recipient===pid&&m.before_dish<=visibleThrough).map(m=>({
      beforeDish:m.before_dish,signature:m.signature,text:m.text,
      ...(m.visual_cues?.length?{visualCues:structuredClone(m.visual_cues)}:{})
    }))}:{}),
    ...(node.type==='final'?{orders:s.orders.map(o=>({player:Number(o.id.slice(1)),signature:o.signature,roles:Object.fromEntries(Object.entries(o.roles).map(([k,g])=>[k,{id:g,name:names[g]}])),motivation:o.motivation}))}:{})
  };
}
export function storageKey(s, player) {
  const revision = s.data_revision ? `:${s.data_revision}` : '';
  return `banquet:${s.schema_version}:${s.id}:${player??'common'}${revision}`;
}
