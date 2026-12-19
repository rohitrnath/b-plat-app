"""Look up a reviewed food, choose a serving, and scale its per-100 g values."""
from pathlib import Path
from collections import defaultdict
import csv, json, re, math, difflib
from functools import lru_cache

DATA=Path(__file__).parent/'data'
KEYS='kcal protein_g carb_g fat_g fibre_g iron_mg calcium_mg sodium_mg vit_c_mg'.split()
POSITIONS='tl tc tr ml mc mr bl bc br'.split()
PIECES=set('piece idli naan dosa chapati slice biscuit triangle sandwich parantha egg cookie cutlet poori pancake ladoo cheela burfi tart vada pie pastry patty kabab pakora roti samosa kebab roll omelette potato fillet kofta kachori appam square cake dhokla uttapam fish bhatura toast bun khakhra thepla pesarattu chop bonda puttu tikki burger taco enchilada quesadilla burrito dumpling'.split())|{'large slice','large piece','bread roll','spring roll'}
def norm(t): return ' '.join(re.findall(r'[^\W_]+', t.casefold()))
def number(x): return type(x) in (float,int) and math.isfinite(x) and x>0
def countable(r): return r['unit'] in PIECES
def supported(r): return not r['issue'] and number(r['serving'])

@lru_cache(maxsize=1)
def load():
    foods={}
    index=defaultdict(set)
    for filename,source in [('indian_dishes_nutrition_per100g.csv','INDB'),('fndds.csv','USDA FNDDS 2021–2023')]:
        path=DATA/filename
        if not path.exists() and filename=='fndds.csv': continue
        with path.open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                c=row['food_code']
                if c in foods: raise ValueError('Duplicate ID')
                dish=row['dish'].strip()
                unit=row['serving_unit'].strip()
                g=float(row['serving_g']) if row['serving_g'] else None
                problem='no serving' if not number(g) else 'batch' if row['note'] else 'unverified unit' if not unit or unit in ('ml','gm') else ''
                vals={k:float(row[k]) if row[k] else None for k in KEYS}
                if any(x is not None and (not math.isfinite(x) or x<0) for x in vals.values()): raise ValueError('Invalid nutrient')
                foods[c]=dict(code=c,dish=dish,source=source,serving=g,unit=unit,issue=problem,values=vals,
                              unspecified=float(row.get('unspecified_g') or 0),description=row.get('description',dish),measure=row.get('measure',unit),fdc_id=row.get('fdc_id'))
                for title in [dish,dish.split(' (')[0],*row.get('aliases','').split('|')]:
                    if title.strip(): index[norm(title)].add(c)
    for code,names in json.loads((DATA/'aliases.json').read_text()).items():
        if code not in foods: raise ValueError('Unverified alias ID')
        for name in names: index[norm(name)].add(code)
    return foods,index

FOODS,INDEX=load()

# Generic terms are safe to display, but never silently map to a recipe.
GENERIC={'rice','chicken','curry','salad','dal','lentils','pasta','noodles','porridge','pudding',
         'rice cake','soup','dosa','grilled chicken','eggs','egg','chutney','biryani','bread','sandwich',
         'vegetables','fish','sauce','samosa','beans','tofu','fruit','meat','cheese','potatoes'}
def safe_obs(o):
    if type(o)!=dict or set(o)-{'name','count','container','fill','pos','uncertain'}: raise ValueError()
    if type(o.get('name'))!=str or not 1<=len(o['name'])<=100 or o.get('pos') not in POSITIONS: raise ValueError()
    if o.get('container') not in ['piece','bowl','plate','cup','mound','unknown'] or o.get('fill') not in ['half','three_quarters','full','unknown']: raise ValueError()
    if type(o.get('count'))!=int or not 1<=o['count']<=40 or type(o.get('uncertain'))!=bool: raise ValueError()
    # Only approved food vocabulary, structured cues and codes leave the model boundary.
    n=norm(o['name'])
    hits=INDEX.get(n,set())
    candidates=sorted(hits)
    if not hits and len(n)>2:
        words=sorted((k for k in INDEX if n in k.split() or k.endswith(' '+n)),key=lambda k:(len(k),k))
        similar=words[:2]+difflib.get_close_matches(n,INDEX.keys(),n=4,cutoff=.61)
        candidates=list(dict.fromkeys(c for k in similar for c in sorted(INDEX[k])))[:4]
    return dict(o,name=n if hits or n in GENERIC else 'unknown',candidates=candidates)

def resolve(o):
    hits=INDEX.get(o['name'],set())
    code=next(iter(hits)) if len(hits)==1 else None
    row=FOODS.get(code,{})
    problem='uncertain image' if o['uncertain'] else 'choose dish' if not code else row['issue']
    if row.get('unit')=='estimate':
        problem='confirm broad food category and assumed weight'
    return dict(o,code=code,dish=row.get('dish',o['name'].title()+' · choose recipe' if o['name']!='unknown' else 'Unresolved dish'),issue=problem,unit='g',
                source=row.get('source'),measure=row.get('measure'),serving=row.get('serving'))

def portion(i,iteration=0):
    i=i.copy()
    r=FOODS.get(i['code'])
    g,rule=None,'review'
    if r and supported(r):
        # A USDA unspecified quantity is a documented fallback for a non-piece serving.
        if r['unit']=='estimate':
            g,rule=r['serving'],'provisional'
        elif iteration and r['unspecified'] and i['container'] in ('plate','mound') and r['unit'] in ('cup','egg'):
            g,rule=r['unspecified'],'USDA default'
            i.update(measure='Quantity not specified',serving=g)
        elif iteration and i['container']=='bowl' and r['unit']=='bowl' and i['count']==1:
            # The reference bowl is an explicit scenario, never a measured capacity.
            ratio={'half':.5,'three_quarters':.75,'full':1,'unknown':.75}[i['fill']]
            return dict(i,grams=r['serving']*ratio,rule='bowl fill',low=r['serving']*.5,high=r['serving'])
        elif countable(r) and i['container']=='piece':
            g,rule=i['count']*r['serving'],'count'
        elif i['count']>1: i['issue']='check count unit'
        elif r['unit']=='plate' and i['container'] in ('mound','bowl','cup'): i['issue']='plate is not a side'
        else: g,rule=r['serving'],'serving'
    return dict(i,grams=g,rule=rule,low=None,high=None)

def scale(items):
    totals={}
    for k in KEYS:
        parts=[(FOODS[i['code']]['values'][k], i['grams']) for i in items if i.get('code') in FOODS and number(i.get('grams'))]
        totals[k]=math.fsum(v*(g/100) for v,g in parts) if parts and all(v is not None for v,g in parts) else None
    return totals
