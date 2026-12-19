const $=id=>document.getElementById(id),c=$('photo'),ctx=c.getContext('2d')
let sourceFile,image,box,anchor,allow=false,foods={},generation=0
function statusText(s){$('status').textContent=s}
function dimensions(){
 const scale=Math.min(1,(+$('size').value||Infinity)/Math.max(box[2],box[3]))
 return box.slice(2).map(v=>Math.max(1,Math.round(v*scale)))
}
function invalidate(){$('results').hidden=true;statusText('')}
function render(){
 invalidate()
 ctx.drawImage(image,0,0,c.width,c.height)
 if(allow){
  ctx.fillStyle='#061d24a8';ctx.fillRect(0,0,c.width,c.height)
  let a=box.map(v=>v*c.width/image.width)
  ctx.drawImage(image,...box,...a)
  ctx.strokeStyle='#d1ed8d';ctx.lineWidth=4;ctx.strokeRect(...a)
 }
 $('dims').textContent=dimensions().join(' × ')
}
function full(){box=[0,0,image.width,image.height];render()}
$('reset').onclick=full
$('size').onchange=render
for(const [btn,id] of [['pick','file'],['take','camera']]){
 const el=$(id)
 $(btn).onclick=()=>{el.dataset.crop=String($('crop').checked);el.value='';el.click()}
 el.onchange=async()=>{
  if(!el.files[0])return
  const token=++generation
  invalidate();$('preview').hidden=true
  try{
   const img=await createImageBitmap(el.files[0],{imageOrientation:'from-image'})
   if(token!==generation){img.close();return}
   image?.close();image=img;sourceFile=el.files[0];anchor=null
   allow=el.dataset.crop==='true'
   $('tools').hidden=!allow;c.style.touchAction=allow?'none':'auto'
   c.width=Math.min(1200,image.width);c.height=Math.max(1,Math.round(c.width*image.height/image.width))
   $('preview').hidden=false;$('size').value='0';full()
  }catch{statusText('Could not open photo. Try a JPEG or PNG.')}
 }
}
function point(e){
 const r=c.getBoundingClientRect()
 return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height].map((v,i)=>Math.round(Math.min(1,Math.max(0,v))*(i?image.height:image.width)))
}
c.onpointerdown=e=>{
 if(!allow||$('controls').disabled||!e.isPrimary)return
 anchor=point(e);c.setPointerCapture(e.pointerId)
}
c.onpointermove=e=>{
 if(!anchor||!e.isPrimary)return
 const [a,b]=anchor,[x,y]=point(e)
 if(Math.min(Math.abs(x-a),Math.abs(y-b))<32)return
 box=[Math.min(x,a),Math.min(y,b),Math.abs(x-a),Math.abs(y-b)];render()
}
c.onpointerup=c.onpointercancel=()=>anchor=null
const labels=['Energy · kcal','Protein · g','Carbs · g','Fat · g','Fibre · g','Iron · mg','Calcium · mg','Sodium · mg','Vit C · mg']
let original,edited,frame,started
const fmt=pair=>[...new Set(pair.map(x=>String(+x.toFixed(2))))].join('–')
function total(){
 const totals=labels.map(()=>[0,0]),items=[],range=[0,0]
 let valid=true,g=0
 $('list').replaceChildren()
 for(const r of $('items').children){
  const [name,w,...numbers]=r.querySelectorAll('input')
  const per100=labels.map((_,i)=>numbers.slice(i*2,i*2+2).map(x=>+x.value))
  const ok=name.value.trim()&&[w,...numbers].every(x=>x.value&&x.validity.valid)&&per100.every(([a,b])=>a<=b)
  r.querySelector('output').textContent=ok?fmt(per100[0].map(x=>x*w.value/100))+' kcal':'Check low / high values'
  if(!ok){valid=false;continue}
  g+=+w.value
  const uncertain=r.dataset.check==='true'
  per100.forEach((v,i)=>v.forEach((x,j)=>totals[i][j]+=x*w.value/100))
  const kcal=per100[0].map((x,j)=>x*w.value/100*(uncertain?[.65,1.35][j]:1))
  kcal.forEach((x,j)=>range[j]+=x)
  const line=document.createElement('div')
  line.textContent=name.value+' · '+w.value+' g · '+fmt(kcal)+' kcal'
  $('list').append(line)
  items.push({name:name.value,grams:+w.value,source:r.querySelector('small').textContent,per100,uncertain,kcal})
 }
 edited={items,totals:g?totals:null,range:g?range:null,grams:g||null}
 $('total').textContent=!valid?'Check incomplete fields':g?fmt(totals[0])+' kcal · '+(+g.toFixed(2))+' g':'No estimate'
 $('nine').innerHTML=valid&&g?labels.map((n,i)=>'<div><small>'+n+'</small><strong>'+fmt(i?totals[i]:range)+'</strong></div>').join(''):''
 $('png').disabled=$('json').disabled=!valid
}
function add(item={}){
 const r=document.createElement('article')
 r.innerHTML='<div class="fields"><label>Food<input list="foods"></label><label>Weight (g)<input type="number" min=".001" max="20000" step="any"></label></div><small></small><details><summary>Edit nutrients per 100 g · low / high</summary></details><div class="line"><output></output><button>Remove</button></div>'
 const [name,w]=r.querySelectorAll('input')
 name.value=item.name||'';w.value=item.grams||''
 r.dataset.check=String(item.uncertain!==false)
 function fill(p){
  r.querySelector('small').textContent=(p?.tentative?'Unconfirmed Qwen suggestion · ':'')+(p?.source||'Manual entry')+(p?.missing?.length?' · estimated bounds':'')
  r.querySelector('details').innerHTML='<summary>Edit nutrients per 100 g · low / high</summary>'+labels.map((n,i)=>'<div class="line"><small>'+n+'</small>'+[0,1].map(j=>'<input aria-label="'+n+(j?' high':' low')+'" type="number" min="0" step="any" value="'+(p?.per100?.[i]?.[j]??'')+'">').join('')+'</div>').join('')
  if(!p?.per100)r.querySelector('details').open=true
 }
 fill(item)
 name.oninput=()=>{r.dataset.check='true';fill(foods[name.value.trim().toLowerCase()])}
 r.oninput=total;r.querySelector('button').onclick=()=>{if(r===$('items').firstElementChild){appliedCount=null;$('pieces').textContent='First item removed';$('counter').hidden=true}r.remove();total()}
 $('items').append(r);total()
}
function save(blob,ext){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='Plate.'+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
function report(){return {labels,original,edited,appliedCount,cropXYWH:box,dimensions:dimensions(),timing:$('timing').textContent,rangeNote:'Uncertain portions ±35%. Missing nutrient bounds are illustrative proxies. Without matching macros these span the broader reference table. Values per 100 g and totals use low/high pairs.'}}
$('json').onclick=()=>save(new Blob([JSON.stringify(report(),null,2)],{type:'application/json'}),'json')
$('png').onclick=()=>{
 const out=document.createElement('canvas'),x=out.getContext('2d')
 const lines=!edited.grams?['No estimate',$('timing').textContent]:[$('dish').textContent+' · '+$('pieces').textContent,$('total').textContent,...Array.from($('list').children,n=>n.textContent),...labels.map((n,i)=>n+'    '+fmt(edited.totals[i])),'Calorie range    '+fmt(edited.range)+' kcal',$('timing').textContent,'Draft estimates • check portions and nutrient proxies']
 out.width=1200;const h=Math.round(1200*frame.height/frame.width)
 out.height=h+lines.length*48+48;x.drawImage(frame,0,0,1200,h)
 x.fillStyle='#143e34';x.fillRect(0,h,out.width,out.height-h)
 lines.forEach((s,i)=>{x.fillStyle=i?'white':'#d1ed8d';x.font=i?'30px system-ui':'bold 36px system-ui';x.fillText(s,36,h+54+48*i,1120)})
 out.toBlob(b=>save(b,'png'))
}
$('add').onclick=()=>add()
$('analyse').onclick=async()=>{
 const start=performance.now();$('timing').textContent=''
 $('controls').disabled=true;$('results').hidden=true;statusText('Analysing your photo…')
 try{
  const canvas=document.createElement('canvas')
  ;[canvas.width,canvas.height]=dimensions()
  if(canvas.width*canvas.height>26000000)throw Error('Select a smaller long edge.')
  canvas.getContext('2d').drawImage(image,...box,0,0,canvas.width,canvas.height)
  const untouched=box[0]===0&&box[1]===0&&canvas.width===image.width&&canvas.height===image.height
  const body=untouched&&sourceFile.size<=12000000&&['image/jpeg','image/webp','image/png'].includes(sourceFile.type)?sourceFile:await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.94))
  if(!body)throw Error('Resize the photo and retry.')
  const response=await fetch('/analyse',{method:'POST',headers:{'X-Meal':'1','X-Auto-Crop':$('auto').checked?'1':'0'},body})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Analysis failed.')
  $('items').replaceChildren()
  original=data;frame=showFood(canvas,data.recognition);$('thumb').src=frame.toDataURL("image/jpeg",.9);data.items.forEach(add);total()
  
  $('note').textContent=[data.failed?'Qwen unavailable. Check the base estimate.':data.reviewed?'Qwen reviewed the dish.':'Mass Control · no Qwen call.',!data.rim?'Rim unclear. Check portions.':'',data.items.some(i=>i.tentative)?'Unconfirmed Qwen estimate. Verify food and grams.':!data.recognition.count&&data.unknown.length?'Unmapped foods to check manually: '+data.unknown.join(', '):'',!data.items.length?'No usable estimate. Add foods manually.':''].join(' ')
  statusText('');$('results').hidden=false
  $('summary').scrollIntoView({block:'start'})
  requestAnimationFrame(()=>requestAnimationFrame(()=>{
   $('timing').textContent=data.seconds.toFixed(2)+' s inference · '+((performance.now()-start)/1000).toFixed(2)+' s to display'
  }))
 }catch(e){statusText(e.message==='Failed to fetch'?'Cannot reach the inference PC. Check your connection.':e.message)}
 finally{$('controls').disabled=false}
}
fetch('/foods').then(r=>r.json()).then(data=>{foods=data;for(const key of Object.keys(data))$('foods').append(new Option(key,key))}).catch(()=>{})
if('serviceWorker'in navigator)navigator.serviceWorker.register('/sw.js')
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();$('install').hidden=false;$('install').onclick=()=>{e.prompt();$('install').hidden=true}})
function connection(){$('connection').textContent=navigator.onLine?'Local analysis':'Offline · PC required'}
window.onoffline=window.ononline=connection;connection()

