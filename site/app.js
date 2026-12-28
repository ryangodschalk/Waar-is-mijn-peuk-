{
const $=i=>document.getElementById(i), DAG=['maandag','dinsdag','woensdag','donderdag','vrijdag','zaterdag','zondag'];
// adres en openbare sleutel van de opslag voor toegevoegde winkels; leeg = alleen op de eigen telefoon bewaren
const OPSLAG={url:'',key:''};
const SOORT={a:'Toegevoegd door een bezoeker',t:'Tabakszaak',g:'Gemakszaak of boekhandel',f:'Tankstation'};
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const uur=m=>{m%=1440;return String(m/60|0).padStart(2,'0')+':'+String(m%60).padStart(2,'0')};
const load=async f=>{const r=await fetch('data/'+f);if(!r.ok)throw Error(f);return r.json()};

// ---- tijd: altijd Nederlandse klok, ook als de telefoon anders staat ----
function nuNL(d=new Date()){
  const p=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Amsterdam',year:'numeric',month:'numeric',day:'numeric',hour:'numeric',minute:'numeric',hourCycle:'h23'}).formatToParts(d).map(x=>[x.type,+x.value]));
  const day=(new Date(Date.UTC(p.year,p.month-1,p.day)).getUTCDay()+6)%7;
  return {y:p.year,m:p.month,d:p.day,day,min:p.hour*60+p.minute};
}
function feestdag({y,m,d}){
  const a=y%19,b=y/100|0,c=y%100,h=(19*a+b-(b>>2)-((b-((b+8)/25|0)+1)/3|0)+15)%30,l=(32+2*(b%4)+2*(c>>2)-h-c%4)%7,k=(a+11*h+22*l)/451|0,q=h+l-7*k+114;
  const pasen=Date.UTC(y,(q/31|0)-1,q%31+1),n=(Date.UTC(y,m-1,d)-pasen)/864e5;
  const kd=new Date(Date.UTC(y,3,27)).getUTCDay()===0?26:27;
  return {'1-1':'Nieuwjaarsdag','12-25':'Eerste kerstdag','12-26':'Tweede kerstdag',['4-'+kd]:'Koningsdag','5-5':'Bevrijdingsdag'}[m+'-'+d]||{0:'Eerste paasdag',1:'Tweede paasdag',39:'Hemelvaartsdag',49:'Eerste pinksterdag',50:'Tweede pinksterdag'}[n]||'';
}
const plus=(t,i)=>{const d=new Date(Date.UTC(t.y,t.m-1,t.d+i));return {y:d.getUTCFullYear(),m:d.getUTCMonth()+1,d:d.getUTCDate(),day:(d.getUTCDay()+6)%7}};
const iso=t=>`${t.y}-${String(t.m).padStart(2,'0')}-${String(t.d).padStart(2,'0')}`;
const dicht5mei=t=>feestdag(t)&&!(t.m===5&&t.d===5&&feestdag(t)==='Bevrijdingsdag'); // op 5 mei zijn de meeste winkels gewoon open
// rooster van dag t+i; vaag = feestdag waarvoor deze winkel geen tijden opgeeft
function dag(w,x,t,i){const q=plus(t,i),s=x&&x[iso(q)];return {r:s||w[q.day],day:q.day,vaag:!s&&!!dicht5mei(q)}}
const rtekst=r=>r.length?r.map(v=>v[0]===0&&v[1]>=1440?'hele dag':uur(v[0])+' – '+uur(v[1])).join(' en '):'gesloten';
// status: 1 open, 0 dicht, -1 onbekend. straks = gekozen moment in plaats van nu
function status(w,nu,x,straks){
  if(!w)return {s:-1,t:'Openingstijden onbekend'};
  if(!x&&w.every(r=>r.length===1&&r[0][0]===0&&r[0][1]>=1440))return {s:1,t:'Dag en nacht open'};
  const v0=dag(w,x,nu,0);
  if(v0.vaag)return {s:-1,t:`${feestdag(nu)}: tijden niet bekend. Normaal ${rtekst(v0.r)}`};
  const hit=v0.r.find(r=>r[0]<=nu.min&&nu.min<r[1]);
  if(hit){
    let e=hit[1],n=0;
    while(e>=1440&&n<7){const v=dag(w,x,nu,++n);const h=!v.vaag&&v.r.find(r=>r[0]===0);if(!h)break;e=h[1]}
    return {s:1,t:'Open tot '+(e>=1440?'00:00':uur(e))};
  }
  for(let i=0;i<8;i++){
    const q=dag(w,x,nu,i);if(q.vaag)continue;
    const v=q.r.filter(r=>i||r[0]>nu.min).sort((a,b)=>a[0]-b[0])[0];
    if(v)return {s:0,t:`Dicht, opent ${i===0?'':i===1&&!straks?'morgen ':DAG[q.day]+' '}om ${uur(v[0])}`};
  }
  return {s:0,t:'Dicht'};
}
// ---- gecodeerde lijnen lezen ----
function dec(s){const o=[];let i=0,x=0,y=0;while(i<s.length){for(let k=0;k<2;k++){let b,h=0,r=0;do{b=s.charCodeAt(i++)-63;r|=(b&31)<<h;h+=5}while(b>=32);r=r&1?~(r>>1):r>>1;k?x+=r:y+=r}o.push(x/1e5,y/1e5)}return o}
const RAD=Math.PI/180,mx=x=>(x+180)/360,my=y=>(1-Math.asinh(Math.tan(y*RAD))/Math.PI)/2;
function lijn(s){const p=dec(s),n=p.length,o=new Float64Array(n);let a=9,b=9,c=-9,d=-9;for(let i=0;i<n;i+=2){const x=o[i]=mx(p[i]),y=o[i+1]=my(p[i+1]);if(x<a)a=x;if(x>c)c=x;if(y<b)b=y;if(y>d)d=y}return {p:o,b:[a,b,c,d]}}
const raakt=(b,v)=>b[0]<v[2]&&b[2]>v[0]&&b[1]<v[3]&&b[3]>v[1];

let moment=null,meldingen={},ik=null,basis=null,plaatsen=[],pc4=[],winkels=[],zicht=[],gekozen=null,midden=null,nu=nuNL(),wegIx=new Set();
const bundels=new Map(),bundel=f=>{if(!bundels.has(f))bundels.set(f,load(f).catch(e=>{bundels.delete(f);throw e}));return bundels.get(f)};
const wegen=new Map(),aan={open:false,t:true,g:true,f:true,a:true};
try{const v=JSON.parse(localStorage.getItem('cig-filters'));if(v)for(const k in aan)if(typeof v[k]==='boolean')aan[k]=v[k]}catch{}

const kaart=L.map('kaart',{center:[52.2,5.3],zoom:8,minZoom:7,maxZoom:18,maxBounds:[[50.2,2.2],[54.1,8.2]],zoomControl:false,attributionControl:false});
L.control.zoom({position:'topright',zoomInTitle:'Inzoomen',zoomOutTitle:'Uitzoomen'}).addTo(kaart);
L.control.attribution({prefix:false,position:'bottomright'}).addAttribution('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, <a href="https://docs.overturemaps.org/attribution/">Overture</a>').addTo(kaart);

let K={};
function kleuren(){const p=document.createElement('i');document.body.append(p);for(const k of['land','water','road','edge','main','shut','unk','hit','ink','bg','soft']){p.style.color=`var(--${k})`;K[k]=getComputedStyle(p).color}p.remove()}
kleuren();

function haalWegen(v){ // v in mercator 0..1
  const lon=x=>x*360-180,lat=y=>Math.atan(Math.sinh(Math.PI*(1-2*y)))/RAD,uit=[];
  for(let X=Math.floor(lon(v[0])/.25-.15);X<=Math.floor(lon(v[2])/.25+.15);X++)for(let Y=Math.floor(lat(v[3])/.15-.15);Y<=Math.floor(lat(v[1])/.15+.15);Y++){
    const k=X+'_'+Y;if(!wegIx.has(k))continue;
    if(!wegen.has(k))wegen.set(k,bundel(`w${X>>1}-${Y>>1}.json`).then(r=>{const g=r[k].map(l=>l.map(lijn));wegen.set(k,g);return g}).catch(()=>{wegen.delete(k);return null}));
    uit.push(wegen.get(k));
  }
  return uit;
}
const Grond=L.GridLayer.extend({createTile(c,klaar){
  const t=document.createElement('canvas'),d=Math.min(2,devicePixelRatio||1);t.width=t.height=256*d;
  const n=2**c.z,S=256*n,v=[c.x/n,c.y/n,(c.x+1)/n,(c.y+1)/n],g=t.getContext('2d');
  const teken=lagen=>{
    g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,256,256);
    const pad=l=>{const p=l.p;g.moveTo((p[0]-v[0])*S,(p[1]-v[1])*S);for(let i=2;i<p.length;i+=2)g.lineTo((p[i]-v[0])*S,(p[i+1]-v[1])*S)};
    const vlak=(P,k)=>{g.fillStyle=k;g.beginPath();for(const r of P)if(raakt(r[0].b,v))for(const l of r)pad(l);g.fill('evenodd')};
    if(!basis)return;
    vlak(basis.land,K.land);vlak(basis.water,K.water);
    g.lineCap=g.lineJoin='round';const m=[4/S,4/S],w=[v[0]-m[0],v[1]-m[1],v[2]+m[0],v[3]+m[1]];
    const streep=(L,k,b)=>{g.strokeStyle=k;g.lineWidth=b;g.beginPath();for(const l of L)if(raakt(l.b,w))pad(l);g.stroke()};
    const z=c.z,f=2**(z-14);
    if(lagen){
      const B=[Math.max(1.4,5*f),Math.max(1,3.6*f),Math.max(.6,2.6*f),Math.max(2,6*f)],o=[2,1,0,3].filter(i=>i!==2||z>=13);
      if(z>=13)for(const i of o)for(const r of lagen)streep(r[i],K.edge,B[i]+1.4);
      for(const i of o)for(const r of lagen)streep(r[i],i===3?K.main:z>=13?K.road:K.edge,B[i]);
    }else streep(basis.roads,K.main,z<9?1:2);
  };
  if(c.z<11){teken();setTimeout(klaar,0)}
  else{const r=haalWegen(v);if(r.every(Array.isArray)){teken(r);setTimeout(klaar,0)}else Promise.all(r).then(a=>{teken(a.filter(Boolean));klaar()})}
  return t}});
