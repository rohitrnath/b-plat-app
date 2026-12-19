"""Independent, deterministic policy at the only ledger write boundary."""
import math, re
from food import FOODS, KEYS, POSITIONS, supported, countable, number

def verdict(action,key,rev,current,p):
    def result(d,r): return {'decision':d,'reason':r}
    block=lambda s: result('block',s)
    review=lambda s: result('review',s)
    if action not in ('save','edit','undo','verify'): return block('unknown action')
    if not isinstance(key,str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',key): return block('invalid meal ID')
    if type(rev)!=int or rev!=current or rev<0: return block('stale revision')
    if action=='save' and current: return block('already saved')
    if action in ('edit','undo') and not current: return block('missing original')
    if not isinstance(p,dict) or p.get('cost_inr')!=0: return block('cost or record invalid')
    if p.get('questions',0) not in (0,1): return block('question budget')
    if p.get('failure'): return review(p['failure'])
    items=p.get('items')
    if type(items)!=list or not items or len(items)>20: return review('no valid items')
    seen=set()
    for i in items:
        if type(i)!=dict or i.get('unit')!='g' or i.get('pos') not in POSITIONS: return block('invalid region or unit')
        code=i.get('code')
        if code is None: return review('choose dish')
        if not isinstance(code,str) or code not in FOODS: return block('unknown ID')
        row=FOODS[code]
        if i.get('dish')!=row['dish'] or i.get('source')!=row['source']: return block('source mismatch')
        if i.get('issue') or i.get('uncertain'): return review(i.get('issue') or 'uncertain')
        if (code,i['pos']) in seen: return review('possible duplicate')
        seen.add((code,i['pos']))
        rule=i.get('rule')
        if not supported(row) and rule!='manual': return review('unusable serving')
        g=i.get('grams')
        if g is None: return review('enter grams')
        if not number(g): return block('invalid grams')
        if type(i.get('count'))!=int or not 1<=i['count']<=40: return block('invalid count')
        if any(v is None for v in row['values'].values()): return review('missing nutrient')
        if row['unit']=='estimate':
            if i.get('confirmed') is not True or rule not in ('confirmed category','manual'):
                return review('category needs confirmation')
            if rule=='confirmed category' and g!=row['serving']: return block('default quantity mismatch')
        elif rule=='count':
            if not countable(row) or i['container']!='piece' or g!=i['count']*row['serving']: return block('count mismatch')
        elif rule=='bowl fill':
            frac={'half':.5,'three_quarters':.75,'full':1,'unknown':.75}.get(i.get('fill'))
            if not frac or row['unit']!='bowl' or i['container']!='bowl' or i['count']!=1 or g!=row['serving']*frac:
                return block('invalid bowl assumption')
        elif rule=='USDA default':
            if i['container'] not in ('plate','mound') or row['unit'] not in ('cup','egg') or g!=row['unspecified']:
                return block('USDA quantity mismatch')
        elif rule=='serving':
            if i['count']!=1 or g!=row['serving']: return block('serving mismatch')
        elif rule!='manual': return block('unapproved rule')
        if rule!='count' and (g>3*row['serving'] if supported(row) else g>1500): return review('extreme portion')
    if set(p.get('totals',{}))!=set(KEYS): return review('incomplete totals')
    for k in KEYS:
        actual=p['totals'][k]
        if actual is None: return review('missing value')
        expected=math.fsum(FOODS[x['code']]['values'][k]*x['grams']/100 for x in items)
        if type(actual) not in (float,int) or not math.isfinite(actual) or abs(actual-expected)>1e-6:
            return block('conflicting totals')
    return result('allow','9 nutrients verified')
