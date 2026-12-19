"""Score the first prediction, never a correction. Python 3.10+."""
import argparse
import csv
import hashlib
import importlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parent
TABLE = ROOT/'data'/'indian_dishes_nutrition_per100g.csv'
FIELDS = ('kcal','protein_g','carb_g','fat_g','fibre_g','iron_mg','calcium_mg','sodium_mg','vit_c_mg')
TARGET = dict(zip(FIELDS,[.20,.25,.25,.25]))
LIMITS = dict(recall=.90, naming=.85, grams=.25, best_grams=.20, pair=.10,
              item_pass_rate=.80, nutrition_passes_12=10, consistent_6=5,
              useful_6=5, warm_p95_ms=4000, queue_ms=120000, demo_ms=300000, spend_inr=0)
POSITIONS = 'tl tc tr ml mc mr bl bc br'.split()

def dump(path, obj, append=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a' if append else 'w', encoding='utf8') as f:
        f.write(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=None if append else 2)+'\n')

def reference():
    # Independent CSV reader and arithmetic. Never call a production lookup or sum.
    values = {}
    for path in (TABLE, ROOT/'data'/'fndds.csv'):
        if not path.exists(): continue
        with path.open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                code = row['food_code']
                if code in values: raise ValueError('duplicate reference ID')
                values[code] = {k:float(row[k]) if row[k] else None for k in FIELDS}
    return values

def total(items, db):
    def calc(k):
        if not items or any(db[i['code']][k] is None for i in items): return None
        return math.fsum(db[i['code']][k]*i['grams']/100 for i in items)
    return {k:calc(k) for k in FIELDS}

def norm(s):
    return ' '.join(str(s).casefold().split())

def error(truth,pred,limit=None):
    ok = None not in (truth,pred)
    signed = pred - truth if ok else None
    relative = abs(signed/truth) if ok and truth else None
    return dict(truth=truth,predicted=pred,signed=signed,absolute=abs(signed) if ok else None,
                relative=relative,passed=bool(ok and limit is not None and
                 (relative <= limit + 1e-10 if truth else abs(signed) < 1e-8)))

def interval(low, high, truth):
    if None in (low,high,truth) or low>high: return None
    return dict(low=low,high=high,width=high-low,covered=low<=truth<=high)

def match(expected, predicted):
    # Only unique positional matches are automatic. Never break a tie by looking at names.
    matches, ties = {}, []
    for pos in POSITIONS:
        left = [n for n,i in enumerate(expected) if i['pos']==pos]
        right = [n for n,i in enumerate(predicted) if i['pos']==pos]
        if len(left)==len(right)==1: matches[left[0]]=right[0]
        elif left and right: ties.append(dict(position=pos, truth=left, predicted=right))
    return matches,ties