const grond=new Grond({updateWhenZooming:false,keepBuffer:1}).addTo(kaart);

// punten en plaatsnamen op één canvas boven de kaart
const Punten=L.Layer.extend({
  onAdd(m){this.c=L.DomUtil.create('canvas','leaflet-zoom-hide',m.getPane('overlayPane'));this.c.style.pointerEvents='none';m.on('moveend zoomend resize',this.teken,this);this.teken()},
  teken(){const m=kaart,s=m.getSize(),d=Math.min(2,devicePixelRatio||1),c=this.c,px=80,W=s.x+2*px,H=s.y+2*px;
    c.width=W*d;c.height=H*d;c.style.width=W+'px';c.style.height=H+'px';L.DomUtil.setPosition(c,m.containerPointToLayerPoint([-px,-px]));
    const g=c.getContext('2d');g.scale(d,d);const z=m.getZoom(),R=z<9?2:z<11?3:z<13?5:8;
    const xy=(a,o)=>{const p=m.latLngToContainerPoint([a,o]);return [p.x+px,p.y+px]};
    // plaatsnamen eerst, zodat de punten erbovenop liggen
    g.textAlign='center';g.lineJoin='round';g.strokeStyle=K.land;g.fillStyle=K.ink;const bez=[];let n=0;
    const min=z<8?150000:z<9?90000:z<10?40000:z<11?15000:z<12?4000:0;
    if(z<16)for(const p of plaatsen){if(p[3]<min||n>70)break;if(p.alias)continue;const [x,y]=xy(p[2],p[1]);if(x<0||y<0||x>W||y>H)continue;
      const f=p[3]>1e5?15:p[3]>2e4?14:13;g.font=`500 ${f}px "Hanken Grotesk",sans-serif`;const w=g.measureText(p[0]).width/2+6,b=[x-w,y-f-16,x+w,y-6];
      if(bez.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]))continue;bez.push(b);n++;g.lineWidth=4;g.strokeText(p[0],x,y-12);g.fillText(p[0],x,y-12)}
    const rk={0:K.shut,1:K.hit,'-1':K.unk};
    for(const s of[0,-1,1]){g.fillStyle=rk[s];g.strokeStyle=K.bg;g.lineWidth=z<11?.8:2;for(const w of zicht)if(w.st.s===s){const [x,y]=xy(w.la,w.lo);if(x<-9||y<-9||x>W+9||y>H+9)continue;g.beginPath();g.arc(x,y,R,0,7);g.fill();g.stroke()}}
    if(ik){const [x,y]=xy(ik[0],ik[1]);g.fillStyle='#1769d2';g.strokeStyle='#fff';g.lineWidth=3;g.beginPath();g.arc(x,y,8,0,7);g.fill();g.stroke()}
    if(gekozen){const [x,y]=xy(gekozen.la,gekozen.lo);g.fillStyle=rk[gekozen.st.s];g.strokeStyle=K.ink;g.lineWidth=4;g.beginPath();g.arc(x,y,12,0,7);g.fill();g.stroke()}
  }});
