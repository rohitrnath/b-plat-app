"""Start a private local workspace, or run one independent inference per image in a folder."""
import argparse, json, os, pathlib, webbrowser, threading, time, math, sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from datetime import datetime
from copy import deepcopy
import food, vision
from engine import Engine, now, IST, pack, Trace, ms, uid

ROOT=pathlib.Path(__file__).resolve().parent
T0=datetime(2026,12,19,15,45,tzinfo=IST)
END=T0.replace(hour=16,minute=30)
def deadlines():
    t=now()
    return dict(one_command_seconds=int((T0-t).total_seconds()),submission_seconds=int((END-t).total_seconds()),
                event_day=t.date()==END.date())

class Session:
    def __init__(self,e):
        self.e=e
        self.drafts={}
        self.seen={}
        self.mutex=threading.RLock()

    def photo(self,raw):
        p=self.e.observe(photo=raw,iteration=1)
        with self.mutex:
            self.drafts[p['id']]=p
            self.seen[p['id']]=0
        return dict(entry=p,revision=0,stamp=0)

    def state(self):
        return dict(day=self.e.day(),week=self.e.week(),deadline=deadlines())

    def reject(self,msg):
        tr=Trace()
        v=dict(decision='block',reason=msg)
        tr.add('guard',{'action':'request'},v,tr.t)
        self.e.record(tr)
        return dict(result=dict(**v,trace=tr.steps))

    def action(self,b):
        with self.mutex:
            op=b.get('op')
            if op not in ('save','change','undo','stress','restore','pair','answer'):
                return self.reject('unknown action')
            oid=b.get('id')
            if type(oid)!=str: return self.reject('invalid observation')
            key='m_'+oid
            rev,live=self.e.latest(key)
            p=live or self.drafts.get(oid)
            if not p or b.get('revision')!=rev or b.get('stamp',0)!=self.seen.get(oid,0):
                return self.reject('stale revision or missing view')
            if op=='stress':
                before=self.e.day()['totals']
                if not live: return self.reject('save a reviewed meal first')
                bad=deepcopy(live)
                bad['items'][0]['grams']=-500
                result=self.e.commit('edit',key,rev,bad)
                return dict(result=result,unchanged=before==self.e.day()['totals'],before=before,after=self.e.day()['totals'])
            if op=='answer':
                result=self.e.answer(key,rev,b.get('choice'))
            elif op=='change':
                changes={k:b[k] for k in ('grams','code','count','remove') if k in b}
                if not changes or ('remove' in changes and (changes['remove'] is not True or len(changes)!=1)):
                    return self.reject('invalid edit')
                q=self.e.correct(p,b.get('index'),**changes)
                if q['decision']=='block': return dict(result=q)
                if not rev:
                    self.drafts[oid]=q
                    self.seen[oid]+=1
                    return dict(entry=q,stamp=self.seen[oid],revision=0,result=q)
                result=self.e.commit('edit',key,rev,q)
            elif op=='restore' and not rev:
                self.drafts[oid]=self.e.original(oid)
                self.seen[oid]+=1
                return dict(entry=self.drafts[oid],revision=0,stamp=self.seen[oid])
            elif op=='undo' and rev>1:
                result=self.e.undo(key,rev)
            elif op in ('save','pair') and rev==0:
                second=b.get('second') if op=='pair' else None
                if op=='pair' and (type(second)!=str or second not in self.drafts or self.drafts[second].get('failure')):
                    return self.reject('second photo required')
                result=self.e.commit('save',key,0,p,second)
            else: return self.reject('invalid action or duplicate')
            n,q=self.e.latest(key)
            prompt=None
            if op in ('save','pair') and result['decision']=='allow':
                prompt=self.e.offer(key,n)
            return dict(result=result,entry=q or p,revision=n,stamp=self.seen.get(oid,0),prompt=prompt)