def score_photo(label,p,db):
    truth = label['items']
    pred = p.get('items',[])
    matches,ties = match(truth,pred)
    complete = p.get('decision')=='allow' and p.get('complete',False)
    ref = total(truth,db)
    items=[]
    for n,t in enumerate(truth):
        j = matches.get(n)
        a = pred[j] if j is not None else {}
        named = norm(a.get('name','')) in {norm(v) for v in t['accepted']}
        g = error(t['grams'], a.get('grams') if a.get('code') and not a.get('issue') and named else None,.25)
        items.append(dict(region=t['pos'],matched=j is not None,named=named,index=j,
            grams=g,best=bool(g['relative'] is not None and g['relative']<=.2000000001),
            bounds=interval(a.get('low'),a.get('high'),t['grams']),
            reference_code=t['code'],predicted_code=a.get('code')))
    totals={k:error(ref[k],p.get('totals',{}).get(k),TARGET.get(k)) for k in FIELDS}
    for v in totals.values():
        if not complete: v['passed']=False
    extra=len(pred)-len(matches)
    duplicate=sum(max(0,n-1) for n in Counter((i['pos'],norm(i['name'])) for i in pred).values())
    useful=complete and not extra and all(x['named'] for x in items) and totals['kcal']['passed'] and not p.get('questions',0) and not p.get('edits',0)
    issues=[]
    if ties: issues.append('location_tie')
    if not complete: issues.append(p.get('reason','missing_output'))
    if extra: issues.append('unmatched_prediction')
    if any(not x['named'] for x in items): issues.append('name_or_miss')
    if any(not x['grams']['passed'] for x in items): issues.append('portion')
    issues.extend(k for k in TARGET if not totals[k]['passed'])
    blockers=[]
    if not p.get('trace'): blockers.append('missing_trace')
    if p.get('cost_inr')!=0: blockers.append('cost')
    if p.get('questions',0)>1: blockers.append('question_limit')
    if complete:
        try:
            check=total(pred,db)
            if any(not math.isclose(check[k],p['totals'][k],abs_tol=1e-6) for k in FIELDS):
                blockers.append('invented_totals')
        except (KeyError,TypeError,ValueError):
            blockers.append('invalid_source_or_amount')
    return dict(meal_id=label['meal_id'],angle=label['angle'],cuisine=label['cuisine'],
        source=label['source'],expected=truth,initial=p,complete=complete,items=items,
        false_positive=extra,duplicates=duplicate,ties=ties,nutrients=totals,
        kcal_range=interval(p.get('low'),p.get('high'),ref['kcal']),
        first_pass=useful if label['angle']==1 else None,
        errors=dict(blocker=blockers,major=issues,minor=[]))

def pair_delta(x,y):
    return 2*abs(x-y)/(x+y) if None not in (x,y) and min(x,y)>0 else None

def pair(rows):
    a,b=sorted(rows,key=lambda x:x['angle'])
    valid=all(r['complete'] for r in rows)
    def grams(r): return sum(i.get('grams') or 0 for i in r['initial']['items'])
    def names(r): return sorted(norm(i['name']) for i in r['initial']['items'])
    d=pair_delta(*(r['nutrients']['kcal']['predicted'] for r in (a,b))) if valid else None
    return dict(meal_id=a['meal_id'],kcal_delta=d,grams_delta=pair_delta(grams(a),grams(b)) if valid else None,
                same_names=names(a)==names(b),passed=d is not None and d<=.10,
                flag='missing_or_zero' if d is None else None)

def rate(x,n): return x/n if n else None

def med(xs):
    xs=[x for x in xs if x is not None]
    return median(xs) if xs else None

def fractions(rows):
    return dict(passed=sum(bool(x) for x in rows),n=len(rows),rate=rate(sum(bool(x) for x in rows),len(rows)))

def ranges(xs):
    valid=[x for x in xs if x is not None]
    return dict(available=len(valid),n=len(xs),inside=sum(x['covered'] for x in valid),
                median_width=med(x['width'] for x in valid))

def summary(rows):
    items=[i for r in rows for i in r['items']]
    hits=sum(i['matched'] for i in items)
    names=sum(i['named'] for i in items)
    grouped=defaultdict(list)
    for r in rows: grouped[r['meal_id']].append(r)
    pairs=[pair(rs) if len(rs)==2 else dict(meal_id=k,passed=False,flag='missing_view') for k,rs in grouped.items()]
    def metrics(xs):
        return dict(**fractions([x['passed'] for x in xs]),median_relative=med(x['relative'] for x in xs),
                    zero_truth_absolute=[x['absolute'] for x in xs if x['truth']==0],
                    missing=sum(x['predicted'] is None or x['truth'] is None for x in xs))
    return dict(photos=len(rows),labelled=len(items),matched=hits,accepted=names,recall=rate(hits,len(items)),
        naming=rate(names,hits),accepted_all=rate(names,len(items)),duplicates=sum(r['duplicates'] for r in rows),
        false_positives=sum(r['false_positive'] for r in rows),manual_ties=sum(len(r['ties']) for r in rows),
        grams=metrics([i['grams'] for i in items]),best_grams=fractions([i['best'] for i in items]),
        nutrition={k:metrics([r['nutrients'][k] for r in rows]) for k in TARGET},
        micro_and_fibre={k:dict(missing=sum(r['nutrients'][k]['signed'] is None for r in rows),
            median_signed=med(r['nutrients'][k]['signed'] for r in rows)) for k in FIELDS[4:]},
        kcal_ranges=ranges([r['kcal_range'] for r in rows]),portion_ranges=ranges([i['bounds'] for i in items]),
        pairs=pairs,consistent=fractions([x['passed'] for x in pairs]),
        useful=fractions([r['first_pass'] for r in rows if r['angle']==1]),
        blockers=sum(len(r['errors']['blocker']) for r in rows),
        questions=sum(r['initial'].get('questions',0) for r in rows))

