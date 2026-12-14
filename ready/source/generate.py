import json, random, itertools, pathlib, collections, sys
from content import *
from extra_templates import EAT_FACTS
from build_letters import T, NAMES, SEALS
from build_letters import TRAITS, REVEALS, enrich
from test_visual import sample, infer, ROLES, G
ROOT=pathlib.Path(__file__).resolve().parent.parent

def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def matchings(g):
    if not g: yield [];return
    a,*rest=g
    for b in rest:
        for tail in matchings([x for x in rest if x!=b]):yield [(a,b)]+tail

def generate(s,i):
    r=random.Random(789000+s['seed']*31+s['feature_count']); n=s['players']; names=s['guest_names']; h=s['hidden_until_stage_2']; g=list(G)
    # K6 round robin: four disjoint perfect matchings of five.
    ring=g[:];r.shuffle(ring); matches=[]
    for _ in range(5):
        matches.append([(ring[j],ring[5-j]) for j in range(3)]);ring=[ring[0],ring[-1],*ring[1:-1]]
    r.shuffle(matches); matches=matches[:4]
    allfood=r.sample(FOODS,16); r.shuffle(allfood); catalog=[{'id':f'F{j+1:02}','name':v} for j,v in enumerate(allfood)]
    menu=r.sample(catalog,12); unused=[f for f in catalog if f not in menu]; dishes=[]; preferences={x:{} for x in g}
    for stage,pairs in enumerate(matches,1):
        r.shuffle(pairs); doubles=set(r.sample(range(3),[0,1,1,2][stage-1]))
        clear_index=r.randrange(3)
        for k,pair in enumerate(pairs):
            index=(stage-1)*3+k+1;food=menu[index-1]; eaters=sorted(set(g)-set(pair)); loves=r.sample(eaters,2); dislikes=list(pair) if k==clear_index else []
            for x in g: preferences[x][food['id']]='love' if x in loves else 'dislike' if x in dislikes else 'neutral'
            dishes.append({'id':f'D{index:02}','food_id':food['id'],'name':food['name'],'stage':stage,'index':index,'auction_slots':1+int(k in doubles),'eaters':eaters,'public_preferences':{'love':sorted(loves),'neutral':sorted(set(g)-set(loves)-set(dislikes)),'dislike':sorted(dislikes)}})
    for f in unused:
        shuffled=r.sample(g,6)
        for x in g:preferences[x][f['id']]='love' if x in shuffled[:2] else 'dislike' if x in shuffled[2:4] else 'neutral'
    titles=r.sample(TITLES,6); seat=r.sample(range(1,7),6); portraits=r.sample(list('abcdef'),6)
    guests=[{'id':x,'name':names[x],'title':titles[j],'portrait_key':portraits[j],'public_initial':{'seat':seat[j],**{k:v for k,v in s['visual'][x].items() if k!=h}},'hidden_initial':{h:s['visual'][x][h]},'preferences':preferences[x]} for j,x in enumerate(g)]
    a,b=r.sample(g,2);c,d=r.sample(g,2)
    events=[{'id':'E1','before_dish':1,'text':r.choice(EVENT_START),'changes':[]}, {'id':'E2','before_dish':4,'text':REVEALS[h],'changes':[{'guest_id':x,'field':h,'value':s['visual'][x][h]} for x in g]}, {'id':'E3','before_dish':6,'text':r.choice(EVENT_MID)+' '+r.choice(RELATIONS).format(a=names[c],b=names[d]),'changes':[]},{'id':'E4','before_dish':7,'text':r.choice(EVENT_SEAT).format(a=names[a],b=names[b]),'changes':[{'guest_id':a,'field':'seat','value':seat[g.index(b)]},{'guest_id':b,'field':'seat','value':seat[g.index(a)]}]},{'id':'E5','before_dish':10,'text':r.choice(EVENT_END),'changes':[]}]
    orders=[]; messages=[]
    for j,roles in enumerate(s['orders'],1):
        pid=f'P{j}';letters=s['letters_by_player'][j-1];sig=letters[0]['signature']; orders.append({'id':pid,'signature':sig,'roles':roles,'motivation':r.choice(MOTIVES).format(**{k:names[v] for k,v in roles.items()})})
        def add(at,text,conditions=None,facts=None,actual=None):
            messages.append({'id':f'{pid}-{at:02}','before_dish':at,'signature':sig,'order_id':pid,'intended_recipient':pid,'actual_recipient':actual or pid,'text':text,'conditions':conditions or [],'dish_facts':facts or []})
        for l in letters:
            at=l['before_dish']; dish=dishes[at-1]; facts=[]; body=l['text'].replace(' Больше писем не будет.','')
            if at in (1,4):
                neutral=dish['public_preferences']['neutral']; candidates=s['candidate_history'][j-1][(at-1)//3]; relevant=set(candidates['main'])|set(candidates['patron']); pool=sorted(set(neutral)&relevant) or neutral; x=r.choice(pool); eats=x in dish['eaters']; facts=[{'dish_id':dish['id'],'guest_id':x,'eats':eats}]; body+='\n\n'+r.choice(EAT_FACTS).format(name=names[x],verb='попробует' if eats else 'пропустит',dish=dish['name'])
            if at == 1:
                body += '\n\nВыделенное серебро предназначено для этой перемены пира. Если оно останется нетронутым, при дворе начнут задавать вопросы. Не рассчитывай перенести остаток на следующую перемену.'
            add(at,body,[x['condition'] for x in l['trace']]+l['redundant_confirmations'],facts)
        for at in (2,5):
            dish=dishes[at-1]; x=r.choice(dish['public_preferences']['neutral']); eats=x in dish['eaters'];verb='попробует' if eats else 'пропустит';add(at,r.choice(EXTRA_EAT[at]).format(dish=dish['name'],name=names[x],verb=verb),facts=[{'dish_id':dish['id'],'guest_id':x,'eats':eats}])
        # Each player gets one letter intended for another, using a cyclic permutation.
        target=roles['main'];add(8,r.choice(FOREIGN).format(name=names[target]),[{'role':'main','field':'id','op':'eq','value':target,'snapshot_before_dish':8}],actual=f'P{j%n+1}')
    code=f'C{n}-{i+1:03}';rules={'starting_money':0,'stage_income':35,'budget_policy':'stage_reset','carry_limit':0,'tiebreak':'final_stage_unspent','death_threshold':2,'hurt_threshold':1,'effects':[-1,0,1],'score':{'main':[0,2,5],'side1':[0,1,2],'side2':[0,1,2],'ally':[2,1,0]}}
    timeline=[{'type':'briefing'}]+[{'type':typ,'dish_id':d['id']} for d in dishes for typ in ('before','after')]+[{'type':'final'}]
    return {'schema_version':'0.3.0','id':code,'title':TITLES_SCENARIO[i%len(TITLES_SCENARIO)],'player_count':n,'guest_count':6,'stage_count':4,'rules':rules,'features':s['features'],'guests':guests,'food_catalog':catalog,'dishes':dishes,'public_events':events,'orders':orders,'messages':sorted(messages,key=lambda m:(m['before_dish'],m['id'])),'timeline':timeline,'source':{'scenario_id':s['scenario_id'],'seed':s['seed'],'feature_count':s['feature_count']}}

def main():
    data=[enrich(s,i) for i,s in enumerate(json.loads((ROOT/'source/scenarios_with_letters.json').read_text()))]
    if '--fresh' in sys.argv:
        data=[enrich(sample(9000+i,2+i%5,4+(i//30)),i) for i in range(60)]
    out=[]
    (ROOT/'scenarios').mkdir(exist_ok=True)
    for old in (ROOT/'scenarios').glob('*.json'): old.unlink()
    for i,s in enumerate(data):
        result=generate(s,i);write(ROOT/'scenarios'/f'{result["id"]}.json',result);out.append({'id':result['id'],'title':result['title'],'player_count':result['player_count'],'path':f'scenarios/{result["id"]}.json','schema_version':result['schema_version']})
    write(ROOT/'catalog.json',out)
    # Export the reusable additional library as data for non-Python consumers.
    write(ROOT/'source/content_library.json',{k:v for k,v in globals().items() if k.isupper() and k not in ('ROOT','G','ROLES','TRAITS','REVEALS')})
    write(ROOT/'source/templates.json',{'traits':TRAITS,'templates':T,'reveal_texts':REVEALS,'names':NAMES,'seals':SEALS,'dish_facts':EAT_FACTS})
    print('Generated',len(out),'full scenarios')
if __name__=='__main__':main()
