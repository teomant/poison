import json, random, pathlib, copy, sys
ROOT=pathlib.Path(__file__).parent
# Each entry is (affirmative, negative) for a singular guest. No extra facts.
TRAITS={
 'robe':{v:[f'носит {a} одеяние',f'не в {b} одеянии'] for v,a,b in [('красный','красное','красном'),('синий','синее','синем'),('белый','белое','белом'),('зелёный','зелёное','зелёном'),('чёрный','чёрное','чёрном')]},
 'hat':{'высокая шапка':['в высокой шапке','не в высокой шапке'],'круглая шапка':['в круглой шапке','не в круглой шапке'],'корона':['в короне','без короны'],'без головного убора':['с непокрытой головой','с покрытой головой']},
 'emblem':{v:[f'носит знак {a}',f'не носит знака {a}'] for v,a in [('дракон','дракона'),('журавль','журавля'),('тигр','тигра'),('лотос','лотоса')]},
 'jewel':{'брошь':['носит брошь','не носит броши'],'браслет':['носит браслет','не носит браслета'],'ожерелье':['носит ожерелье','не носит ожерелья'],'без украшения':['без украшений','носит украшение']},
 'item':{'веер':['держит веер','не держит веера'],'свиток':['держит свиток','не держит свитка'],'чаша':['держит чашу','не держит чаши'],'без предмета':['с пустыми руками','что-то держит в руках']},
 'banner':{v:[f'находится под {a} знаменем',f'не под {a} знаменем'] for v,a in [('золотое','золотым'),('серебряное','серебряным'),('пурпурное','пурпурным'),('чёрное','чёрным')]}
}
# Stage-specific voices. The slot is a predicate about exactly one role.
T={
 '1':{
 'patron':['Печати на бумаге пока достаточно. Если всё же захочешь найти меня среди гостей, ищи того, кто {p}.','О том, кто оплатит твою службу, пока знай лишь одно: этот гость {p}.','Не ищи моего имени в письме. Ищи гостя, который {p}.'],
 'main':['На этом пиру есть одна лишняя тень. Она принадлежит гостю, который {p}. К рассвету её не должно быть.','Мне было бы спокойнее, если бы человек, который {p}, больше не омрачал наши праздники.','Есть среди гостей тот, кому не место при дворе. Он {p}. Полагаю, большего объяснения пока не требуется.']},
 '2':{
 'patron':['Теперь ты знаешь обо мне больше: я среди гостей; тот, кто тебе пишет, {p}.','Присмотрись внимательнее: твой наниматель {p}.','Пора приглядеться к тому, кто обещал тебе плату. Этот гость {p}.'],
 'main':['Что до главного поручения, наш недруг {p}.','Запомни вторую примету моей главной цели: этот гость {p}.','Тот, кого я хочу убрать прежде всего, {p}.']},
 '3':{
 'main':['Довольно намёков. Главная цель — тот из прежних подозреваемых, кто {p}.','Ты ведь ещё помнишь моё главное поручение? Этот гость {p}.','Сколько ещё примет тебе нужно? Главный наш враг {p}.'],
 'side1':['Есть и менее важное поручение: {name}. Было бы кстати избавиться и от этого гостя.','Кроме главной цели меня устроит гибель ещё одного гостя: {name}.','Если представится возможность, убери также гостя по имени {name}.']},
 '4':{
 'patron':['Последний раз объясняю: твой заказчик — тот из оставшихся кандидатов, кто {p}. Я должен пережить пир.','Не перепутай нас. Я — тот из прежних кандидатов, кто {p}. Без меня не будет платы.','Неужели нужно ещё раз объяснять? Твой наниматель {p}. Помни, кому ты служишь.'],
 'side2':['И ещё одна второстепенная цель: {name}.','Если можешь, избавься также от гостя по имени {name}.','Второе дополнительное поручение — {name}.'],
 'ally':['Мой союзник {p}. Позаботься о его безопасности.','Среди оставшихся гостей мне дорог тот, кто {p}. Он должен пережить вечер.','Не трогай моего союзника: этот гость {p}.'],
 'ally_name':['Мой союзник — {name}. Не ошибись.','Имя моего союзника — {name}. Его сохрани.','Речь о госте по имени {name}. Это мой союзник.']}
}
from extra_templates import EXTRA
for stage, roles in EXTRA.items():
    for role, variants in roles.items():
        T[stage][role].extend(variants)