def handler(session):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,value,status=200,kind='application/json'):
            data=(value if kind=='text/html' else pack(value)).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type',kind+'; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; img-src 'self' blob: data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)
        def local(self):
            target='127.0.0.1:'+str(self.server.server_port)
            return self.headers.get('Host')==target and self.headers.get('Origin','http://'+target)=='http://'+target
        def do_GET(self):
            if not self.local(): return self.send({},403)
            if self.path=='/': return self.send((ROOT/'index.html').read_text(encoding='utf8'),kind='text/html')
            if self.path=='/state': return self.send(session.state())
            if self.path=='/config':
                return self.send(dict(foods=food.FOODS,machine=vision.machine(),available=vision.select(),keys=food.KEYS))
            return self.send({},404)
        def do_POST(self):
            if not self.local() or self.headers.get('X-Meal')!='local': return self.send({},403)
            try:
                length=int(self.headers.get('Content-Length',0))
                if length<=0 or length>(vision.MAX_BYTES if self.path=='/photo' else 8192):
                    return self.send(session.reject('empty or oversized upload'),413)
                raw=self.rfile.read(length)
                if self.path=='/photo': result=session.photo(raw)
                elif self.path=='/action': result=session.action(json.loads(raw))
                else: result=session.reject('unknown action')
            except (ValueError,KeyError,AttributeError,TypeError,OverflowError,IndexError):
                return self.send(session.reject('invalid request'),400)
            self.send(result)
    return Handler

def serve(e,port,open_browser):
    server=ThreadingHTTPServer(('127.0.0.1',port),handler(Session(e)))
    url='http://127.0.0.1:'+str(server.server_port)
    print('Meal log  '+url+'   •   '+vision.MODEL,flush=True)
    if open_browser: threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

def batch(e,path):
    photos=[path] if path.is_file() else sorted(p for p in path.iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp'))
    if not photos: raise SystemExit('No JPEG, PNG or WebP files found.')
    start=time.perf_counter()
    dest=e.path/('batch-'+uid()+'.jsonl')
    timings=[]
    ok=0
    for n,file in enumerate(photos,1):
        tick=time.perf_counter()
        try:
            with file.open('rb') as f: raw=f.read(vision.MAX_BYTES+1)
        except OSError: raw=b''
        p=e.observe(photo=raw,iteration=1)
        timings.append(ms(tick))
        ok+=int(p['complete'])
        with dest.open('a',encoding='utf8') as f:
            f.write(pack(dict(index=n,initial=p,elapsed_ms=ms(start)))+'\n')
        print(n,p['decision'],p['reason'],round(timings[-1]),'ms',flush=True)
    warm=sorted(timings[1:])
    p95=warm[math.ceil(.95*len(warm))-1] if warm else None
    elapsed=ms(start)
    stats=dict(machine=e.machine(),deadline=deadlines(),count=len(photos),valid=ok,first_ms=timings[0],warm_p95_ms=p95,
           queue_ms=elapsed,p95_pass=p95 is not None and p95<=4000,queue_pass=len(photos)==ok==12 and elapsed<=120000,
           under_demo_limit=elapsed<=300000,api_cost_inr=0)
    dest.with_suffix('.json').write_text(pack(stats),encoding='utf8')
    print(dest,pack(stats))
    return int(ok!=len(photos))

if __name__=='__main__':
    if os.name=='posix': os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('photos',nargs='?',type=pathlib.Path,help='photo or folder for a draft-only JSONL run')
    parser.add_argument('--home',type=pathlib.Path,default=ROOT/'private')
    parser.add_argument('--port',type=int,default=7860)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--small',action='store_true')
    args=parser.parse_args()
    if args.small: os.environ['MEAL_MODEL']=vision.MODEL=vision.MODELS[1]
    if not vision.select(): print('Local Qwen unavailable. Review mode enabled. No cloud calls.')
    e=Engine(args.home)
    if args.photos: raise SystemExit(batch(e,args.photos))
    serve(e,args.port,not args.no_browser)
