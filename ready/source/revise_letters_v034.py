"""Deterministic migration of v0.3.2 playtest JSON to v0.3.4.
Preserves guests, orders, menu and events; rewrites correspondence. No runtime LLM.
Run after build_playtest_pack.py for a fresh batch. Idempotent for unchanged data.
"""
import itertools, json, random, collections
from pathlib import Path
R=Path(__file__).resolve().parents[1]
ROLES=('patron','main','side1','side2','ally')
SUBJECT={'patron':'меня','main':'главного недруга','side1':'первую из двух второстепенных целей','side2':'вторую из двух второстепенных целей','ally':'моего союзника'}
LABEL={'patron':'Твой наниматель','main':'Главная цель','side1':'Первая второстепенная цель','side2':'Вторая второстепенная цель','ally':'Мой союзник'}
FIELD={'banner':'знамя','hat':'головной убор','jewel':'украшение','item':'предмет в руках','robe':'цвет одежды','emblem':'эмблема','color':'цвет одежды','seat':'место за столом'}
INTRO=[['У дворцовых стен есть уши. Не называй имён вслух.','Пока звучит приветственная музыка, прочти мои слова без свидетелей.','Под шелестом шёлка проще передать записку, чем сказать правду.','Первые поклоны всегда учтивы; доверять им не следует.'],['За вторым кругом подач разговоры становятся откровеннее.','В галерее уже пересказывают услышанное за столом.','Люди при дворе старательно скрывают свои интересы. Ты должен смотреть внимательнее.','Между поклонами и тостами не теряй нити нашего дела.'],['Сумерки сгущаются. Пора оставить недомолвки.','Дворцовые часы идут быстрее, чем хотелось бы.','Возможностей осталось немного; надеюсь, ты читаешь мои записки внимательно.','Гонг звучит всё ближе к последней перемене.'],['Остаётся совсем мало времени. Говорю без обиняков.','До заключительного поклона считаные мгновения.','Больше нет причины прятать важное за красивыми словами.','Последние подносы уже ждут своего часа.']]
FILL=[['Не принимай любезность за преданность. Здесь и улыбка бывает частью церемонии.','Смотри, кто охотно вступает в торги, но не считай первую догадку истиной.','У придворных прекрасная память на чужие промахи и дурная — на собственные обещания.'],['Слова за столом стоят меньше, чем действия. Не спеши верить чужим обещаниям.','Запоминай, кому достаются подносы. В конце вечера это может оказаться важнее красивых речей.','Чужая учтивость не должна сбить тебя с пути.'],['Не подменяй уверенность самоуверенностью. Сверь свои прежние записи.','При дворе умеют ждать, но и у ожидания есть цена.'],['Скоро церемония завершится. Помни все пять частей нашего соглашения.','Деньги сами по себе не исполняют поручений. Не забывай об этом у последней подачи.']]

def snapshots(s):
    now={g['id']:dict(g['public_initial']) for g in s['guests']}; out={}
    for d in s['dishes']:
        for e in s['public_events']:
            if e['before_dish']==d['index']:
                for c in e['changes']:now[c['guest_id']][c['field']]=c['value']
        out[d['index']]={g:dict(v) for g,v in now.items()}
    return out

def expected_steps(lengths):
    st=[1+sum(lengths[:i]) for i in range(4)]
    schedule={1:(4,4,6,6,6),2:(4,4,4,4,4),st[1]-1:(3,3,3,3,3),st[2]-1:(2,2,2,1,1),st[2]:(2,1,1,1,1),st[3]:(1,1,1,1,1)}
    if lengths[0]>=4:schedule[st[1]-2]=(3,3,4,4,4)
    if lengths[1]>=3:
        schedule[st[1]]=(2,2,3,3,3)
        # With three dishes, leave the middle step for the other three roles.
        schedule[st[1]+1]=(2,2,2,2,2)
    else:schedule[st[1]]=(2,2,2,2,2)
    return st,schedule

