"""A single, serialized SQLite writer. Predictions are never updated."""
import json,sqlite3,math
from contextlib import contextmanager
from datetime import timedelta
from copy import deepcopy
import food,guard

class Ledger:
    @contextmanager
    def db(self):
        with self.lock:
            conn=sqlite3.connect(self.path/'meals.db',timeout=4)
            try:
                with conn:
                    conn.execute('BEGIN IMMEDIATE')
                    yield conn
            finally: conn.close()

    def setup(self):
        with self.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS observations (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS views (id TEXT PRIMARY KEY, meal TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS versions (meal TEXT, rev INTEGER, date TEXT, payload TEXT, action TEXT, trace TEXT, PRIMARY KEY (meal,rev))')
            c.execute('''CREATE VIEW IF NOT EXISTS correction_review AS
                SELECT meal, rev, date, payload FROM versions
                WHERE action='edit' OR (action='save' AND json_extract(payload,'$.edits')>0)''')
            c.execute('CREATE TABLE IF NOT EXISTS questions (meal TEXT PRIMARY KEY, state TEXT, payload TEXT)')

    def preserve(self,p):
        with self.db() as c:
            c.execute('INSERT INTO observations VALUES (?,?)',(p['id'],json.dumps(p,allow_nan=False)))

    def original(self,oid):
        with self.db() as c:
            row=c.execute('SELECT payload FROM observations WHERE id=?',(oid,)).fetchone()
        return json.loads(row[0]) if row else None

    def latest(self,key,rev=None):
        sql='SELECT rev,payload FROM versions WHERE meal=?'
        with self.db() as c:
            r=c.execute(sql+' ORDER BY rev DESC LIMIT 1' if rev is None else sql+' AND rev=?',
                        (key,) if rev is None else (key,rev)).fetchone()
        return (r[0],json.loads(r[1])) if r else (0,None)

    def commit(self,action,key,rev,p,second=None):
        from engine import Trace,ms,now,perf_counter,pack
        tr=Trace()
        p=deepcopy(p)
        with self.db() as c:
            prev=c.execute('SELECT rev,date,payload FROM versions WHERE meal=? ORDER BY rev DESC LIMIT 1',
                           (key if type(key)==str else '',)).fetchone()
            current=prev[0] if prev else 0
            date=prev[1] if prev else now().date().isoformat()
            try:
                v=guard.verdict(action,key,rev,current,p)
                if action not in ('save','edit','undo'): v=dict(decision='block',reason='unknown action')
                if v['decision']=='allow':
                    ids=[p['id']]+([second] if second is not None else [])
                    if len(set(ids))!=len(ids): v=dict(decision='block',reason='same view twice')
                    for oid in ids:
                        exists=c.execute('SELECT 1 FROM observations WHERE id=?',(oid,)).fetchone()
                        used=c.execute('SELECT meal FROM views WHERE id=?',(oid,)).fetchone()
                        if not exists or (used and used[0]!=key):
                            v=dict(decision='block',reason='invalid or previously counted view')
                    if prev and (json.loads(prev[2])['id']!=p['id'] or second is not None):
                        v=dict(decision='block',reason='wrong original')
                    if not p.get('complete') or p.get('decision')!='allow':
                        v=dict(decision='review',reason='not confirmed')
                    if action=='undo':
                        prior=c.execute('SELECT payload FROM versions WHERE meal=? AND rev=?',(key,current-1)).fetchone()
                        if not prior or json.loads(prior[0])!=p: v=dict(decision='block',reason='nothing to undo')
            except (ValueError,TypeError,KeyError,OverflowError):
                v=dict(decision='block',reason='malformed action')
            evidence=[]
            if isinstance(p,dict) and type(p.get('items'))==list:
                for i in p['items'][:20]:
                    if isinstance(i,dict):
                        g=i.get('grams')
                        evidence.append([i.get('code') if type(i.get('code'))==str and i['code'] in food.FOODS else None,
                            g if type(g) in (int,float) and abs(g)<1e8 else 'invalid'])
            tr.add('guard',dict(action=action if action in ('save','edit','undo','rx','payment','order','refund') else 'other',
                revision=rev if type(rev)==int else None,current=current,items=evidence),v,tr.t)
            if v['decision']=='allow':
                t=perf_counter()
                if action=='save':
                    for oid in ids: c.execute('INSERT INTO views VALUES (?,?)',(oid,key))
                c.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)',(key,current+1,date,pack(p),action,pack(tr.steps)))
                tr.add('sqlite',dict(meal=key,rev=current+1),dict(status='inserted',day=date),t)
            self.record(tr)
        return dict(**v,revision=current+int(v['decision']=='allow'),trace=tr.steps,ms=ms(tr.t),cost_inr=0)

    def revise(self,key,rev,index,**changes):
        _,p=self.latest(key)
        return self.commit('edit',key,rev,self.correct(p,index,**changes))

    def undo(self,key,rev):
        _,p=self.latest(key,rev-1)
        return self.commit('undo',key,rev,p)

    def day(self,date=None):
        from engine import now
        date=date or now().date().isoformat()
        with self.db() as c:
            rows=c.execute('''SELECT meal,rev,payload FROM versions v WHERE date=? AND
                       rev=(SELECT MAX(rev) FROM versions WHERE meal=v.meal) ORDER BY meal''',(date,)).fetchall()
        meals=[dict(key=k,revision=r,entry=json.loads(payload)) for k,r,payload in rows]
        totals={k:math.fsum(m['entry']['totals'][k] for m in meals) for k in food.KEYS}
        sources={}
        for m in meals:
            for i in m['entry']['items']:
                sources[i['dish']]=sources.get(i['dish'],0)+food.FOODS[i['code']]['values']['protein_g']*i['grams']/100
        insight=''
        if totals['protein_g']>0:
            top=max(sources,key=sources.get)
            insight=f"{top} supplied {sources[top]:.1f} of {totals['protein_g']:.1f} g of protein logged on {date} ({sources[top]/totals['protein_g']:.0%})."
        return dict(date=date,meals=meals,totals=totals,insight=insight)

    def week(self):
        from engine import now
        rows=[]
        for offset in reversed(range(7)):
            d=self.day((now().date()-timedelta(days=offset)).isoformat())
            rows.append(dict(date=d['date'],totals=d['totals'] if d['meals'] else None))
        return rows

    def offer(self,key,rev):
        from engine import Trace,pack
        tr=Trace()
        prompt=None
        with self.db() as c:
            row=c.execute('SELECT rev,payload FROM versions WHERE meal=? ORDER BY rev DESC LIMIT 1',(key,)).fetchone()
            if row and row[0]==rev and rev==1 and not c.execute('SELECT 1 FROM questions WHERE meal=?',(key,)).fetchone():
                p=json.loads(row[1])
                effects=[]
                for n,i in enumerate(p['items']):
                    if i['rule']=='bowl fill' and i['fill']=='unknown':
                        delta=(i['high']-i['low'])*food.FOODS[i['code']]['values']['kcal']/100
                        effects.append((delta,n))
                if effects:
                    delta,n=max(effects)
                    if delta>=.15*p['totals']['kcal'] and delta>0:
                        i=p['items'][n]
                        prompt=dict(index=n,dish=i['dish'],revision=rev,impact=delta)
                        c.execute('INSERT INTO questions VALUES (?,?,?)',(key,'offered',pack(prompt)))
            tr.add('clarification',dict(revision=rev),dict(issued=int(bool(prompt)),prompt=prompt),tr.t)
            self.record(tr)
        return prompt

    def answer(self,key,rev,choice):
        from engine import Trace
        tr=Trace()
        with self.lock:
            n,p=self.latest(key)
            valid=False
            with self.db() as c:
                row=c.execute("SELECT payload FROM questions WHERE meal=? AND state='offered'",(key,)).fetchone()
                if row and type(choice)==int and choice in range(4) and n==rev==1:
                    valid=True
                    prompt=json.loads(row[0])
                    c.execute('UPDATE questions SET state=? WHERE meal=?',('skipped' if choice==3 else 'answered',key))
                result=dict(decision='allow' if valid else 'block',reason='response recorded' if valid else 'no open question')
                tr.add('answer',dict(choice=choice if valid else None),result,tr.t)
                self.record(tr)
            if not valid or choice==3: return dict(**result,trace=tr.steps)
            idx=prompt['index']
            grams=p['items'][idx]['serving']*(.5,.75,1)[choice]
            p['questions']=1
            q=self.correct(p,idx,grams=grams)
            return self.commit('edit',key,rev,q)