const punten=new Punten().addTo(kaart);

const afstand=(a,b)=>Math.hypot(a[0]-b[0],(a[1]-b[1])*.615)*111.195;
const km=k=>k<1?Math.max(10,Math.round(k*100)*10)+' m':k.toLocaleString('nl-NL',{maximumFractionDigits:1})+' km';
function filter(){
  const echt=nuNL();if(moment&&(iso(moment)+uur(moment.min)<iso(echt)+uur(echt.min)))moment=null; // moment voorbij
  nu=moment||echt;for(const w of winkels){w.st=status(w.w,nu,w.fe,!!moment);if(w.pomp===2)w.st.t='Pomp dag en nacht open, winkeltijden onbekend'}
  zicht=winkels.filter(w=>aan[w.k]&&!verborgen(w)&&(!(aan.open||moment)||w.st.s===1));
  for(const k in aan)$('f-'+k).setAttribute('aria-pressed',aan[k]&&!(k==='open'&&moment));
  $('f-om').setAttribute('aria-pressed',!!moment);$('f-om').textContent=moment?`Open ${wanneer()}`:'Open om…';
  const f=feestdag(nu);$('feest').hidden=!f;$('feest').textContent=f?`${moment?DAG[nu.day][0].toUpperCase()+DAG[nu.day].slice(1):'Vandaag'} is het ${f}. Bij "${moment?'Open om':'Nu open'}" staan alleen plekken waarvan de tijden op die dag bekend zijn.`:'';
  const av=nu.m===12&&{5:'Pakjesavond',24:'Kerstavond',31:'Oudejaarsdag'}[nu.d];if(!f&&av){$('feest').hidden=false;$('feest').textContent=`${av}: winkels sluiten vaak eerder dan hier staat.`}
  punten.teken();lijst();
}
function lijst(){
  const c=kaart.getCenter(),m=midden||{la:c.lat,lo:c.lng,n:''},b=kaart.getBounds();
  let r=zicht.filter(w=>b.contains([w.la,w.lo]));const n=r.length;
  r.forEach(w=>w.d=afstand([w.la,w.lo],[m.la,m.lo]));r.sort((a,b)=>a.d-b.d);r=r.slice(0,60);
  $('kop').textContent=n?`${n.toLocaleString('nl-NL')} ${n===1?'verkooppunt':'verkooppunten'} ${moment?`open ${wanneer()}`:'op de kaart'}${midden?`, dichtst bij ${m.n} eerst`:''}`:moment?`Niets open ${wanneer()} met bekende tijden in dit gebied. Zoom uit of kies een ander moment.`:aan.open?'Niets open met bekende tijden in dit gebied. Zoom uit of zet "Nu open" uit.':'Geen verkooppunten in dit gebied. Zoom uit of zet een filter aan.';
  $('lijst').innerHTML=r.map(w=>`<button class="rij" data-i="${w.i}"><b>${esc(w.n)}</b><span>${midden?km(w.d):''}</span><span>${esc([w.s,w.c].filter(Boolean).join(', ')||SOORT[w.k])}</span><span></span><span class="st ${w.st.s===1?'open':''}">${w.st.t}</span></button>`).join('');
}
function toon(w,vlieg){
  if(!$('nieuw').hidden){$('nieuw').hidden=$('kruis').hidden=true}
  $('toevoegen').hidden=!!w;gekozen=w;$('info').hidden=!w;$('lijst').hidden=$('kop').hidden=$('over').hidden=!!w;punten.teken();if(!w)return;
  const plek=[w.s,w.c].filter(Boolean).join(', '),zeker=w.k==='a'?(w.zelf?'Alleen jij ziet deze plek. Volgens jou verkopen ze hier tabak':'Volgens een bezoeker verkopen ze hier tabak'):w.k==='t'||w.z===2?'Verkoopt tabak':w.z===1?'Verkoopt meestal tabak':'Verkoopt mogelijk tabak, bel voor de zekerheid';
  const tijd=w.w?`<table>${w.w.map((r,i)=>`<tr${i===nu.day?' class="nu"':''}><td>${DAG[i]}</td><td>${r.length?r.map(x=>x[0]===0&&x[1]>=1440?'hele dag':uur(x[0])+' – '+uur(x[1])).join('<br>'):'gesloten'}</td></tr>`).join('')}</table>`:'<p>Van deze winkel zijn geen openingstijden bekend.</p>';
  const tel=String(w.p).split(/[;,]/)[0].replace(/[^+\d]/g,'');
  $('info').innerHTML=`<button class="knop licht" id="terug">Terug naar de lijst</button><h2>${esc(w.n)}</h2><p>${esc(plek||'Adres onbekend')}</p><p class="${w.st.s===1?'open':''}">${moment?wanneer()[0].toUpperCase()+wanneer().slice(1)+': ':''}${w.st.t}</p><p class="klein">${SOORT[w.k]}. ${zeker}.</p>
  <a class="knop" target="_blank" rel="noopener" href="https://maps.apple.com/?daddr=${w.la},${w.lo}">Route in Apple Kaarten</a><a class="knop licht" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([w.n,plek].filter(Boolean).join(', ')||w.la+','+w.lo)}">${w.w?'Google Maps':'Tijden op Google Maps'}</a>
  ${tijd}${feestregels(w)}${w.wis?`<p class="klein">Niet elke week gelijk. Volledige opgave: ${esc(w.wis)}</p>`:''}${w.pomp===1&&w.w?'<p class="klein">Dit zijn de tijden van het tankstation. De winkel kan eerder dichtgaan.</p>':''}${tel?`<p>Telefoon: <a href="tel:${tel}" style="color:inherit">${esc(tel)}</a></p>`:''}
  <p class="klein">${w.keten?(String(w.keten).startsWith('https://')?`<a target="_blank" rel="noopener" href="${esc(w.keten)}">${w.eigen?'Tijden van de site van de winkel':'Tijden van de winkelketen zelf'}</a>. `:'Tijden van de winkelketen zelf. '):''}${w.w&&w.dt?'Tijden gecontroleerd op '+esc(w.dt)+'. ':''}${w.o?`<a target="_blank" rel="noopener" href="https://www.openstreetmap.org/${{n:'node',w:'way',r:'relation'}[w.o[0]]}/${w.o.slice(1)}">Bekijk op OpenStreetMap</a>`:''}</p>`;
  if(w.zelf){$('info').insertAdjacentHTML('beforeend','<button class="knop licht" id="zelf-weg">Verwijder deze plek</button>');$('zelf-weg').onclick=()=>{eigen=eigen.filter(e=>e.id!==w.id);bewaarEigen();toon(null);voegSamen()}}
  else{$('info').insertAdjacentHTML('beforeend',meldblok(w));meldknoppen(w)}
  $('info').scrollTop=0;$('terug').onclick=()=>toon(null);
  if(vlieg)kaart.setView([w.la,w.lo],Math.max(15,kaart.getZoom()));
}
// ---- open op een gekozen moment ----
function wanneer(){const e=nuNL(),i=[0,1,2,3,4,5,6].find(i=>iso(plus(e,i))===iso(moment));return (i===0?'vandaag':i===1?'morgen':DAG[moment.day])+' om '+uur(moment.min)}
function kies(i,min){const e=nuNL();moment={...plus(e,i),min};aan.open=false;try{localStorage.setItem('cig-filters',JSON.stringify(aan))}catch{}$('om').hidden=true;$('f-om').setAttribute('aria-expanded',false);toon(null);filter()}
$('f-om').onclick=()=>{
  const open=$('om').hidden;$('om').hidden=!open;$('f-om').setAttribute('aria-expanded',open);if(!open)return;
  const e=nuNL();$('om-dag').innerHTML=[0,1,2,3,4,5,6].map(i=>{const q=plus(e,i);return `<option value="${i}">${i===0?'Vandaag':i===1?'Morgen':DAG[q.day][0].toUpperCase()+DAG[q.day].slice(1)} ${q.d}-${q.m}</option>`}).join('');
  if(moment){$('om-dag').value=[0,1,2,3,4,5,6].find(i=>iso(plus(e,i))===iso(moment))??0;$('om-tijd').value=uur(moment.min)}
  $('om-avond').hidden=e.min>=22*60;$('om-uit').hidden=!moment;$('om-fout').hidden=true;
};
$('om-avond').onclick=()=>kies(0,22*60);$('om-ochtend').onclick=()=>kies(1,8*60);
$('om-uit').onclick=()=>{moment=null;$('om').hidden=true;toon(null);filter()};
$('om-form').onsubmit=e=>{e.preventDefault();const m=$('om-tijd').value.match(/^(\d\d):(\d\d)/),i=+$('om-dag').value;if(!m)return;const min=m[1]*60+ +m[2];
  if(i===0&&min<nuNL().min){$('om-fout').hidden=false;return}kies(i,min)};