def candidate_plan(o,G,direction,extras,st):
    rr=o['roles']; spare=next(iter(G-set(rr.values())))
    pairs=[{rr['patron'],spare},{rr['main'],rr['side1']},{rr['side2'],rr['ally']}]
    ix=(0,1,1,2,2)
    four=[pairs[g]|pairs[(g+direction)%3] for g in ix]
    three=[pairs[g]|{sorted(pairs[(g+direction)%3])[extras[g]]} for g in ix]
    two=[pairs[g] for g in ix]
    plan={1:{0:four[0],1:four[1]},2:{i:four[i] for i in (2,3,4)},st[1]-1:dict(enumerate(three)),st[1]:dict(enumerate(two)),st[2]-1:{3:{rr['side2']}},st[2]:{1:{rr['main']}},st[3]:{0:{rr['patron']}}}
    if st[1]-st[0]>=4:
        plan[st[1]-2]={i:three[i] for i in (0,1)}
        plan[st[1]-1]={i:three[i] for i in (2,3,4)}
    if st[2]-st[1]>=3:
        plan[st[1]]={i:two[i] for i in (0,1)}
        plan[st[1]+1]={i:two[i] for i in (2,3,4)}
    return plan

def predicate_pool(pub, before):
    opts=[]
    for field in sorted(set.intersection(*(set(x) for x in pub.values()))):
        if field not in FIELD or field=='seat':continue
        for v in sorted({x[field] for x in pub.values()}):
            for op in ('eq','ne'):
                keep={g for g in before if (pub[g][field]==v)==(op=='eq')}
                if keep and keep!=before:opts.append((field,op,v,keep))
    return opts

def feature_phrase(f,op,v):
    neg=op=='ne'
    if f=='banner':return ('не находится' if neg else 'находится')+' под '+{'золотое':'золотым','серебряное':'серебряным','пурпурное':'пурпурным','чёрное':'чёрным'}[v]+' знаменем'
    if f=='robe':return ('не одет' if neg else 'одет')+' в '+{'белый':'белое','зелёный':'зелёное','красный':'красное','синий':'синее','чёрный':'чёрное'}[v]
    if f=='hat':
        if v=='без головного убора':return 'носит головной убор' if neg else 'сидит с непокрытой головой'
        return ('не носит' if neg else 'носит')+' '+{'корона':'корону','высокая шапка':'высокую шапку','круглая шапка':'круглую шапку'}[v]
    if f=='jewel':
        if v=='без украшения':return 'носит украшение' if neg else 'не носит украшения'
        return ('не носит' if neg else 'носит')+' '+{'ожерелье':'ожерелье','браслет':'браслет','брошь':'брошь'}[v]
    if f=='item':
        if v=='без предмета':return 'держит что-то в руках' if neg else 'ничего не держит в руках'
        return ('не держит' if neg else 'держит')+' '+{'веер':'веер','свиток':'свиток','чаша':'чашу'}[v]
    if f=='emblem':return ('не носит эмблему' if neg else 'носит эмблему')+' с изображением '+{'журавль':'журавля','лотос':'лотоса','дракон':'дракона','тигр':'тигра'}[v]
    return f'{FIELD[f]} {"не" if neg else "—"} «{v}»'

PERSON={'patron':'Твой наниматель','main':'Главный недруг','side1':'Первая второстепенная цель','side2':'Вторая второстепенная цель','ally':'Мой союзник'}

def render_feature(role,phrases,at):
    detail=' и '.join(phrases)
    if role=='patron':
        for old,new in [('находится','нахожусь'),('носит','ношу'),('сидит','сижу'),('держит','держу')]:detail=detail.replace(old,new)
        return ['Если хочешь найти меня среди гостей, запомни: ','Моё имя пока останется при мне. Но знай: ','Оглянись на собравшихся. Есть примета, которая поможет тебе меня узнать: '][at%3]+f'**я {detail}.**'
    if role=='main':return ['Что до нашего главного недруга, присмотрись к нему внимательнее. ','Не позволь чужим любезностям сбить тебя с пути. ','О главном поручении сообщу ещё одну подробность. '][at%3]+f'**Главная цель — гость, который {detail}.**'
    if role=='ally':return ['Не забывай о человеке, на чью поддержку я рассчитываю. ','Есть и тот, чьё благополучие мне небезразлично. ','Среди собравшихся есть мой друг. '][at%3]+f'**Мой союзник — тот, кто {detail}.**'
    return ['Дело не ограничивается одним именем. ','Есть ещё одна часть нашего соглашения. ','Не оставляй без внимания и это поручение. '][(at+ROLES.index(role))%3]+f'**{PERSON[role]} — тот, кто {detail}.**'