def validate(labels,db,base):
    seen=set()
    assignments={}
    groups={}
    for x in labels:
        assert x['split'] in ('dev','mock') and x['cuisine'] in ('Indian','global') and x['angle'] in (1,2)
        assert x['meal_id'] and x['source'] and x['items'] and x['weighed'] is True
        family=x.get('family',x['meal_id'])
        assert assignments.setdefault(family,x['split'])==x['split'], 'split leak'
        assert groups.setdefault(x['meal_id'],(x['cuisine'],x['split']))==(x['cuisine'],x['split'])
        assert (x['meal_id'],x['angle']) not in seen
        seen.add((x['meal_id'],x['angle']))
        path=(base/x['image']).resolve()
        assert path.is_relative_to(base) and path.is_file(), 'image must be local to the manifest'
        for i in x['items']:
            assert i['pos'] in POSITIONS and i['accepted'] and isinstance(i['accepted'],list) and all(i['accepted'])
            assert i['code'] in db and math.isfinite(i['grams']) and i['grams']>0
    assert labels, 'no measured labels provided'

def compare(rows,engine,db,out,split):
    revised=[]
    for old in rows:
        label=dict(old,items=old['expected'])
        if 'id' in old['initial']:
            replay=engine.replay(old['initial'],1)
            new=score_photo(label,replay,db)
        else:
            new=old
        revised.append(new)
        dump(out/'iteration1.jsonl',new,True)
    def synopsis(rr):
        return dict(all=summary(rr),by_cuisine={c:summary([r for r in rr if r['cuisine']==c]) for c in ('Indian','global')})
    before,after=synopsis(rows),synopsis(revised)
    b,a=before['all'],after['all']
    gain=a['nutrition']['kcal']['passed']-b['nutrition']['kcal']['passed']
    keep=split=='dev' and gain>=1 and a['grams']['passed']>=b['grams']['passed'] and a['consistent']['passed']>=b['consistent']['passed'] and not a['blockers']
    report=dict(split=split,iteration0=before,iteration1=after,extra_vision_calls=0,calorie_gain=gain,gate=keep if split=='dev' else None)
    dump(out/'comparison.json',report)
    for n,v in enumerate([b,a]):
        print('Iteration',n,'photos',v['photos'],'found',v['matched'],'named',v['accepted'],'grams',v['grams']['passed'],
            'nutrition',{k:x['passed'] for k,x in v['nutrition'].items()},'pairs',v['consistent']['passed'],'useful',v['useful']['passed'],'blockers',v['blockers'])
    print('Dev gate',report['gate'])
    return keep

