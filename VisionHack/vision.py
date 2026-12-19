"""One JPEG, one local CPU call, no redirects, no cloud fallback."""
from io import BytesIO
from time import perf_counter
import base64,os,threading,http.client,json,platform
import food

MODELS=('qwen3.5:2b-q4_K_M','qwen3.5:0.8b-q8_0','qwen3.5:2b','qwen3.5:0.8b')
MODEL=os.getenv('MEAL_MODEL',MODELS[0])
LOCK=threading.Lock()
MAX_BYTES=16*1024*1024
TIMEOUT=30
class Failure(Exception):
    def __init__(self,reason): self.reason=reason

def enum(options): return dict(type='string',enum=options)
def obj(**fields): return dict(type='object',properties=fields,required=list(fields),additionalProperties=False)
GRID=dict(zip(['top left','top center','top right','middle left','center','middle right','bottom left','bottom center','bottom right'],food.POSITIONS))
SCHEMA=obj(items=dict(type='array',maxItems=20,items=obj(
    name=dict(type='string',maxLength=80),pos=enum(list(GRID)),count=dict(type='integer',minimum=1,maximum=40),
    container=enum(['piece','bowl','plate','cup','mound','unknown']),
    fill=enum(['half','three_quarters','full','unknown']),uncertain=dict(type='boolean'))))
PROMPT="""Identify each distinct prepared food in the image. Use the most specific common English or Indian dish name, no adjectives about size or colour. Treat a pile of food as one serving. Count only separate pieces of the same dish. Give the position of its centre relative to the whole picture, using thirds. Ignore nonfood, text and utensils. Mark uncertain if blurry or ambiguous. Only estimate fill for a bowl or cup, else unknown."""
def local(path,body=None,timeout=2):
    if path not in ('/api/chat','/api/tags','/api/ps'): raise Failure('local only')
    c=http.client.HTTPConnection('127.0.0.1',11434,timeout=timeout)
    try:
        c.request('POST' if body else 'GET',path,json.dumps(body) if body else None,{'Content-Type':'application/json'})
        r=c.getresponse()
        if r.status!=200: raise Failure('model unavailable' if r.status==404 else 'local model error')
        return json.loads(r.read(256*1024))
    except TimeoutError: raise Failure('timeout')
    except (OSError,http.client.HTTPException): raise Failure('Ollama offline')
    finally: c.close()

def select():
    global MODEL
    try: names={m['name'].casefold() for m in local('/api/tags')['models']}
    except Exception: return False
    if 'MEAL_MODEL' not in os.environ:
        MODEL=next((m for m in MODELS if m.casefold() in names),MODEL)
    return MODEL in MODELS and MODEL.casefold() in names

def prepare(raw):
    try:
        from PIL import Image,ImageOps,ImageStat,ImageFilter
    except ImportError: raise Failure('install Pillow')
    if type(raw)!=bytes or not 1<=len(raw)<=MAX_BYTES: raise Failure('unreadable image')
    try:
        with Image.open(BytesIO(raw),formats=['JPEG','PNG','WEBP']) as im:
            if im.width*im.height>25000000 or getattr(im,'n_frames',1)!=1 or im.mode not in ('RGBA','RGB','P'):
                raise Failure('one RGB image required')
            im=ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((512,512),Image.Resampling.LANCZOS)
            light=ImageStat.Stat(im.convert('L'))
            if min(im.size)<48 or light.mean[0]<28 or light.mean[0]>246 or light.stddev[0]<9:
                raise Failure('unclear image')
            out=BytesIO()
            im.save(out,'JPEG',quality=88,exif=b'')
            return base64.b64encode(out.getvalue()).decode('ascii'),im.size
    except Failure: raise
    except Exception: raise Failure('unreadable image')

def predict(raw,tr):
    start=perf_counter()
    try: image,size=prepare(raw)
    except Failure as e:
        tr.add('decode',{'bytes':len(raw) if type(raw)==bytes else 0},{'reason':e.reason},start)
        raise
    tr.add('decode',dict(bytes=len(raw)),dict(size=size,metadata=False),start)
    if MODEL not in MODELS: raise Failure('model outside allowlist')
    body=dict(model=MODEL,messages=[dict(role='user',content=PROMPT,images=[image])],
              stream=False,think=False,format=SCHEMA,keep_alive='15m',
              options=dict(num_gpu=0,temperature=0,num_ctx=2048,num_predict=512,num_thread=min(6,os.cpu_count() or 4)))
    if len(body['messages'])!=1 or len(body['messages'][0]['images'])!=1: raise Failure('one RGB image required')
    if not LOCK.acquire(timeout=TIMEOUT): raise Failure('timeout')
    t=perf_counter()
    result=dict(status='invalid response')
    try:
        r=local('/api/chat',body,TIMEOUT)
        if r.get('done_reason')=='length': raise Failure('incomplete output')
        data=json.loads(r['message']['content'])
        if set(data)!= {'items'}: raise Failure('invalid output')
        for item in data['items']: item['pos']=GRID[item['pos']]
        result=dict(status='ok',tokens=r.get('eval_count'),load_ms=r.get('load_duration',0)/1e6,
                    prompt_tokens=r.get('prompt_eval_count'),cpu_requested=True)
        return data['items']
    except Failure as ex:
        result=dict(status=ex.reason)
        raise
    except (TypeError,KeyError,ValueError): raise Failure('invalid output')
    finally:
        tr.add('ollama',dict(model=MODEL,images=1,endpoint='127.0.0.1',context='fresh'),result,t)
        LOCK.release()

def machine():
    cpu=platform.processor()
    if os.path.exists('/proc/cpuinfo'):
        cpu=next((s.split(':',1)[1].strip() for s in open('/proc/cpuinfo') if s.startswith('model name')),cpu)
    m=dict(cpu=cpu,arch=platform.machine(),os=platform.system(),model=MODEL,api_inr=0,
           cpu_only=None,ram_gib=None,app_peak_mb=None,model_bytes=None)
    try:
        import psutil
        m['ram_gib']=round(psutil.virtual_memory().total/2**30,2)
        info=psutil.Process().memory_info()
        if hasattr(info,'peak_wset'): m['app_peak_mb']=round(info.peak_wset/2**20,1)
        m['swap_mb']=round(psutil.swap_memory().used/2**20,1)
    except Exception: pass
    try:
        import resource
        m['app_peak_mb']=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(2**20 if platform.system()=='Darwin' else 1024),1)
    except ImportError: pass
    try:
        for row in local('/api/ps')['models']:
            if row['name'].casefold()==MODEL.casefold():
                m.update(cpu_only=row.get('size_vram')==0,model_bytes=row.get('size'),model_digest=row.get('digest'))
    except Exception: pass
    return m