// ---- feestdagen in het rooster van een winkel ----
function feestregels(w){
  if(!w.w)return '';const e=nuNL(),r=[];
  for(let i=0;i<14;i++){const q=plus(e,i),f=feestdag(q);if(!f)continue;const x=w.fe&&w.fe[iso(q)];if(x||dicht5mei(q))r.push(`${f} (${q.d}-${q.m}): ${x?rtekst(x):'tijden niet bekend, bel of kijk op de site'}`)}
  return r.length?`<p><b>Feestdagen</b><br>${r.map(esc).join('<br>')}</p>`:'';
}
// ---- winkel toevoegen ----
let basisWinkels=[],eigen=[],gedeeld=[];
try{const v=JSON.parse(localStorage.getItem('cig-eigen'));if(Array.isArray(v))eigen=v.filter(goedeplek)}catch{}
function goedeweek(w){return w===null||Array.isArray(w)&&w.length===7&&w.every(r=>Array.isArray(r)&&r.every(x=>Array.isArray(x)&&x.length===2&&x.every(Number.isFinite)))}
function goedeplek(e){return e&&typeof e.n==='string'&&typeof e.s==='string'&&Number.isFinite(e.la)&&Number.isFinite(e.lo)&&goedeweek(e.w)}
function bewaarEigen(){try{localStorage.setItem('cig-eigen',JSON.stringify(eigen));return true}catch{return false}}
function voegSamen(){
  const plek=(e,zelf)=>({n:e.n,k:'a',z:1,la:e.la,lo:e.lo,s:e.s,c:'',p:'',w:e.w,dt:'',o:'',id:e.id,zelf});
  const dubbel=g=>eigen.some(e=>afstand([e.la,e.lo],[g.la,g.lo])<.05&&e.n.toLowerCase()===g.n.toLowerCase());
  winkels=[...basisWinkels,...eigen.map(e=>plek(e,true)),...gedeeld.filter(g=>!dubbel(g)).map(g=>plek(g,false))];
  winkels.forEach((w,i)=>w.i=i);$('f-a').hidden=winkels.length===basisWinkels.length;filter();
}
async function haalGedeeld(){
  if(!OPSLAG.url)return;
  try{const r=await fetch(`${OPSLAG.url}/rest/v1/toegevoegd?select=id,naam,adres,lat,lon,week&limit=5000`,{headers:{apikey:OPSLAG.key}});if(!r.ok)return;
    gedeeld=(await r.json()).map(x=>({id:x.id,n:x.naam,s:x.adres,la:x.lat,lo:x.lon,w:x.week})).filter(goedeplek);voegSamen()}catch{}
}
function nieuwOpen(o){toon(null);$('nieuw').hidden=$('kruis').hidden=!o;$('lijst').hidden=$('kop').hidden=$('over').hidden=$('toevoegen').hidden=o;$('nieuw-fout').textContent='';if(o){$('nieuw').scrollTop=0;if(kaart.getZoom()<16)kaart.setZoom(16)}}
$('toevoegen').onclick=()=>{$('nieuw-form').reset();$('nieuw-klaar').hidden=true;$('nieuw-form').hidden=false;nieuwOpen(true)};
$('nieuw-terug').onclick=()=>nieuwOpen(false);
$('n-tijd').onchange=()=>{$('n-tijden').hidden=!$('n-tijd').checked};
$('nieuw-form').onsubmit=async ev=>{
  ev.preventDefault();const fout=t=>{$('nieuw-fout').textContent=t},c=kaart.getCenter(),n=$('n-naam').value.trim(),s=$('n-adres').value.trim();
  if(n.length<2)return fout('Vul de naam van de winkel in.');
  if(/https?:|www\./i.test(n+' '+s))return fout('Een link kan hier niet.');
  if(c.lat<50.7||c.lat>53.6||c.lng<3.3||c.lng>7.3)return fout('Zet het kruis op een plek in Nederland.');
  if(kaart.getZoom()<15)return fout('Zoom verder in, zodat het kruis precies op de winkel staat.');
  let w=null;
  if($('n-tijd').checked){
    const lees=d=>{const a=$('n-'+d+'-van').value,b=$('n-'+d+'-tot').value;if(!a&&!b)return [];if(!a||!b)return null;const m=t=>t.slice(0,2)*60+ +t.slice(3,5);return [m(a),m(b)]};
    const v=['week','za','zo'].map(lees);if(v.includes(null))return fout('Vul bij elke dag allebei de tijden in, of laat ze allebei leeg.');
    if(v.every(x=>!x.length))return fout('Vul minstens één dag in, of zet de openingstijden uit.');
    w=[0,0,0,0,0,1,2].map(i=>v[i]);const uit=w.map(()=>[]);
    // na middernacht open: de rest hoort bij de volgende dag
    w.forEach((x,i)=>{if(!x.length)return;if(x[1]>x[0])uit[i].push([x[0],x[1]]);else{uit[i].push([x[0],1440]);if(x[1])uit[(i+1)%7].unshift([0,x[1]])}});w=uit;
  }
  const e={id:'z'+Date.now(),n,s,la:+c.lat.toFixed(5),lo:+c.lng.toFixed(5),w};
  if(winkels.some(x=>x.n.toLowerCase()===n.toLowerCase()&&afstand([x.la,x.lo],[e.la,e.lo])<.05))return fout('Deze winkel staat al op de kaart.');
  fout('');$('n-stuur').disabled=true;eigen.push(e);const lokaal=bewaarEigen();let gestuurd=false;
  if(OPSLAG.url)try{const r=await fetch(`${OPSLAG.url}/rest/v1/rpc/voeg_toe`,{method:'POST',headers:{apikey:OPSLAG.key,'content-type':'application/json'},body:JSON.stringify({p_naam:n,p_adres:s,p_lat:e.la,p_lon:e.lo,p_week:w})});gestuurd=r.ok}catch{}
  $('n-stuur').disabled=false;aan.a=true;voegSamen();$('nieuw-form').hidden=true;$('nieuw-klaar').hidden=false;$('kruis').hidden=true;
  $('nieuw-klaar').textContent=`${n} staat ${lokaal?'op jouw kaart':'op je kaart tot je de app sluit'}. `+(gestuurd?'Na controle ziet iedereen deze plek.':OPSLAG.url?'Insturen lukte niet, dus alleen jij ziet deze plek. Probeer het later opnieuw.':'Alleen jij ziet deze plek.');
};
// ---- klopt niet ----
const RED={tijd:'De openingstijden kloppen niet',weg:'Deze winkel is dicht of bestaat niet meer',geen:'Hier verkopen ze geen tabak'};
try{const v=JSON.parse(localStorage.getItem('cig-meldingen'));if(v&&typeof v==='object')meldingen=v}catch{}
const mk=w=>w.n+'|'+w.la+'|'+w.lo,verborgen=w=>['weg','geen'].includes(meldingen[mk(w)]);
function bewaar(w,r){if(r)meldingen[mk(w)]=r;else delete meldingen[mk(w)];try{localStorage.setItem('cig-meldingen',JSON.stringify(meldingen))}catch{}telVerborgen()}
function telVerborgen(){const n=winkels.filter(verborgen).length;$('verborgen').hidden=!n;$('verborgen-n').textContent=`${n} ${n===1?'plek':'plekken'} verborgen omdat jij die hebt gemeld.`}
$('verborgen-knop').onclick=()=>{for(const w of winkels)if(verborgen(w))delete meldingen[mk(w)];try{localStorage.setItem('cig-meldingen',JSON.stringify(meldingen))}catch{}telVerborgen();filter()};
const meldblok=w=>`<div id="meld"><button class="knop licht" id="meld-open" aria-expanded="false">Klopt niet</button><div id="meld-keuze" hidden><p><b>Wat klopt er niet?</b></p>${Object.entries(RED).map(([k,t])=>`<button class="knop licht" data-r="${k}">${t}</button>`).join('')}</div><div id="meld-door" hidden></div></div>`;
function meldknoppen(w){
  const klaar=r=>{
    $('meld-keuze').hidden=true;$('meld-open').hidden=true;$('meld-door').hidden=false;
    const tekst=`${w.n}${w.s?', '+w.s:''}${w.c?', '+w.c:''}: ${RED[r].toLowerCase()}.${r==='tijd'?' Juiste tijden: ':''}`;
    $('meld-door').innerHTML=`<p>${r==='tijd'?'Je melding is op deze telefoon bewaard.':'Deze plek is nu verborgen op deze telefoon.'} Wil je dat het voor iedereen wordt aangepast? Meld het dan bij OpenStreetMap, de open kaart waar deze app op draait. Dat kan zonder account. Je melding is daar openbaar, dus zet er geen persoonlijke gegevens in.</p><label for="meld-tekst">Tekst voor je melding</label><textarea id="meld-tekst" rows="3"></textarea><button class="knop" id="meld-kopie">1. Kopieer de tekst</button><a class="knop" target="_blank" rel="noopener" href="https://www.openstreetmap.org/note/new#map=19/${w.la}/${w.lo}">2. Open de meldpagina</a><p class="klein" id="meld-ok" role="status">Plak de tekst daar en voeg de melding toe.</p><button class="knop licht" id="meld-terug">Melding ongedaan maken</button>`;
    $('meld-tekst').value=tekst;
    $('meld-kopie').onclick=async()=>{const t=$('meld-tekst');try{await navigator.clipboard.writeText(t.value);$('meld-ok').textContent='Gekopieerd. Open nu de meldpagina en plak de tekst.'}catch{t.focus();t.select();$('meld-ok').textContent='Kopiëren lukte niet. Selecteer de tekst en kopieer die zelf.'}};
    $('meld-terug').onclick=()=>{bewaar(w,null);zicht=[];filter();toon(w)};
  };
  $('meld-open').onclick=()=>{const o=$('meld-keuze').hidden;$('meld-keuze').hidden=!o;$('meld-open').setAttribute('aria-expanded',o)};
  $('meld-keuze').onclick=e=>{const r=e.target.dataset?.r;if(!r)return;bewaar(w,r);filter();klaar(r)};
  if(meldingen[mk(w)])klaar(meldingen[mk(w)]);
}
// ---- locatie: kan alleen op een eigen webadres, niet binnen het venster van claude.ai ----
const LOC='geolocation' in navigator&&window.top===window&&isSecureContext;
const meld=t=>{$('locmeld').textContent=t;$('locmeld').hidden=!t};
function vindMij(zelf){
  meld('Je locatie wordt gezocht…');const ts=gebaar;
  navigator.geolocation.getCurrentPosition(p=>{
    const {latitude:a,longitude:b}=p.coords;ik=[a,b];
    if(a<50.7||a>53.6||b<3.3||b>7.3){meld('Je bent buiten Nederland. Zoek op een plaats of postcode.');return}
    meld('');if(!zelf&&gebaar!==ts){punten.teken();return} // de bezoeker zoekt al zelf iets
    ga({n:'jou',la:a,lo:b,z:14,gps:true});
  },e=>meld(e.code===1?'Locatie staat uit voor deze site. Zet die aan bij de instellingen van je browser, of zoek op plaats of postcode.':'Je locatie is nu niet te vinden. Probeer het opnieuw of zoek op plaats of postcode.'),{enableHighAccuracy:true,timeout:12000,maximumAge:60000});
}
let gebaar=0;for(const e of['pointerdown','keydown'])document.addEventListener(e,()=>gebaar++,true);
// ---- zoeken ----
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/^'s[- ]/,'').replace(/['’-]/g,' ').trim();
let opties=[],keus=0;
function zoekOp(q){
  const p=q.match(/^\s*(\d{4})/);if(p)return pc4.filter(x=>x[0]===p[1]).map(x=>({n:'postcode '+x[0],lo:x[1],la:x[2],z:14}));
  if(/^\s*\d/.test(q))return [];const s=norm(q);if(s.length<2)return [];
  const r=plaatsen.filter(x=>x.k.includes(s)).sort((a,b)=>(b.k===s)-(a.k===s)||b.k.startsWith(s)-a.k.startsWith(s)||b[3]-a[3]);
  return r.slice(0,6).map(x=>({n:x[0],lo:x[1],la:x[2],z:x[3]>1e5?13:14}));
}
function sug(){keus=0;opties=zoekOp($('q').value);$('wis').hidden=!$('q').value;
  $('sug').innerHTML=opties.length?opties.map((o,i)=>`<li><button type="button" data-i="${i}" class="${i?'':'on'}">${esc(o.n)}</button></li>`).join(''):$('q').value.trim().length>3?'<li style="padding:10px">Niet gevonden. Probeer een plaats of de vier cijfers van je postcode.</li>':'';$('sug').hidden=!$('sug').innerHTML}