NAMES=['Лян Вэнь','Шэнь Юй','Чжао Линь','Гуань Хэ','Сун Жэнь','Хань Цзин','Лу Мин','Цай Вэй','Вэй Цзюнь','Ло Чэнь','Фан Ци','Гао Шань']
SEALS=['Каменный мост','Три волны','Падающая звезда','Горная сосна','Полумесяц','Две горы']
REVEALS={'robe':'Гости снимают дорожные накидки. Теперь видны цвета их одеяний.','hat':'По окончании приветственной церемонии становятся видны головные уборы гостей.','emblem':'По дворцовому обычаю гости открывают свои эмблемы.','jewel':'После приветствия гости снимают церемониальные накидки. Теперь видны их украшения.','item':'После приветственной церемонии гости берут свои личные вещи. Теперь видно, кто что держит.','banner':'Служители разворачивают знамёна за местами гостей.'}

def render(c,stage,names,rng):
    role=c['role']; field=c['field']; op=c['op']; value=c['value']
    key='ally_name' if role=='ally' and field=='id' else role
    variants=T[str(stage)][key]; idx=rng.randrange(len(variants))
    args={'name':names[value]} if field=='id' else {'p':TRAITS[field][value][0 if op=='eq' else 1]}
    return variants[idx].format(**args), {'template':f'{stage}.{key}.{idx}','condition':copy.deepcopy(c),'slots':args}

def enrich(s,i):
    s=copy.deepcopy(s);rng=random.Random(s['seed']*17+s['feature_count']);names=dict(zip('ABCDEF',rng.sample(NAMES,6)));seals=rng.sample(SEALS,s['players'])
    s['scenario_id']=f'visual-{i+1:03d}';s['guest_names']=names
    s['public_events']=[{'before_dish':4,'text':REVEALS[s['hidden_until_stage_2']],'reveal_field':s['hidden_until_stage_2']}]
    s['letters_by_player']=[]
    for j,stages in enumerate(s['clues_by_player']):
        letters=[]
        for k,cs in enumerate(stages,1):
            rendered=[render(c,k,names,rng) for c in cs]
            # Join the two explicit ally clues into one unit without inventing information.
            body='\n\n'.join(x[0] for x in rendered)
            confirmations=[]
            if k==4:
                order=s['orders'][j]
                confirmations=[{'role':role,'field':'id','op':'eq','value':order[role],'snapshot_before_dish':10} for role in ('patron','main')]
                body+=f'\n\nЕсли и теперь неясно: я — {names[order["patron"]]}. Моё главное поручение касается гостя по имени {names[order["main"]]}. Больше писем не будет.'
            letters.append({'before_dish':cs[0]['snapshot_before_dish'],'stage':k,'signature':seals[j],'text':body,'trace':[x[1] for x in rendered],'redundant_confirmations':confirmations})
        s['letters_by_player'].append(letters)
    return s

def validate(s):
    from test_visual import infer
    n=0
    assert len(set(s['guest_names'].values()))==6
    for j,letters in enumerate(s['letters_by_player']):
        acc=[]; order=s['orders'][j]
        for i,l in enumerate(letters):
            cs=[x['condition'] for x in l['trace']]; assert cs==s['clues_by_player'][j][i]
            for a in l['trace']:
                c=a['condition']; key,idx=a['template'].rsplit('.',1);stage,role=key.split('.')
                expected=T[stage][role][int(idx)].format(**a['slots']);assert expected in l['text']
                if c['field']=='id': assert a['slots']=={'name':s['guest_names'][c['value']]}
                else: assert a['slots']=={'p':TRAITS[c['field']][c['value']][0 if c['op']=='eq' else 1]}
                assert c['field']!=s['hidden_until_stage_2'] or i>=1
                n+=1
            acc+=cs; assert infer(s['visual'],acc)==s['candidate_history'][j][i]
            for c in l['redundant_confirmations']:
                assert infer(s['visual'],acc)[c['role']]==[c['value']]
                assert s['guest_names'][c['value']] in l['text']
                n+=1
            acc+=l['redundant_confirmations']; assert infer(s['visual'],acc)==s['candidate_history'][j][i]
            assert all(order[k] in v for k,v in infer(s['visual'],acc).items())
        assert len(set(l['signature'] for l in letters))==1
    return n

if __name__=='__main__':
    source=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'visual_scenarios.json'
    data=json.loads(source.read_text());out=[enrich(s,i) for i,s in enumerate(data)]
    n=sum(validate(s) for s in out)
    report={'scenarios':len(out),'orders':sum(s['players'] for s in out),'letters':sum(len(l) for s in out for l in s['letters_by_player']),'conditions_checked':n,'candidate_histories_preserved':True,'runtime_llm':False,'human_readability_tested':False}
    for name,obj in [('scenarios_with_letters.json',out),('templates.json',{'traits':TRAITS,'templates':T,'reveal_texts':REVEALS,'names':NAMES,'seals':SEALS}),('validation.json',report)]: (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
    print(report)