def clause(role,before,after,pub,names,at):
    def q(field,op,value):return {'role':role,'field':field,'op':op,'value':value,'snapshot_before_dish':at}
    if len(after)==1:
        x=next(iter(after)); line=f'Пришла пора назвать моё имя: **я — {names[x]}.**' if role=='patron' else f'Скажу прямо: **{LABEL[role]} — {names[x]}.**'; return line,[q('id','eq',x)],0
    opts=predicate_pool(pub,before)
    exact=[x for x in opts if x[3]==after]
    if exact:
        field,op,v,_=exact[0]
        return render_feature(role,[feature_phrase(field,op,v)],at),[q(field,op,v)],1
    # A conjunction of two visible features, if possible, without excessive text.
    for a,b in itertools.combinations(opts,2):
        if a[3]&b[3]==after:
            parts=[feature_phrase(f,op,v) for f,op,v,_ in (a,b)]
            return render_feature(role,parts,at),[q(f,op,v) for f,op,v,_ in (a,b)],0.9
    removed=sorted(before-after)
    excluded=', '.join(names[g] for g in removed)
    # Explicit exclusions from the prior possible set; no hidden predicate.
    if len(removed)==1:
        return f'Не доверяй первой догадке: **{LABEL[role]} — не {excluded}.**',[q('id','ne',removed[0])],0
    return f'Не трать время на ложные догадки: **{LABEL[role]} — не {" и не ".join(names[g] for g in removed)}.**',[q('id','ne',g) for g in removed],0

def best_plan(o,G,st,pubs,names,r):
    best=None;score=-1
    patterns=list(itertools.product((1,-1),itertools.product((0,1),repeat=3)));r.shuffle(patterns)
    for direction,extras in patterns:
        masks=[set(G) for _ in ROLES]; lines={};value=0
        for at,changes in sorted(candidate_plan(o,G,direction,extras,st).items()):
            lines[at]=[]
            for i,after in changes.items():
                t,c,w=clause(ROLES[i],masks[i],after,pubs[at],names,at); masks[i]=after;lines[at].append((t,c));value+=w
        if value>score:score=value;best=lines
    return best

def food_text(d,g,eats,names,r):
    if eats:
        line=r.choice(['Мне передали из зала:','Слуги уверены в одном:','Запомни это до начала торгов:','Есть верная весть о ближайшей подаче:'])
        claim=f'{names[g]} непременно попробует блюдо «{d["name"]}».'
    else:
        line=r.choice(['Слуги шепнули мне одну подробность:','Есть одна деталь, которую стоит запомнить:','Перед подачей обрати внимание:','Мои люди в зале не ошиблись:'])
        claim=f'{names[g]} пропустит блюдо «{d["name"]}».'
    return f'{line} **{claim}**',{'dish_id':d['id'],'guest_id':g,'eats':eats}

