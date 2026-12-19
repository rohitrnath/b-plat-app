from pathlib import Path
from time import perf_counter
from datetime import datetime,timezone,timedelta
import json, uuid, threading, os, platform
import food,guard

IST=timezone(timedelta(hours=5,minutes=30))
def now(): return datetime.now(IST)
def uid(): return uuid.uuid4().hex
def ms(t): return round(1000*(perf_counter()-t),3)
def pack(x): return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))

class Trace:
    def __init__(self):
        self.t=perf_counter()
        self.id=uid()
        self.steps=[]
    def add(self,tool,inputs,outputs,t):
        self.steps.append(json.loads(pack(dict(tool=tool,input=inputs,output=outputs,latency_ms=ms(t),cost_inr=0))))

from ledger import Ledger
from copy import deepcopy

class Engine(Ledger):
    def __init__(self,path):
        self.path=Path(path)
        self.path.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.audit=self.path/'audit.jsonl'
        self.lock=threading.RLock()
        self.setup()

    def record(self,tr):
        with self.lock,self.audit.open('a',encoding='utf8') as f:
            f.write(pack(dict(id=tr.id,time=now().isoformat(),steps=tr.steps,ms=ms(tr.t),cost_inr=0))+'\n')

    def observe(self,*,items=None,photo=None,iteration=0):
        tr=Trace()
        tr.add('input',dict(mode='photo' if photo is not None else 'structured',bytes=len(photo) if isinstance(photo,bytes) else 0),
               dict(rgb_images=int(photo is not None),depth_calls=0),tr.t)
        failure=''
        t=perf_counter()
        try:
            if photo is not None:
                if items is not None: raise ValueError()
                from vision import predict
                items=predict(photo,tr)
            if type(items)!=list or len(items)>20: raise ValueError()
            safe=[food.safe_obs(i) for i in items]
        except Exception as ex:
            failure=getattr(ex,'reason','invalid input')
            safe=[]
        tr.add('vision',dict(calls=sum(x['tool']=='ollama' for x in tr.steps)),dict(observations=safe,failure=failure),t)
        t=perf_counter()
        return self.estimate(tr,safe,failure,iteration)

    def replay(self,p,iteration):
        tr=Trace()
        obs=next(s['output']['observations'] for s in p['trace'] if s['tool']=='vision')
        tr.add('replay',dict(source=p['id']),dict(observations=obs,vision_calls=0),tr.t)
        return self.estimate(tr,obs,p.get('failure',''),iteration)

    def estimate(self,tr,safe,failure,iteration):
        t=perf_counter()
        found=[food.resolve(i) for i in safe]
        tr.add('lookup',[i['name'] for i in safe],[{k:i[k] for k in ('pos','code','source','issue','candidates')} for i in found],t)
        t=perf_counter()
        portions=[food.portion(i,iteration) for i in found]
        tr.add('portion',[i['count'] for i in found],[{k:i[k] for k in ('code','grams','rule','measure','serving')} for i in portions],t)
        p=dict(id=tr.id,items=portions,iteration=iteration,cost_inr=0,questions=0,failure=failure)
        t=perf_counter()
        p['totals']=food.scale(portions)
        bounds(p)
        tr.add('nutrition',[(i['code'],i['grams']) for i in portions],p['totals'],t)
        t=perf_counter()
        v=guard.verdict('verify','draft',0,0,p)
        tr.add('verify',dict(action='draft'),v,t)
        p.update(**v,complete=v['decision']=='allow',trace=tr.steps,ms=ms(tr.t),message='Ready to log' if v['decision']=='allow' else 'Review the item, choose a dish or retake the photo.')
        self.record(tr)
        self.preserve(p)
        return p

    def correct(self,p,index,*,count=None,grams=None,code=None,remove=False):
        tr=Trace()
        p=deepcopy(p)
        try:
            if not p or type(index)!=int or not 0<=index<=len(p['items']): raise ValueError()
            if p.get('failure') in ('unreadable image','one RGB image required','invalid input'): raise ValueError()
            if code is not None and code not in food.FOODS: raise ValueError()
            if remove:
                p['items'].pop(index)
            else:
                if index==len(p['items']):
                    if not code: raise ValueError()
                    pos=next((pos for pos in ['mc']+food.POSITIONS if pos not in [i['pos'] for i in p['items']]),'mc')
                    p['items'].append(dict(pos=pos))
                old=p['items'][index]
                cid=code or old.get('code')
                row=food.FOODS[cid]
                i=dict(name=row['dish'],code=cid,dish=row['dish'],source=row['source'],measure=row['measure'],
                    serving=row['serving'],count=count if count is not None else 1,pos=old['pos'],fill='unknown',
                    candidates=[cid],unit='g',container='piece' if food.countable(row) else 'unknown',uncertain=False,issue=row['issue'])
                i=food.portion(i)
                if row['unit']=='estimate':
                    i.update(rule='confirmed category',confirmed=True)
                if grams is not None:
                    if not food.number(grams) or grams>1e7 or count is not None: raise ValueError()
                    i.update(grams=grams,rule='manual',issue='')
                if count is not None and (type(count)!=int or not 1<=count<=40 or not food.countable(row)): raise ValueError()
                p['items'][index]=i
                p['failure']=''
            tr.add('correction',dict(id=p['id'],index=index,remove=remove),[(i['code'],i['grams']) for i in p['items']],tr.t)
            t=perf_counter()
            p.update(totals=food.scale(p['items']),edits=p.get('edits',0)+1)
            bounds(p)
            tr.add('nutrition',dict(items=len(p['items'])),p['totals'],t)
            t=perf_counter()
            v=guard.verdict('verify','draft',0,0,p)
        except (KeyError,IndexError,ValueError,TypeError,OverflowError):
            t=tr.t
            v=dict(decision='block',reason='invalid edit')
            p=p or {}
            p['failure']='invalid edit'
        tr.add('verify',dict(action='edit'),v,t)
        p.update(**v,complete=v['decision']=='allow',trace=tr.steps,ms=ms(tr.t),
                 message='Ready to log' if v['decision']=='allow' else 'Review the dish and grams.')
        self.record(tr)
        return p

    def machine(self):
        from vision import machine
        return machine()

def bounds(p):
    p['low']=p['high']=None
    if p['items'] and all(i['code'] and i['grams'] and not i['issue'] for i in p['items']) and any(i['low'] for i in p['items']):
        for field in ('low','high'):
            p[field]=sum((i[field] or i['grams'])*food.FOODS[i['code']]['values']['kcal']/100 for i in p['items'])
