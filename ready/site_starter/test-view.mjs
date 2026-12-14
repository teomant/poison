import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {project,storageKey} from './scenario-view.mjs';
const root=new URL('../',import.meta.url);
const catalog=['playtest_catalog.json','small_catalog.json','drama_catalog.json','current_catalog.json','release_catalog.json'].flatMap(f=>JSON.parse(readFileSync(new URL(f,root),'utf8')));
let views=0;
for(const c of catalog){
 const s=JSON.parse(readFileSync(new URL(c.path,root),'utf8'));
 const events=[...s.public_events].sort((a,b)=>a.before_dish-b.before_dish);
 const priorTraits=new Map(s.guests.map(g=>[g.id,{...g.public_initial}]));
 const chronology=events.map(event=>({
  beforeDish:event.before_dish,text:event.text,
  changes:event.changes.flatMap(change=>{
   const {guest_id:guestId,field,value:to}=change;
   const traits=priorTraits.get(guestId);
   const from=traits[field]??null;
   traits[field]=to;
   return from===to?[]:[{guestId,field,from,to}];
  }),
 }));
 for(let i=0;i<s.timeline.length;i++){
  const common=project(s,i);views++;
  if(s.prologue)assert.equal(common.prologue,s.prologue);
  assert(!('messages' in common));assert(!('signature' in common));
  assert.equal('orders' in common,common.type==='final');
  if(common.type==='before')assert(!('eaters' in common.current));
  if(common.current){
   const dish=s.dishes.find(d=>d.index===common.current.number);
   assert.deepEqual(common.current.preferences,dish.public_preferences);
   if(dish.public_preferences.interested){
    const sortedGuests=s.guests.map(g=>g.id).sort();
    assert.deepEqual(Object.values(common.current.preferences).flat().sort(),sortedGuests);
    const food=common.preferences.find(f=>f.name===dish.name);
    for(const [category,guests] of Object.entries(common.current.preferences)){
     for(const guest of guests)assert.equal(food.byGuest[guest],category);
    }
   }
  }
  const visible=common.type==='final'?s.dishes.length:common.current?.number??0;
  const served=visible-(common.type==='before'?1:0);
  assert.deepEqual(common.history.map(d=>[d.number,d.eaters]),s.dishes.slice(0,served).map(d=>[d.index,d.eaters]));
  const incomeByStage=s.rules.stage_income_by_stage??Array(s.stage_count).fill(s.rules.stage_income);
  assert.deepEqual(common.budget.incomeByStage,incomeByStage);
  assert.equal(common.budget.income,common.type==='final'?null:incomeByStage[Math.max(0,common.stage-1)]);
  assert.deepEqual(common.guestNumbers,Object.fromEntries(s.guests.map((g,index)=>[g.id,index+1])));
  for(const g of common.guests){assert.equal(g.number,common.guestNumbers[g.id]);const traits={...s.guests.find(x=>x.id===g.id).public_initial};for(const e of events.filter(x=>x.before_dish<=visible))for(const ch of e.changes)if(ch.guest_id===g.id)traits[ch.field]=ch.value;assert.deepEqual(g.traits,traits);}
  assert.deepEqual(common.events,chronology.filter(e=>e.beforeDish<=visible));
  assert(!('source' in common));
  if(common.type==='after')assert.equal(common.current.eaters.length,s.rules.known_eater_count??4);
  assert(common.preferences.every(f=>!('id'in f)));
  if(s.source?.public_menu_mode==='at_dish') { assert.deepEqual(common.preferences.map(f=>f.name).sort(),s.dishes.filter(d=>d.index<=visible).map(d=>d.name).sort()); }
  if(i===0)for(const g of common.guests){assert.deepEqual(g.traits,s.guests.find(x=>x.id===g.id).public_initial);}
  for(let p=1;p<=s.player_count;p++){
   const v=project(s,i,p);views++;const {player,signature,messages,...rest}=v;const {player:_,...base}=common;
   assert.deepEqual(rest,base);assert.equal(signature,s.orders[p-1].signature);
   const at=v.type==='final'?s.dishes.length:v.current?.number??0;
   assert.deepEqual(messages,s.messages.filter(m=>m.actual_recipient===`P${p}`&&m.before_dish<=at).map(m=>({
     beforeDish:m.before_dish,signature:m.signature,text:m.text,...(m.visual_cues?.length?{visualCues:m.visual_cues}:{})
   })));
   assert(messages.every(m=>!('order_id'in m)&&!('actual_recipient'in m)&&!('conditions'in m)));
   assert(messages.every(m=>m.visualCues?.every(c=>m.text.includes(c.phrase))??true));
  }
 }
 assert.notEqual(storageKey(s,1),storageKey(s,null));
}

const release=JSON.parse(readFileSync(new URL('release_catalog.json',root),'utf8'));
for(const entry of release){
 const scenario=JSON.parse(readFileSync(new URL(entry.path,root),'utf8'));
 assert.deepEqual(scenario.rules.stage_income_by_stage,[50,40,30,20],entry.id);
 const starts=scenario.timeline.map((_,step)=>project(scenario,step)).filter(view=>view.atStageStart);
 assert.deepEqual(starts.map(view=>view.budget.income),[50,40,30,20],entry.id);
}
for(const players of [2,3,4,5,6]){
 const control=JSON.parse(readFileSync(new URL(release.find(entry=>entry.player_count===players).path,root),'utf8'));
 for(const income of [[35,35,35,35],[50,40,30,20]]){
  const variant={...control,data_revision:'test-v044',rules:{...control.rules,stage_income:1,stage_income_by_stage:income}};
  const stageStarts=[];
  for(let step=0;step<variant.timeline.length;step++){
   const common=project(variant,step);
   const personal=project(variant,step,1);
   assert.deepEqual(common.budget,personal.budget);
   assert.equal(common.budget.income,common.type==='final'?null:income[Math.max(0,common.stage-1)]);
   if(common.atStageStart)stageStarts.push(common.budget.income);
  }
  assert.deepEqual(stageStarts,income);
  assert.equal(stageStarts.reduce((total,amount)=>total+amount,0),140);
  assert.notEqual(storageKey(variant,1),storageKey(control,1));
 }
}
console.log(JSON.stringify({scenarios:catalog.length,views,passed:true,browserUiTested:false},null,2));