def migrate(s):
    s['schema_version']='0.3.4';s['rules']['exclusive_rule']='two_separate_bids_one_effect' if any(d['exclusive_allowed'] for d in s['dishes']) else 'none'
    s['rules']['letter_schedule']='synchronized_v034';names={g['id']:g['name'] for g in s['guests']};G=set(names);pubs=snapshots(s);lengths=s['rules']['stage_lengths'];st,_=expected_steps(lengths);n=len(s['dishes']);ds={d['index']:d for d in s['dishes']};s['messages']=[]
    # Every player receives equal-quality food facts at identical steps. 2 exact, 3 partial.
    ambiguous=[d['index'] for d in s['dishes'] if len(d['public_preferences']['dislike'])==1]
    ownfacts={next(i for i in ambiguous if ds[i]['stage']==stage):stage in (2,4) for stage in range(1,5)}
    foreignat=next(i for i in ambiguous if i not in ownfacts)
    orders=s['orders'];base=s['source'].get('seed',0)
    def add(o,actual,at,tag,text,conditions=(),facts=()):
        s['messages'].append(dict(id=f'{o["id"]}-{tag}',before_dish=at,signature=o['signature'],order_id=o['id'],intended_recipient=o['id'],actual_recipient=actual,text=text,conditions=list(conditions),dish_facts=list(facts)))
    for j,o in enumerate(orders):
        pid=o['id'];r=random.Random(f'{base}:{s["source"].get("profile","")}:{pid}:v034');lines=best_plan(o,G,st,pubs,names,r)
        # Explicitly discuss the inferred counterpart in a subsequent note, not before the common reveal.
        for at,role in [(st[2]-1,'ally'),(st[2],'side1')]:
            x=o['roles'][role];lines[at].append((f'**{LABEL[role]} — {names[x]}.**',[dict(role=role,field='id',op='eq',value=x,snapshot_before_dish=at)]))
        for at in range(1,n+1):
            d=ds[at];stage=d['stage'];clauses=lines.get(at,[]);fact=None;ft=None
            if at in ownfacts:
                eats=ownfacts[at];pool=[g for g in d['public_preferences']['neutral'] if (g in d['eaters'])==eats];g=r.choice(sorted(pool));ft,fact=food_text(d,g,eats,names,r)
            # Long profile has 14 own + one foreign; omit only a pure atmospheric letter.
            if n==15 and at==next(i for i in range(1,n+1) if i not in lines and i not in ownfacts and i not in st):continue
            # Split the dense stage-opening clues, keeping every clause at the same step for all players.
            split=(n<=12 and at==st[1]-1) or (n==9 and at==st[1])
            chunks=[clauses[:2],clauses[2:]] if split else [clauses]
            for ci,chunk in enumerate(chunks):
                intro=r.choice(INTRO[stage-1]);body=[intro]+[t for t,_ in chunk];conds=[c for _,cs in chunk for c in cs];facts=[]
                if ci==0 and ft:body.append(ft);facts=[fact]
                if at==1:
                    policy=s['rules']['budget_policy'];body.append({'carry':'Серебро можешь сохранить до следующей перемены. Но тот, кто весь вечер стоит в стороне от торговли, вызывает вопросы.','cap15':'До пятнадцати монет можешь отложить до следующей перемены. Остальное вернёшь.','reset':'Неиспользованное серебро вернёшь перед следующей переменой.'}[policy])
                if len(body)==1:body.append(r.choice(FILL[stage-1]))
                add(o,pid,at,f'L{at:02}-{ci+1}','\n\n'.join(body),conds,facts)
        # Misdirected factual letter: equal informational value, no role or sender-identifying predicate.
        d=ds[foreignat];pool=[g for g in d['public_preferences']['neutral'] if g in d['eaters']];g=r.choice(sorted(pool));ft,f=food_text(d,g,True,names,r)
        add(o,orders[(j+1)%len(orders)]['id'],foreignat,'X', 'Пусть эта записка останется между нами.\n\n'+ft,(),[f])
    s['messages'].sort(key=lambda m:(m['before_dish'],m['id']))
    return s

def main():
    catpath=R/'playtest_catalog.json';cat=json.loads(catpath.read_text());report=collections.Counter()
    for entry in cat:
        path=R/entry['path'];s=migrate(json.loads(path.read_text()));path.write_text(json.dumps(s,ensure_ascii=False,indent=2)+'\n');entry.update(schema_version=s['schema_version'],exclusive_rule=s['rules']['exclusive_rule']);report.update(scenarios=1,orders=len(s['orders']),letters=len(s['messages']))
    catpath.write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n');print(dict(report))
if __name__=='__main__':main()