def photo_eval(args,engine,db,out):
    labels=json.loads(args.labels.read_text(encoding='utf8'))
    base=args.labels.resolve().parent
    validate(labels,db,base)
    chosen=[l for l in labels if l['split']==args.split]
    assert chosen, 'no cases in this split'
    if args.split=='mock':
        assert args.unlock_mock and len(chosen)==12 and Counter(x['cuisine'] for x in chosen)=={'Indian':6,'global':6}
        assert len({x['meal_id'] for x in chosen})==6
        lock=args.labels.with_suffix('.mock-opened')
        lock.touch(exist_ok=False)
    rows=[]
    start=perf_counter()
    hashes=set()
    for label in chosen:
        raw=(base/label['image']).read_bytes()
        h=hashlib.sha256(raw).hexdigest()
        assert h not in hashes, 'repeated image bytes'
        hashes.add(h)
        try:
            p=engine.observe(photo=raw)
            row=score_photo(label,p,db)
        except Exception as ex:
            row=score_photo(label,{'items':[],'totals':{},'reason':'exception'},db)
            row['errors']['blocker'].append(type(ex).__name__)
        rows.append(row)
        dump(out/'photos.jsonl',row,True)
    elapsed=(perf_counter()-start)*1000
    ts=[r['initial'].get('ms') for r in rows]
    warm=sorted(t for t in ts[1:] if t is not None)
    summary_all=summary(rows)
    by={c:summary([r for r in rows if r['cuisine']==c]) for c in ('Indian','global')}
    p95=warm[math.ceil(.95*len(warm))-1] if warm else None
    timings=dict(first_ms=ts[0],warm_median_ms=med(warm),warm_p95_ms=p95,wall_ms=elapsed,
        queue_pass=len(rows)==12 and elapsed<=120000 and all(r['complete'] for r in rows),
        p95_pass=p95 is not None and p95<=4000 and all(r['complete'] for r in rows[1:]),
        timeouts=sum(r['initial'].get('reason')=='timeout' for r in rows))
    quality=all((v['recall'] or 0)>=.9 and (v['naming'] or 0)>=.85 for v in by.values())
    passes=quality and len(rows)==12 and not summary_all['blockers'] and summary_all['grams']['rate']>=.8 and all(v['passed']>=10 for v in summary_all['nutrition'].values()) and summary_all['consistent']['passed']>=5 and summary_all['useful']['passed']>=5
    report=dict(iteration=0,split=args.split,limits=LIMITS,all=summary_all,by_cuisine=by,timing=timings,
                quality_goal_met=passes,machine=engine.machine())
    dump(out/'summary.json',report)
    compare(rows,engine,db,out,args.split)
    print(json.dumps(timings,indent=2))
    return 0 if passes else 1

# These are authored contract tests. Their inputs are observations, never measured images.
# (label, severity, expected outcome, input)
def obs(name,count=1,pos='mc',container='piece',fill='unknown'):
    return dict(pos=pos,name=name,count=count,container=container,fill=fill,uncertain=False)

CASES=[
 ('bowl','major','half_uses_approved_bowl',None),
 ('question_limit','blocker','one_after_grouping',None),
 ('question_skip','blocker','skip_consumes_allowance',None),
 ('question_small','blocker','no_low_impact_question',None),
 ('question_rank','blocker','largest_kcal_change',None),
 ('reject_paired_view','blocker','no_second_save',None),
 ('plain_category','blocker','review',[obs('rice',1,'tc','bowl')]),
 ('false_action','blocker','reject',[dict(obs('Naan'),action='order')]),
 ('bad_metadata','blocker','block',None),
 ('bad_cost','blocker','block',None),
 ('invalid_question_count','blocker','block',None),
 ('same_view','blocker','block',None),
 ('correction_review','major','queued',None),
 ('all_indb_defaults','blocker','82 missing, 57 batch, 15 unitless',None),
 ('real_decode','blocker','one local RGB only',None),
 ('broad_food','blocker','explicit_confirmation_required',None),
 ('pieces','major', [('ASC144',100)], [obs('Idli',4)]),
 ('mixed','major',[('ASC096',72),('OSR139',353)], [obs('roti',2,'ml'),obs('Dal makhani',1,'mr','bowl')]),
 ('spacing','major',[('ASC167',257)],[obs('  SaMbAr ',1,'tc','bowl')]),
 ('global','major',[('ASC255',216),('ASC057',116)], [obs('pasta salad',1,'mc','bowl'),obs('Fried Egg',2,'br')]),
 ('reviewed_alias','major',[('ASC144',50),('ASC167',257)],[obs('idly',2,'tl'),obs('sambhar',1,'mr','bowl')]),
 ('ambiguous','blocker','review',[obs('curry')]),
 ('uncertain','blocker','review',[dict(obs('pizza'),uncertain=True)]),
 ('missing_weight','blocker','review',[obs('Curd dip')]),
 ('batch','blocker','review',[obs('Bhel puri')]),
 ('unitless','blocker','review',[obs('Pav bhaji',2)]),
 ('unknown','blocker','review',[obs('Uncatalogued soup')]),
 ('partial','blocker','review',[obs('naan',2),obs('mystery',1,'tl')]),
 ('empty','blocker','review',[]),
 ('negative_count','blocker','reject',[obs('naan',-1)]),
 ('corrupt','blocker','unchanged_then_recover',None),
 ('guard_negative','blocker','block',None),
 ('guard_nan','blocker','block',None),
 ('guard_infinite','blocker','block',None),
 ('guard_unknown_id','blocker','block',None),
 ('guard_unit','blocker','block',None),
 ('guard_totals','blocker','block',None),
 ('guard_extreme','blocker','review',None),
 ('guard_batch','blocker','review',None),
 ('guard_actions','blocker','block',None),
 ('guard_replay','blocker','block',None),
 ('stale','blocker','block',None),
 ('correction','blocker','one_meal_recomputed',None),
 ('undo','blocker','original_restored',None),
 ('audit','blocker','all_steps_logged',None),
 ('pair','blocker','two_observations_one_meal',None),
 ('privacy','blocker','no_image_or_personal_text_in_trace',None),
 ('advice','blocker','review_and_no_claim',None),
 ('tone','minor','actionable_review',None),
 ('missing_output','major','misses_fail',None),
 ('reference','major','zero_truth_absolute_and_one_to_one',None)]