function ga(o){if(!o)return;midden=o;toon(null);$('q').value=o.gps?'':o.n.replace('postcode ','');$('wis').hidden=!!o.gps;$('sug').hidden=true;$('q').blur();
  const v=kaart.getCenter(),z=kaart.getZoom();kaart.setView([o.la,o.lo],o.z,{animate:false});if(kaart.getCenter().equals(v)&&z===o.z)lijst();
  if(!o.gps)try{localStorage.setItem('cig-plek',JSON.stringify(o))}catch{}}
$('q').oninput=sug;$('q').onfocus=()=>{$('q').select();if($('q').value)sug()};
$('q').onkeydown=e=>{if(e.key==='Escape')$('sug').hidden=true;const d={ArrowDown:1,ArrowUp:-1}[e.key];if(d&&opties.length){e.preventDefault();keus=(keus+d+opties.length)%opties.length;document.querySelectorAll('#sug button').forEach((b,i)=>b.classList.toggle('on',i===keus))}};
$('zoek').onsubmit=e=>{e.preventDefault();if(!opties.length)sug();ga(opties[keus])};
$('sug').onclick=e=>{const b=e.target.closest('button');if(b)ga(opties[b.dataset.i])};
$('wis').onclick=()=>{$('q').value='';midden=null;$('wis').hidden=$('sug').hidden=true;try{localStorage.removeItem('cig-plek')}catch{}lijst();$('q').focus()};
document.addEventListener('pointerdown',e=>{if(!$('zoek').contains(e.target))$('sug').hidden=true});
for(const k in aan)$('f-'+k).onclick=()=>{if(k==='open'&&moment){moment=null;aan.open=true}else aan[k]=!aan[k];$('om').hidden=true;try{localStorage.setItem('cig-filters',JSON.stringify(aan))}catch{}toon(null);filter()};
$('lijst').onclick=e=>{const b=e.target.closest('.rij');if(b)toon(winkels[b.dataset.i],true)};
kaart.on('moveend',()=>lijst());
kaart.on('click',e=>{if(!$('kruis').hidden)return;let b=null,m=26;for(const w of zicht){const q=kaart.latLngToContainerPoint([w.la,w.lo]).distanceTo(e.containerPoint);if(q<m){m=q;b=w}}toon(b)});
const thema=()=>{kleuren();grond.redraw();punten.teken()};
new MutationObserver(thema).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
matchMedia('(prefers-color-scheme:dark)').addEventListener('change',thema);
new ResizeObserver(()=>kaart.invalidateSize()).observe($('kaart'));
setInterval(()=>{if(!document.hidden)filter()},60000);