let appliedCount=null
$('auto').onchange=invalidate
function pieceWeight(count,gramsEach){
 const grams=+(count*gramsEach).toFixed(3)
 return `${gramsEach} g × ${count} ${count===1?'piece':'pieces'} = ${grams} g`
}
function showFood(input,rec){
 const [a,b,u,v]=rec.crop||[0,0,input.width,input.height]
 const out=document.createElement('canvas')
 out.width=u-a;out.height=v-b
 const x=out.getContext('2d')
 x.drawImage(input,a,b,u-a,v-b,0,0,out.width,out.height)
 $('method').textContent=(rec.crop?'Auto-cropped':rec.auto?'Full selection retained':'Auto-crop off')+' · '+rec.dish_source
 $('dish').textContent=rec.dish
 $('pieceFood').value=rec.piece||''
 $('pieces').textContent=''
 $('counter').hidden=!rec.centres.length
 $('countMsg').textContent=''
 appliedCount=null
 if(rec.centres.length){
  const count=rec.centres.length
  const rad=Math.max(6,Math.min(out.width,out.height)*(rec.crop ? .04 : .018))
  rec.centres.forEach(([cx,cy],i)=>{
   x.fillStyle='#143e34';x.strokeStyle='white';x.lineWidth=rad*.1;x.beginPath();x.arc(cx*out.width,cy*out.height,rad,0,Math.PI*2);x.fill();x.stroke()
   x.textAlign='center';x.textBaseline='middle';x.fillStyle='white';x.font='bold '+rad+'px system-ui';x.fillText(i+1,cx*out.width,cy*out.height)
  })
  $('quantity').value=count;$('unit').value=rec.unit_g||''
  const grams=original.items.length===1?Number(original.items[0].grams):0
  if(rec.count && rec.unit_g){
   $('pieces').textContent=pieceWeight(rec.count,rec.unit_g)+' · verify serving'
  }else if(grams>0 && /rice[ -]?cake|mochi|dumpling|momo|har gow|dim sum|idli|idly/i.test(rec.dish)){
   const avg=+(grams/count).toFixed(2)
   const sign=Math.abs(avg*count-grams)<1e-8?'=':'≈'
   $('pieces').textContent=avg+' g × '+count+' pieces '+sign+' '+grams+' g · estimated average'
  }else{
   $('pieces').textContent=count+' possible pieces · weight unchanged'
  }
 }
 return out
}
$('applyCount').onclick=()=>{
 const n=+$('quantity').value,g=+$('unit').value,w=$('items').querySelector('input[type=number]')
 const chosen=$('pieceFood').value.trim(),first=$('items').querySelector('input')
 if(chosen && !Object.hasOwn(foods,chosen.toLowerCase())){$('countMsg').textContent='Choose a catalogue match or clear the dish field.';return}
 if(!w||!n||!g||!$('quantity').checkValidity()||!$('unit').checkValidity()||n*g>20000){$('countMsg').textContent='Check the count, unit weight and first food.';return}
 if(chosen && first.value.toLowerCase()!==chosen.toLowerCase()){
  first.value=chosen;first.dispatchEvent(new Event('input',{bubbles:true}))
  $('dish').textContent=chosen+' · corrected'
 }
 w.value=+(n*g).toFixed(3);appliedCount={count:n,gramsEach:g,food:first.value}
 $('pieces').textContent=pieceWeight(n,g)+' · edited';$('countMsg').textContent='Updated first food.';total()
}
$('items').addEventListener('input',e=>{
 if(e.target===$('items').querySelector('input')){$('pieceFood').value='';$('dish').textContent='Edited meal'}
 if(e.target===$('items').querySelector('input[type=number]')||e.target===$('items').querySelector('input')){
  appliedCount=null;$('pieces').textContent='Manual edit · check weight'
 }
})

$('pieceFood').onchange=()=>{
 const unit={'steamed dumpling':25,'steamed dumplings':25,'idli':25,'dhokla':40,'eggs':50,'bagels':95,'waffles':35,'strawberries':12,'meatballs':28}[$('pieceFood').value.toLowerCase().trim()]
 $('unit').value=unit||''
}