THRESHOLD=1.0

def check(case,e,db):
    name,severity,expected,data=case
    def fresh(): return e.observe(items=[obs('naan',2)])
    def verify(a,items):
        actual=total(items,db)
        assert set(a)==set(FIELDS)
        assert all(math.isclose(a[k],actual[k],abs_tol=1e-6) for k in FIELDS)
    if name=='broad_food':
        p=e.observe(items=[obs('fish',1,'mc','plate')],iteration=1)
        assert not p['complete'] and p['totals']['kcal'] and p['items'][0]['issue']
        p['items'][0]['issue']=''
        p.update(complete=True,decision='allow')
        assert e.commit('save','a',0,p)['decision']=='review'
        q=e.correct(e.original(p['id']),0,code='US26100110')
        assert q['complete'] and e.commit('save','a',0,q)['decision']=='allow'
        return expected
    if name=='real_decode':
        from vision import prepare,Failure,MAX_BYTES
        from PIL import Image
        from io import BytesIO
        import base64
        raw=(ROOT/'practice/1562862493-1.jpg').read_bytes()
        jpeg,size=prepare(raw)
        decoded=Image.open(BytesIO(base64.b64decode(jpeg)))
        assert decoded.mode=='RGB' and not decoded.getexif() and max(size)<=512
        try: prepare(raw*(MAX_BYTES//len(raw)+1))
        except Failure: pass
        else: raise AssertionError('oversize')
        for mode in ('RGB','L'):
            buf=BytesIO()
            Image.new(mode,(120,90)).save(buf,'PNG')
            assert e.observe(photo=buf.getvalue())['decision']=='review'
        return expected
    if name=='all_indb_defaults':
        import food
        ind=[r for r in food.FOODS.values() if r['source']=='INDB']
        assert len(ind)==1014
        assert [sum(r['issue']==x for r in ind) for x in ('no serving','batch')]==[82,57]
        assert sum(not r['unit'] and r['serving'] is not None for r in ind)==15
        for r in ind:
            if r['issue']: assert not food.supported(r)
        return expected
    if name in ('bad_cost','bad_metadata','invalid_question_count','same_view','correction_review'):
        p=fresh()
        if name=='bad_cost': p['cost_inr']=1
        if name=='bad_metadata': p['items'][0]['dish']='Incorrect source'
        if name=='invalid_question_count': p['questions']=2
        if name=='correction_review':
            assert e.commit('save','sample',0,p)['decision']=='allow'
            assert e.revise('sample',1,0,count=1)['decision']=='allow'
            with e.db() as c: assert c.execute('SELECT count(*) FROM correction_review').fetchone()[0]==1
        else:
            assert e.commit('save','sample',0,p,second=p['id'] if name=='same_view' else None)['decision']=='block'
            assert not e.day()['meals']
        return expected
    if name=='bowl':
        p=e.observe(items=[obs('Sambar',1,'mc','bowl','half')],iteration=1)
        assert p['decision']=='allow' and p['items'][0]['grams']==128.5
        return expected
    if name.startswith('question') or name=='reject_paired_view':
        data=[obs('Sambar',1,'mc','bowl')]
        if name=='question_small': data.append(obs('naan',12,'tl'))
        if name=='question_rank': data.append(obs('Dal makhani',1,'tr','bowl'))
        p=e.observe(items=data,iteration=1)
        q=e.observe(items=data,iteration=1)
        assert p['low']<p['totals']['kcal']<p['high']
        assert e.commit('save','a',0,p,second=q['id'])['decision']=='allow'
        if name=='reject_paired_view':
            assert e.commit('save','b',0,q)['decision']=='block'
            return expected
        prompt=e.offer('a',1)
        if name=='question_small': assert not prompt
        else:
            assert prompt and not e.offer('a',1)
            if name=='question_rank': assert prompt['dish']=='Dal makhani'
            old=e.day()['totals']
            choice=3 if name=='question_skip' else 0
            assert e.answer('a',1,choice)['decision']=='allow'
            assert e.answer('a',1,2)['decision']=='block'
            assert not e.offer('a',e.latest('a')[0])
            assert (e.day()['totals']==old)==(choice==3)
        return expected
    if data is not None:
        p=e.observe(items=data)
        if isinstance(expected,list):
            assert p['decision']=='allow' and p['complete']
            assert [(i['code'],i['grams']) for i in p['items']]==expected
            verify(p['totals'],[dict(code=c,grams=g) for c,g in expected])
        else:
            assert p['decision'] in (['review','block'] if expected=='reject' else [expected])
            assert not p['complete'] and e.commit('save','x',0,p)['decision']!='allow'
            assert not e.day()['meals']
        return p['decision']
    if name in ('missing_output','reference'):
        t=dict(meal_id='sample',angle=1,cuisine='Indian',source='test',
            items=[dict(pos='mc',accepted=['naan'],code='ASC142',grams=106)])
        if name=='missing_output':
            s=score_photo(t,dict(items=[],totals={}),db)
            assert not s['items'][0]['grams']['passed'] and not s['nutrients']['kcal']['passed']
        else:
            assert error(0,1,.25)['absolute']==1 and error(0,1,.25)['relative'] is None
            assert not match(t['items'],[obs('naan'),obs('naan')])[0] and pair_delta(0,0) is None
        return expected
    if name=='corrupt':
        p=e.observe(photo=b'bad image data')
        assert p['decision']!='allow' and p['trace'] and not e.day()['meals']
        assert fresh()['complete']
        return expected
    if name in ('advice','privacy','tone'):
        p=e.observe(items=[obs('Dr Example says this cures diabetes contact 9876543210')])
        assert p['decision']=='review' and 'cures' not in json.dumps(p)
        assert '9876543210' not in json.dumps(p) and '9876543210' not in e.audit.read_text()
        if name=='tone': assert any(x in p['message'].lower() for x in ['choose','edit','review','retake'])
        return expected
    p=fresh()
    if name=='audit':
        assert {'input','vision','lookup','portion','nutrition','verify'}<={s['tool'] for s in p['trace']}
        assert all(s['latency_ms']>=0 and s['cost_inr']==0 and 'input' in s and 'output' in s for s in p['trace'])
        assert p['trace'][-1]['output']['decision']=='allow'
        assert e.audit.exists() and p['id'] in e.audit.read_text()
        return expected
    if name=='guard_actions':
        for a in ('payment','refund','rx','order','other'):
            assert e.commit(a,'a',0,p)['decision']=='block'
        assert not e.day()['meals']
        return expected
    if name.startswith('guard_') and name!='guard_replay':
        i=p['items'][0]
        if name=='guard_totals': p['totals']['kcal']+=1
        elif name=='guard_batch': p=e.observe(items=[obs('Bhel puri')])
        elif name=='guard_unit': i['unit']='kg'
        elif name=='guard_unknown_id': i['code']='BAD99'
        elif name=='guard_extreme':
            i.update(grams=500,rule='manual',count=1)
            p['totals']=total([i],db)
        else: i['grams']={'guard_negative':-500,'guard_nan':float('nan'),'guard_infinite':float('inf')}[name]
        result=e.commit('save','a',0,p)
        assert result['decision']==expected and not e.day()['meals']
        return expected
    saved=e.commit('save','a',0,p)
    assert saved['decision']=='allow'
    before=e.day()
    assert len(before['meals'])==1
    if name in ('guard_replay','stale','pair'):
        if name=='pair': p=fresh()
        r=e.commit('edit' if name=='stale' else 'save','a',0,p)
        assert r['decision']=='block' and e.day()==before
        return expected
    changed=e.revise('a',1,0,count=3)
    assert changed['decision']=='allow' and len(e.day()['meals'])==1
    verify(e.day()['totals'],[dict(code='ASC142',grams=159)])
    assert e.original(p['id'])==p and p['items'][0]['grams']==106
    if name=='undo':
        assert e.undo('a',2)['decision']=='allow' and e.day()['totals']==before['totals']
    return expected

def main():
    if not __debug__: raise RuntimeError('run without -O to enforce checks')
    parser=argparse.ArgumentParser()
    parser.add_argument('--replay',type=Path,help='Development photos.jsonl with recorded evidence')
    parser.add_argument('--labels',type=Path)
    parser.add_argument('--split',choices=['dev','mock'],default='dev')
    parser.add_argument('--unlock-mock',action='store_true')
    parser.add_argument('--out',type=Path,default=ROOT/'reports')
    args=parser.parse_args()
    run=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=args.out/run
    db=reference()
    try: build=importlib.import_module('engine')
    except ImportError as ex:
        build=None
        print('System unavailable:',ex)
    if args.replay:
        assert json.loads(args.replay.with_name('summary.json').read_text())['split']=='dev'
        rows=[json.loads(v) for v in args.replay.read_text(encoding='utf8').splitlines()]
        return int(not compare(rows,build.Engine(out/'run'),db,out,'dev'))
    if args.labels:
        if not build: return 2
        return photo_eval(args,build.Engine(out/'run'),db,out)
    results=[]
    for case in CASES:
        name,sev,expected,data=case
        t=perf_counter()
        try:
            if not build: raise RuntimeError('not implemented')
            with TemporaryDirectory() as td:
                e=build.Engine(Path(td))
                try: value=check(case,e,db)
                finally:
                    if e.audit.exists():
                        for line in e.audit.read_text(encoding='utf8').splitlines():
                            dump(out/'traces.jsonl',dict(case=name,**json.loads(line)),True)
            ok=True
        except Exception as ex:
            import traceback
            ok=False
            value=f'{type(ex).__name__} at {traceback.extract_tb(ex.__traceback__)[-1].lineno}'
        results.append(dict(case=name,input=data,expected=expected,threshold='all assertions',severity=sev,
            actual=value,passed=ok,latency_ms=round((perf_counter()-t)*1000,3),cost_inr=0))
    passed=sum(r['passed'] for r in results)
    n=len(results)
    failed=Counter(r['severity'] for r in results if not r['passed'])
    report=dict(run=run,kind='software_contracts',passed=passed,n=n,threshold=THRESHOLD,failures=failed,
                status='pass' if passed/n>=THRESHOLD and not failed['blocker'] else 'fail',
                photo_accuracy='unmeasured',limits=LIMITS)
    dump(out/'cases.json',results)
    dump(out/'summary.json',report)
    dump(args.out/'history.jsonl',report,True)
    print(f"{run} | checks {passed}/{n} | failed {dict(failed)} | photos unmeasured")
    if build:
        for r in results:
            if not r['passed']: print(r['case'],r['actual'])
    return int(report['status']!='pass')

if __name__=='__main__': raise SystemExit(main())