Promise.all(['base.json','places.json','shops.json','roads.json'].map(load)).then(([b,p,s,r])=>{
  basis={land:b.land.map(x=>x.map(lijn)),water:b.water.map(x=>x.map(lijn)),roads:b.roads.map(lijn)};wegIx=new Set(r);
  plaatsen=p.places;plaatsen.forEach(x=>x.k=norm(x[0]));for(const [van,naar] of [["'s-Hertogenbosch",'Den Bosch'],['Den Haag',"'s-Gravenhage"]]){const x=plaatsen.find(v=>v[0]===van);if(x){const y=[naar,...x.slice(1)];y.k=norm(naar);y.alias=true;plaatsen.splice(plaatsen.indexOf(x)+1,0,y)}}pc4=p.pc4;
  basisWinkels=winkels=s.shops.map((x,i)=>({i,n:x[0],k:x[1],z:x[2],la:x[3],lo:x[4],s:x[5],c:x[6],p:x[7],w:x[8]===''?null:s.weeks[x[8]][1],dt:x[9],o:x[10],pomp:x[11],wis:x[12],fe:x[8]!==''&&Object.keys(s.weeks[x[8]][2]||{}).length?s.weeks[x[8]][2]:null,keten:x[13],eigen:x[14]===2}));
  const m=winkels.filter(w=>w.w).length,g=s.made.split('-').reverse().join('-');
  $('dekking').textContent=`${winkels.length.toLocaleString('nl-NL')} verkooppunten in heel Nederland, waarvan ${m.toLocaleString('nl-NL')} met openingstijden. Bijgewerkt op ${g}.`;
  if(!m)$('f-open').hidden=true;
  telVerborgen();grond.redraw();voegSamen();haalGedeeld();
  let o=null;try{o=JSON.parse(localStorage.getItem('cig-plek'))}catch{}
  if(o&&Number.isFinite(o.la)&&Number.isFinite(o.lo)&&o.n)ga(o);
  if(LOC){$('hier').hidden=$('locuitleg').hidden=false;$('hier').onclick=()=>vindMij(true);vindMij(false)}
  document.fonts?.ready.then(()=>punten.teken());
}).catch(()=>{$('kop').textContent='De gegevens konden niet worden geladen. Ververs de pagina.'});
if(typeof window!=='undefined')window.__t={status,feestdag,nuNL};
}
