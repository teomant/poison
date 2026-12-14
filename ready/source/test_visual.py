import random, json, itertools, collections, pathlib
R=pathlib.Path(__file__).parent
G='ABCDEF'
FEATURES={
 'robe':('цвет одежды',['красный','синий','белый','зелёный','чёрный']),
 'emblem':('эмблема',['дракон','журавль','тигр','лотос']),
 'hat':('головной убор',['высокая шапка','круглая шапка','корона','без головного убора']),
 'jewel':('украшение',['брошь','браслет','ожерелье','без украшения']),
 'item':('предмет',['веер','свиток','чаша','без предмета']),
 'banner':('знамя',['золотое','серебряное','пурпурное','чёрное'])}
def visual(r,keys):
    v={g:{} for g in G}
    for k in keys:
        a=r.sample(FEATURES[k][1],3)*2;r.shuffle(a)
        for g,x in zip(G,a):v[g][k]=x
    return v

def options(v,keys,hidden,g):
    pair={x for x in G if v[x][hidden]==v[g][hidden]}
    early=[]; late=[]
    for k in keys:
        if k==hidden:continue
        for value in set(v[x][k] for x in G):
            excluded={x for x in G if v[x][k]==value}
            if not (excluded&pair):early.append((k,'ne',value))
        if len({v[x][k] for x in pair})==2:late.append((k,'eq',v[g][k]))
    return sorted(early),sorted(late),pair

def benchmark():
    res=[]
    for n in range(2,7):
        r=random.Random(20261214+n); good=unique=initial=0; N=2000
        for _ in range(N):
            keys=r.sample(list(FEATURES),n);h=r.choice(keys);v=visual(r,keys)
            unique+=len({tuple(v[g][k] for k in keys) for g in G})==6
            initial+=len({tuple(v[g][k] for k in keys if k!=h) for g in G})==6
            good+=all(all(options(v,keys,h,g)[:2]) for g in G)
        res.append({'features':n,'samples':N,'all_guests_4_2_1':good,'unique_final_profiles':unique,'unique_initial_profiles':initial})
    return res

ROLES=['patron','main','side1','side2','ally']
def orders(r,n):
    for _ in range(10000):
        p=r.sample(list(G),n);m=r.sample(list(G),n)
        if any(a==b for a,b in zip(p,m)):continue
        o=[dict(zip(ROLES,[a,b]+r.sample([x for x in G if x not in (a,b)],3))) for a,b in zip(p,m)]
        signs=[{x:(-1 if k in ('patron','ally') else 1) for k,x in a.items()} for a in o]
        if all({s[x]*t[x] for j,t in enumerate(signs) if i!=j for x in s.keys()&t.keys()}=={-1,1} for i,s in enumerate(signs)):return o
    raise RuntimeError('orders')

def cond(role,trip,at):
    k,op,v=trip;return {'role':role,'field':k,'op':op,'value':v,'snapshot_before_dish':at}
def infer(v,cs):
    allowed={role:set(G) for role in ROLES}
    for c in cs:
        k,op,z=c['field'],c['op'],c['value']
        allowed[c['role']]&={g for g in G if ((g if k=='id' else v[g][k])==z)==(op=='eq')}
    sols=[p for p in itertools.permutations(G,5) if all(x in allowed[k] for k,x in zip(ROLES,p))]
    return {k:sorted({p[i] for p in sols}) for i,k in enumerate(ROLES)}

def sample(seed,n,feature_count=5):
    r=random.Random(seed);keys=r.sample(list(FEATURES),feature_count);hidden=r.choice(keys)
    for attempts in range(1,10000):
        v=visual(r,keys);opts={g:options(v,keys,hidden,g) for g in G}
        if not all(all(a[:2]) for a in opts.values()):continue
        o=orders(r,n);messages=[];hist=[];ok=True
        for roles in o:
            p,m=roles['patron'],roles['main']
            cs1=[cond(k,r.choice(opts[roles[k]][0]),1) for k in ('patron','main')]
            cs2=[cond(k,(hidden,'eq',v[roles[k]][hidden]),4) for k in ('patron','main')]
            cs3=[cond('main',r.choice(opts[m][1]),7),cond('side1',('id','eq',roles['side1']),7)]
            cs4=[cond('patron',r.choice(opts[p][1]),10),cond('side2',('id','eq',roles['side2']),10)]
            # Ally: a paired feature, optionally clarified by name.
            a=roles['ally'];ak=r.choice(keys);cs4.append(cond('ally',(ak,'eq',v[a][ak]),10))
            if r.random()<.5:cs4.append(cond('ally',('id','eq',a),10))
            stages=[cs1,cs2,cs3,cs4];h=[];allc=[]
            for c in stages:
                allc+=c;hh=infer(v,allc);h.append(hh)
                assert all(x in hh[k] for k,x in roles.items())
            if [len(x['main']) for x in h]!=[4,2,1,1] or [len(x['patron']) for x in h[:2]]!=[4,2] or len(h[-1]['patron'])!=1:ok=False;break
            messages.append(stages);hist.append(h)
        if ok:break
    else:raise RuntimeError('sample')
    return {'seed':seed,'feature_count':feature_count,'players':n,'features':keys,'hidden_until_stage_2':hidden,'visual':v,'orders':o,'clues_by_player':messages,'candidate_history':hist,'attempts':attempts}

if __name__=='__main__':
    res=benchmark();samples=[sample(4000+i,2+i%5,k) for k in (4,5) for i in range(30)]
    summary={'benchmark':res,'scenarios':len(samples),'orders':sum(s['players'] for s in samples),'patron_stage3_unique':sum(len(h[2]['patron'])==1 for s in samples for h in s['candidate_history']),'ally_final_ambiguous':sum(len(h[-1]['ally'])>1 for s in samples for h in s['candidate_history']),'generation_attempts':sum(s['attempts'] for s in samples),'max_attempts':max(s['attempts'] for s in samples)}
    for name,data in [('results.json',summary),('visual_scenarios.json',samples)]: (R/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
