PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>SimMon</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700&display=swap" rel="stylesheet">
<style>
/* ===== رموز التصميم: شبكة 4px، أهداف لمس ≥44px، نص ≥12px، تباين ≥4.5:1 ===== */
:root{
  --bg:#f5f6fb;--card:#fff;--tx:#171b35;--mu:#626a85;--bd:#e6e8f0;
  --pri:#5948d5;--pri-s:#f0edff;--on-pri:#fff;
  --ok:#137a4b;--ok-s:#e9f8ef;--bad:#bd2835;--bad-s:#fff0f1;--warn:#8f5a0b;--warn-s:#fff3df;--info:#3156bb;
  --sh1:0 2px 8px rgba(22,27,55,.05);--sh2:0 4px 16px rgba(22,27,55,.06);
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:20px;--s6:24px;--s8:32px;
  --r-ctl:12px;--r-card:16px;--tap:44px;
  color-scheme:light}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#101426;--card:#191f35;--tx:#f1f2fb;--mu:#a4abc2;--bd:#2d3550;
  --pri:#9588ff;--pri-s:#2a264e;--on-pri:#101426;
  --ok:#5bd394;--ok-s:#173728;--bad:#ff858b;--bad-s:#3a2029;--warn:#f0bd69;--warn-s:#3a2d1b;--info:#8fb0ff;
  --sh1:none;--sh2:none;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#101426;--card:#191f35;--tx:#f1f2fb;--mu:#a4abc2;--bd:#2d3550;--pri:#9588ff;--pri-s:#2a264e;--on-pri:#101426;--ok:#5bd394;--ok-s:#173728;--bad:#ff858b;--bad-s:#3a2029;--warn:#f0bd69;--warn-s:#3a2d1b;--info:#8fb0ff;--sh1:none;--sh2:none;color-scheme:dark}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--tx);font-family:Tajawal,system-ui,"Segoe UI",Tahoma,sans-serif;font-size:15px;line-height:1.5;-webkit-font-smoothing:antialiased}
button,input,select,textarea{font:inherit;color:inherit}
button{-webkit-tap-highlight-color:transparent;cursor:pointer}
:focus-visible{outline:3px solid color-mix(in srgb,var(--pri) 45%,transparent);outline-offset:2px}
.n{direction:ltr;unicode-bidi:isolate;display:inline-block;font-variant-numeric:tabular-nums}
.i{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;flex:none}
.i.s16{width:16px;height:16px}.i.s24{width:24px;height:24px}
.wrap{width:min(100% - 2*var(--s4),720px);margin:0 auto;padding:env(safe-area-inset-top) 0 calc(var(--s8) + env(safe-area-inset-bottom))}
/* رأس الصفحة */
header{display:flex;align-items:center;gap:var(--s2);min-height:68px;padding:var(--s3) 0}
.logo{display:flex;align-items:center;gap:var(--s2);font-weight:700;font-size:21px;letter-spacing:-.4px}
.logo .i{width:36px;height:36px;padding:6px;border-radius:var(--r-ctl);background:var(--pri-s);color:var(--pri);stroke-width:1.7}
.sp{margin-inline-start:auto}
.pill{min-width:0;display:inline-flex;align-items:center;gap:var(--s2);min-height:28px;padding:var(--s1) var(--s3);border-radius:99px;font-size:13px;font-weight:700;background:var(--ok-s);color:var(--ok);white-space:nowrap}
.pill .t{overflow:hidden;text-overflow:ellipsis}.pill.off{background:var(--bad-s);color:var(--bad)}.pill.idle{background:var(--pri-s);color:var(--mu)}
.dot{width:8px;height:8px;border-radius:50%;background:currentColor;flex:none}
.ib{flex:none;width:var(--tap);height:var(--tap);border-radius:var(--r-ctl);border:1px solid var(--bd);background:var(--card);color:var(--mu);display:grid;place-items:center;box-shadow:var(--sh1);padding:0}
.ib[aria-pressed="true"]{color:var(--pri);border-color:var(--pri)}
/* بطاقات الشرائح */
.chips{display:flex;gap:var(--s3);overflow-x:auto;padding:2px 2px var(--s4);scrollbar-width:none;scroll-snap-type:x proximity}
.chips::-webkit-scrollbar{display:none}
.chip{flex:1 0 148px;max-width:240px;min-height:100px;padding:var(--s3);border-radius:var(--r-card);border:1px solid var(--bd);background:var(--card);box-shadow:var(--sh1);display:grid;grid-template-columns:32px 1fr;grid-template-areas:"ic nm" "nu nu" "st st";align-content:center;gap:var(--s1) var(--s2);text-align:start;scroll-snap-align:start}
.chip .ci{grid-area:ic;width:32px;height:32px;border-radius:var(--s2);background:var(--pri-s);color:var(--pri);display:grid;place-items:center}
.chip .nm{grid-area:nm;font-weight:700;font-size:14px}
.chip .nu{grid-area:nu;font-size:14px;font-weight:700;direction:ltr;text-align:start}
.chip .st{grid-area:st;font-size:12px;font-weight:700;color:var(--ok);display:flex;align-items:center;gap:var(--s1)}
.chip .st .dot{width:6px;height:6px}
.chip.offline .st{color:var(--bad)}.chip.unk .st{color:var(--mu)}
.chip[aria-current="true"]{border:1.5px solid var(--pri);background:color-mix(in srgb,var(--pri-s) 45%,var(--card));box-shadow:0 2px 0 var(--pri)}
/* البطاقة الرئيسية */
.card{background:var(--card);border:1px solid var(--bd);border-radius:var(--r-card);padding:var(--s4);margin-bottom:var(--s3);box-shadow:var(--sh2)}
.hero-main{display:grid;grid-template-columns:minmax(0,1fr) 36%;align-items:center;gap:var(--s3);min-height:128px}
.bal{display:flex;align-items:baseline;gap:var(--s2);font-size:clamp(32px,9vw,52px);font-weight:700;letter-spacing:-1.2px;line-height:1.15;white-space:nowrap}
.bal small{font-size:.42em;letter-spacing:0;color:var(--mu)}.bal.low{color:var(--bad)}
.delta{display:flex;align-items:center;gap:var(--s1);font-size:15px;font-weight:700;margin-top:var(--s1)}
.delta.neg{color:var(--bad)}.delta.pos{color:var(--ok)}.delta.zero{color:var(--mu);font-weight:500}
.chk{font-size:13px;color:var(--mu);margin-top:var(--s2)}
.chart-side{border-inline-start:1px solid var(--bd);padding-inline-start:var(--s3);min-width:0}
#spark{width:100%;height:104px;display:block;overflow:visible}
.nodata{font-size:12px;color:var(--mu);text-align:center;padding:var(--s4) 0}
.hero-meta{display:flex;align-items:center;justify-content:space-between;gap:var(--s3);margin:var(--s2) 0 var(--s3)}
.sim-meta{display:flex;flex-direction:column;min-width:0}.sim-meta strong{font-size:15px}.sim-meta span{font-size:13px;color:var(--mu);direction:ltr;text-align:start}
.btn{width:100%;min-height:52px;border:0;border-radius:var(--r-ctl);background:var(--pri);color:var(--on-pri);font-size:17px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:var(--s3);padding:var(--s3) var(--s4);box-shadow:0 4px 12px color-mix(in srgb,var(--pri) 22%,transparent)}
.btn:disabled{opacity:.65;cursor:default}
.btn.spin .i{animation:spin 1s linear infinite}@keyframes spin{to{transform:rotate(-360deg)}}
/* تنبيه الفرق غير المصرّح */
.alert{display:flex;gap:var(--s3);align-items:center;background:var(--warn-s);color:var(--warn);border:1px solid color-mix(in srgb,var(--warn) 28%,transparent);border-radius:var(--r-ctl);padding:var(--s3);margin:0 0 var(--s3);font-size:13px;line-height:1.55}
.alert b{display:block;font-size:14px}
.alert .am{width:32px;height:32px;flex:none;border-radius:50%;display:grid;place-items:center;background:var(--warn);color:var(--card)}
.alert .am .i{width:18px;height:18px;stroke-width:2.2}
/* التبويبات */
.tabs{display:flex;gap:var(--s1);background:var(--card);border:1px solid var(--bd);border-radius:var(--r-card);padding:var(--s1);margin:0 0 var(--s3);box-shadow:var(--sh1)}
.tab{flex:1;min-width:0;min-height:52px;border:0;border-radius:var(--r-ctl);background:none;color:var(--mu);font-size:12.5px;font-weight:700;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;padding:var(--s1)}
.tab span{white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}
.tab[aria-selected="true"]{background:var(--pri);color:var(--on-pri);box-shadow:0 3px 8px color-mix(in srgb,var(--pri) 22%,transparent)}
/* مربعات اليوم */
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--s2);margin-bottom:var(--s3)}
.tile{background:var(--card);border:1px solid var(--bd);border-radius:var(--r-ctl);padding:var(--s3) var(--s2);text-align:center;min-width:0;min-height:96px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;box-shadow:var(--sh1)}
.tile .i{width:22px;height:22px;margin-bottom:var(--s1)}
.tile .l{font-size:12px;color:var(--mu);line-height:1.3}
.tile .v{font-size:clamp(14px,2.4vw,18px);font-weight:700;white-space:nowrap}
.tile.t0 .i{color:var(--info)}
.tile.in{background:var(--ok-s);border-color:transparent}.tile.in .i,.tile.in .v{color:var(--ok)}
.tile.out{background:var(--warn-s);border-color:transparent}.tile.out .i,.tile.out .v{color:var(--warn)}
.tile.und{background:var(--bad-s);border-color:transparent}.tile.und .i,.tile.und .v{color:var(--bad)}
/* قائمة النشاط */
.activity{background:var(--card);border:1px solid var(--bd);border-radius:var(--r-card);overflow:hidden;box-shadow:var(--sh2)}
.ah{display:flex;align-items:center;justify-content:space-between;gap:var(--s2);padding:var(--s2) var(--s4) 0;min-height:52px}
.ah strong{font-size:15px;border-inline-start:4px solid var(--pri);padding-inline-start:var(--s2)}
.ah button{min-height:var(--tap);padding:0 var(--s2);border:0;background:none;color:var(--pri);font-size:13px;font-weight:700;display:flex;align-items:center;gap:var(--s1)}
.row{display:flex;align-items:center;gap:var(--s3);min-height:60px;padding:var(--s3) var(--s4);border-top:1px solid var(--bd)}
.ic{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;flex:none}
.ic.in{background:var(--ok-s);color:var(--ok)}.ic.out{background:var(--bad-s);color:var(--bad)}.ic.sms{background:var(--pri-s);color:var(--pri)}.ic.warn{background:var(--warn-s);color:var(--warn)}
.row .t{flex:1;min-width:0}.row .t b{display:block;font-size:14px}
.row .t span{display:block;color:var(--mu);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.amt{font-weight:700;font-size:14px;white-space:nowrap;text-align:end}
.amt.in{color:var(--ok)}.amt.out{color:var(--bad)}.amt.warn{color:var(--warn)}.amt.mu{color:var(--mu);font-weight:500}
.empty{padding:var(--s6) var(--s4);text-align:center;color:var(--mu);font-size:14px;border-top:1px solid var(--bd)}
.foot{display:flex;gap:var(--s3);margin:var(--s4) 0 0}
.foot a{flex:1;min-height:48px;border-radius:var(--r-ctl);color:#fff;font-size:15px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:var(--s2);text-decoration:none;box-shadow:var(--sh2)}
.foot .excel{background:#137a4b}.foot .csv{background:#5948d5}
/* أدوات اللوحة المحلية */
.tools h4{margin:var(--s4) 0 var(--s2);font-size:14px}.tools h4:first-child{margin-top:0}
.fr{display:flex;gap:var(--s2);flex-wrap:wrap;align-items:center}
.tools input,.tools select,.tools textarea{min-height:var(--tap);padding:var(--s2) var(--s3);border-radius:var(--r-ctl);border:1px solid var(--bd);background:var(--bg)}
.tools textarea{width:100%;min-height:96px}
.tools .b2{min-height:var(--tap);padding:0 var(--s4);border:0;border-radius:var(--r-ctl);background:var(--pri);color:var(--on-pri);font-weight:700}
.tools .b2.alt{background:var(--pri-s);color:var(--pri)}
.tools pre{margin:var(--s2) 0 0;padding:var(--s3);border-radius:var(--r-ctl);background:var(--bg);white-space:pre-wrap;word-break:break-word;direction:ltr;font-size:13px;max-height:240px;overflow:auto}
.tools .hint{font-size:12.5px;color:var(--mu);margin-top:var(--s2)}
/* قياسات الشاشات الضيقة */
@media(max-width:399px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{min-height:88px;flex-direction:row;justify-content:flex-start;text-align:start;gap:var(--s3);padding:var(--s3)}.tile .i{margin:0}.tile>div{min-width:0}.hero-main{grid-template-columns:minmax(0,1fr) 32%;gap:var(--s2)}.logo{font-size:19px}}
@media(max-width:340px){.logo span{display:none}.pill{font-size:12px;padding:var(--s1) var(--s2)}.bal{font-size:30px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
</style></head><body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="i-logo" viewBox="0 0 24 24"><path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M9.5 12.5h5v5h-5zM12 12.5v5M9.5 15h5"/></symbol>
<symbol id="i-sim" viewBox="0 0 24 24"><path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M9.5 12.5h5v5h-5z"/></symbol>
<symbol id="i-out" viewBox="0 0 24 24"><path d="M9 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h3M16 8l4 4-4 4M20 12H9"/></symbol>
<symbol id="i-key" viewBox="0 0 24 24"><circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/></symbol>
<symbol id="i-tools" viewBox="0 0 24 24"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></symbol>
<symbol id="i-refresh" viewBox="0 0 24 24"><path d="M20 11a8 8 0 0 0-14.5-4M4 5v4h4M4 13a8 8 0 0 0 14.5 4M20 19v-4h-4"/></symbol>
<symbol id="i-alert" viewBox="0 0 24 24"><path d="M12 3.5 2.8 19.5h18.4L12 3.5zM12 10v4M12 17v.01"/></symbol>
<symbol id="i-wallet" viewBox="0 0 24 24"><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H18v3M4 7.5V17a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7a1 1 0 0 0-1-1H6.5A2.5 2.5 0 0 1 4 7.5zM16 13.5h.01"/></symbol>
<symbol id="i-down" viewBox="0 0 24 24"><path d="M12 5v14M6 13l6 6 6-6"/></symbol>
<symbol id="i-up" viewBox="0 0 24 24"><path d="M12 19V5M6 11l6-6 6 6"/></symbol>
<symbol id="i-ban" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M6 6l12 12"/></symbol>
<symbol id="i-list" viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/></symbol>
<symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></symbol>
<symbol id="i-msg" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H8l-5 4V6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></symbol>
<symbol id="i-bell" viewBox="0 0 24 24"><path d="M6 9a6 6 0 0 1 12 0c0 6 2 7 2 8H4c0-1 2-2 2-8zM10 20.5a2 2 0 0 0 4 0"/></symbol>
<symbol id="i-dl" viewBox="0 0 24 24"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></symbol>
<symbol id="i-chev" viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></symbol>
</defs></svg>
<div class="wrap">
<header>
  <div class="logo"><svg class="i"><use href="#i-logo"/></svg><span>SimMon</span></div>
  <span class="pill sp" id="net" aria-live="polite"><span class="dot"></span><span class="t"></span></span>
  <button class="ib" id="toolsBtn" title="أدوات" aria-label="أدوات" aria-pressed="false" hidden></button>
  <button class="ib" id="acct"></button>
</header>
<div class="chips" id="chips" aria-label="اختيار الشريحة"></div>
<section class="card tools" id="tools" hidden></section>
<section class="card" id="hero" aria-label="ملخص الرصيد"></section>
<div class="alert" id="alert" hidden></div>
<div class="tabs" id="tabs" role="tablist" aria-label="أقسام السجل"></div>
<div class="tiles" id="tiles"></div>
<section class="activity"><div class="ah"><strong id="ltitle"></strong><button id="all"></button></div><div id="list"></div></section>
<div class="foot" id="foot"></div>
</div>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>n==null||isNaN(n)?'—':Number(n).toLocaleString('en-US',{maximumFractionDigits:2});
const sgn=n=>n==null?'—':(n<0?'−':n>0?'+':'')+fmt(Math.abs(n));
const ic=(n,c)=>`<svg class="i ${c||''}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const num=t=>`<bdi class="n">${t}</bdi>`;
const REMOTE=false;let sims=[],cur='',tab='tx',showAll=false,snaps=[],items=[],pts=[],busy=false,toolsOpen=false;
const TABS={tx:['list','العمليات'],snap:['clock','الأرصدة'],sms:['msg','الرسائل'],ev:['bell','الأحداث']};
const TYPE={recharge_in:'تعبئة',transfer_out:'تحويل رصيد',transfer_in:'تحويل وارد',bonus_in:'بونص'};
const today=()=>new Date().toLocaleDateString('sv');
function tok(){return localStorage.getItem('tok')||''}
function setToken(){const t=prompt('كلمة سر اللوحة (token):',tok());if(t!==null){localStorage.setItem('tok',t);loadAll()}}
async function api(p,body){
  const o={headers:{'X-Token':tok()}};
  if(body){o.method='POST';o.body=JSON.stringify(body);o.headers['Content-Type']='application/json'}
  const r=await fetch(p,o);
  if(r.status===401){if(REMOTE)location='/login';else setToken();throw new Error('unauthorized')}
  const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function q(o){return Object.entries(o).filter(e=>e[1]).map(e=>e[0]+'='+encodeURIComponent(e[1])).join('&')}
const S=()=>sims.find(s=>s.id===cur);
function when(t){t=String(t||'');return t.slice(0,10)===today()?t.slice(11,16):t.slice(5,16)}
/* ---- رأس الصفحة ---- */
function setPill(cls,txt){const n=$('net');n.className='pill sp '+cls;n.querySelector('.t').textContent=txt}
async function netStatus(){
  if(!REMOTE){setPill('','محلي');return}
  try{const s=await api('/api/status');
    if(s.online)setPill('','الحاسوب متصل');
    else if(s.seconds_ago==null)setPill('idle','في انتظار أول اتصال');
    else setPill('off','الحاسوب غير متصل'+(s.seconds_ago>=90?' منذ '+Math.floor(s.seconds_ago/60)+' د':''))}catch(e){}}
/* ---- بطاقات الشرائح ---- */
function renderChips(){
  $('chips').innerHTML=sims.map((s,i)=>{
    const st=s.modem_ok?['','نشطة']:s.modem_ok===false?['offline','معطلة']:['unk','غير معروفة'];
    return `<button class="chip ${st[0]}" data-id="${esc(s.id)}" aria-current="${s.id===cur}"><span class="ci">${ic('sim')}</span><span class="nm">SIM ${i+1}</span><span class="nu">${esc(s.number||'جارٍ كشف الرقم…')}</span><span class="st"><i class="dot"></i>${st[1]}</span></button>`}).join('')}
/* ---- المخطط: آخر 8 قيم (قيمة أخيرة لكل يوم، أو آخر الفحوصات إن قلّت الأيام) ---- */
function bars(p){
  const by={};p.forEach(x=>by[String(x.ts).slice(0,10)]=x.balance);
  let v=Object.values(by);if(v.length<4)v=p.map(x=>x.balance);v=v.slice(-8);
  if(v.length<2)return '';
  const mx=Math.max(...v),mn=Math.min(...v),r=(mx-mn)||1,n=v.length,gap=8,w=(300-gap*(n-1))/n;
  return v.map((x,i)=>{const h=24+((x-mn)/r)*76,px=i*(w+gap);
    return `<rect x="${px.toFixed(1)}" y="${(112-h).toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="5" fill="var(--pri)" opacity="${(.45+(i/(n-1))*.55).toFixed(2)}"/>`}).join('')}
/* ---- البطاقة الرئيسية ---- */
function renderHero(){
  const s=S(),el=$('hero');
  if(!s){el.innerHTML='<div class="nodata">'+(REMOTE?'لا توجد بيانات بعد. شغّل SimMon على الحاسوب وتأكد من إعدادات sync.':'لا توجد شرائح معرّفة في config/sims.yaml')+'</div>';return}
  const d=s.day||{},low=s.low_alert&&s.balance!=null&&s.balance<s.low_alert;
  const diff=d.start==null||s.balance==null?null:Math.round((s.balance-d.start)*100)/100;
  const dl=diff==null?'<div class="delta zero">—</div>':diff===0?'<div class="delta zero">بدون تغيير منذ بداية اليوم</div>':
    `<div class="delta ${diff<0?'neg':'pos'}">${ic(diff<0?'down':'up','s16')}${num(fmt(Math.abs(diff))+' DA')}<span>عن بداية اليوم</span></div>`;
  const mst=s.modem_ok?'<span class="pill"><i class="dot"></i>المودم يعمل</span>':s.modem_ok===false?'<span class="pill off"><i class="dot"></i>المودم متوقف</span>':'<span class="pill idle"><i class="dot"></i>حالة المودم غير معروفة</span>';
  const bs=bars(pts);
  const chk=s.last_check?'آخر فحص: '+num(esc(when(s.last_check))):'لا يوجد فحص بعد';
  const pend=!!s.pending_check;
  el.innerHTML=`<div class="hero-main"><div><div class="bal ${low?'low':''}">${num(fmt(s.balance))}<small>DA</small></div>${dl}<div class="chk">${chk}</div></div>
   <div class="chart-side">${bs?`<svg id="spark" viewBox="0 0 300 120" preserveAspectRatio="none" role="img" aria-label="مخطط تغير الرصيد">${bs}</svg>`:'<div class="nodata">لا يوجد سجل بعد</div>'}</div></div>
   <div class="hero-meta"><div class="sim-meta"><strong>${esc(s.label)}</strong><span>${esc(s.number||'جارٍ كشف الرقم…')}</span></div>${mst}</div>
   <button class="btn ${busy||pend?'spin':''}" id="check" ${busy||pend?'disabled':''}>${ic('refresh','s24')}<span>${pend?'بانتظار الحاسوب…':busy?'جارٍ الفحص…':'فحص الرصيد الآن'}</span></button>`}
/* ---- التنبيه والمربعات ---- */
function renderAlert(){
  const s=S(),d=(s&&s.day)||{},u=d.undeclared,el=$('alert');
  if(!s||!u||Math.abs(u)<=0){el.hidden=true;return}
  const sn=snaps.find(x=>x.undeclared);
  el.hidden=false;
  el.innerHTML=`<span class="am">${ic('alert')}</span><div><b>فرق غير مصرّح ${num(sgn(u)+' DA')}</b>${sn?'اكتُشف في فحص '+num(esc(when(sn.ts)))+' ولا':'لا'} توجد عملية تفسّره (قد يكون استهلاك مكالمات أو إنترنت).</div>`}
function renderTiles(){
  const s=S(),d=(s&&s.day)||{};
  const t=(c,i,l,v)=>`<div class="tile ${c}">${ic(i)}<div><div class="l">${l}</div><div class="v">${num(v)}</div></div></div>`;
  $('tiles').innerHTML=!s?'':t('t0','wallet','رصيد البداية',fmt(d.start))+t('in','down','داخل اليوم',d.inflow?'+'+fmt(d.inflow):'0')+t('out','up','خارج اليوم',d.outflow?'−'+fmt(d.outflow):'0')+t('und','ban','فرق غير مصرّح',(d.undeclared?sgn(d.undeclared):'0')+' DA')}
/* ---- التبويبات والقائمة ---- */
function renderTabs(){$('tabs').innerHTML=Object.entries(TABS).map(([k,v])=>`<button class="tab" role="tab" data-k="${k}" aria-selected="${k===tab}">${ic(v[0])}<span>${v[1]}</span></button>`).join('')}
function rowOf(r){return `<div class="row"><div class="ic ${r.ic}">${ic(r.icon)}</div><div class="t"><b>${r.title}</b><span>${r.sub}</span></div><div class="amt ${r.cls||''}">${r.amt}</div></div>`}
function toRows(){
  if(tab==='tx')return items.map(t=>{const o=t.direction==='out',i=t.direction==='in';
    return{ic:i?'in':o?'out':'sms',icon:i?'down':o?'up':'msg',title:esc(TYPE[t.type]||t.type),
      sub:(i?'من ':o?'إلى ':'')+num(esc(t.counterparty||'—'))+' · '+num(esc(when(t.ts))),
      amt:num((i?'+':o?'−':'')+fmt(t.amount)),cls:i?'in':o?'out':'mu'}});
  if(tab==='snap')return items.map(s=>({ic:'sms',icon:'clock',title:'فحص الرصيد',
      sub:num(esc(when(s.ts)))+' · '+num(fmt(s.balance_start))+' ← '+num(fmt(s.balance)),
      amt:num(s.undeclared?sgn(s.undeclared):'0'),cls:s.undeclared?'warn':'mu'}));
  if(tab==='sms')return items.map(m=>{const st=String(m.status||''),i=/_in$/.test(st),o=/_out$/.test(st),bad=st==='unmatched'||st==='error';
    const lab=st==='ignored'?'تجاهل':st==='unmatched'?'لم تُطابق':st==='error'?'خطأ تحليل':(TYPE[st]||st);
    return{ic:i?'in':o?'out':bad?'warn':'sms',icon:i?'down':o?'up':bad?'alert':'msg',title:num(esc(m.sender)),sub:esc(m.body),amt:esc(lab),cls:bad?'warn':i?'in':o?'out':'mu'}});
  return items.map(e=>{const bad=e.level==='alert'||e.level==='error'||e.level==='warn'||e.level==='warning';
    return{ic:bad?'warn':'sms',icon:bad?'alert':'bell',title:esc(e.kind),sub:esc(String(e.message||'').split('\n')[0]),amt:num(esc(when(e.ts))),cls:'mu'}})}
function renderList(){
  const T={tx:'آخر العمليات',snap:'آخر سجلات الأرصدة',sms:'آخر الرسائل',ev:'آخر الأحداث'};
  const rows=toRows(),max=4;
  $('ltitle').textContent=T[tab];
  const b=$('all');b.hidden=rows.length<=max;b.innerHTML=(showAll?'عرض أقل':'عرض الكل')+ic('chev','s16');
  $('list').innerHTML=rows.length?(showAll?rows:rows.slice(0,max)).map(rowOf).join(''):'<div class="empty">لا توجد بيانات</div>'}
function renderFoot(){
  const s=S();$('foot').innerHTML=s?`<a class="excel" href="/api/export.xlsx?${q({sim:cur,token:tok()})}">${ic('dl')}تصدير Excel</a><a class="csv" href="/api/export.csv?${q({sim:cur,token:tok()})}">${ic('dl')}تصدير CSV</a>`:''}
/* ---- تحميل ---- */
async function loadList(){
  if(!cur){items=[];return}
  const p=q({sim:cur,limit:60});
  items=tab==='tx'?await api('/api/transactions?'+p):tab==='snap'?snaps:tab==='sms'?await api('/api/vault?'+p):await api('/api/events')}
async function loadAll(){
  try{
    netStatus();
    sims=await api('/api/overview?'+q({date:today()}));
    if(!S())cur=sims[0]?sims[0].id:'';
    renderChips();
    if(cur){[pts,snaps]=await Promise.all([api('/api/series?'+q({sim:cur,days:8})),api('/api/snapshots?'+q({sim:cur,date:today(),limit:60}))])}else{pts=[];snaps=[]}
    if(tab==='snap')items=snaps;else await loadList();
    renderHero();renderAlert();renderTiles();renderTabs();renderList();renderFoot()
  }catch(e){console.error(e)}}
async function checkNow(){
  busy=true;renderHero();
  try{const r=await api('/api/check',{sim:cur});if(r&&r.queued){busy=false;await loadAll();setTimeout(loadAll,12000);return}}catch(e){alert(e.message)}
  busy=false;loadAll()}
/* ---- أدوات (اللوحة المحلية فقط) ---- */
function toolsHtml(){
  const s=S()||{actions:[]};
  return `<h4>كونسول USSD</h4><div class="fr"><input type="text" id="uc" placeholder="*710#" dir="ltr" style="width:200px"><button class="b2" data-t="ussd">إرسال</button></div><pre id="uo" hidden></pre>
  <h4>تنفيذ إجراء</h4><div class="fr"><select id="ac">${(s.actions||[]).map(a=>`<option>${esc(a)}</option>`).join('')}</select><input type="text" id="ap" placeholder="number=0770000000 amount=100" dir="ltr" style="flex:1;min-width:200px"><button class="b2" data-t="act">تنفيذ</button></div>
  <div class="hint">الإجراءات تحرّك رصيداً حقيقياً، وسيُطلب تأكيدك قبل التنفيذ.</div><pre id="ao" hidden></pre>
  <h4>اختبار النص (regex)</h4><div class="fr"><select id="tk"><option value="balance">رد فحص الرصيد</option><option value="sms">رسالة SMS</option></select><input type="text" id="ts" placeholder="المرسل (مثل 700)" dir="ltr"></div>
  <textarea id="tt" placeholder="الصق النص هنا" style="margin-top:8px"></textarea><div class="fr" style="margin-top:8px"><button class="b2 alt" data-t="parse">تحليل</button></div><pre id="to" hidden></pre>
  <h4>التقرير والإعدادات</h4><div class="fr"><button class="b2 alt" data-t="rep">تقرير اليوم</button><button class="b2 alt" data-t="reload">إعادة تحميل الإعدادات</button></div><pre id="ro" hidden></pre>`}
const out=(id,t)=>{const e=$(id);e.hidden=false;e.textContent=t};
const T={
 async ussd(){out('uo','…');try{out('uo',(await api('/api/ussd',{sim:cur,code:$('uc').value.trim()})).response)}catch(e){out('uo',e.message)}},
 async act(){const params={};$('ap').value.split(/\s+/).filter(Boolean).forEach(kv=>{const i=kv.indexOf('=');if(i>0)params[kv.slice(0,i)]=kv.slice(i+1)});
  if(!confirm('تنفيذ الإجراء '+$('ac').value+' بالقيم '+JSON.stringify(params)+' ؟'))return;
  out('ao','…');try{const r=await api('/api/action',{sim:cur,action:$('ac').value,params});out('ao',r.code+'\n'+r.response)}catch(e){out('ao',e.message)}},
 async parse(){try{const r=await api('/api/test-parse',{sim:cur,kind:$('tk').value,sender:$('ts').value.trim(),text:$('tt').value});out('to',r.result?JSON.stringify(r.result,null,2):(r.note||'لا توجد مطابقة'))}catch(e){out('to',e.message)}},
 async rep(){try{out('ro',(await api('/api/report?'+q({date:today()}))).text)}catch(e){out('ro',e.message)}},
 async reload(){try{const r=await api('/api/reload',{});out('ro','تم: '+r.sims+' شريحة');loadAll()}catch(e){out('ro',e.message)}}};
/* ---- الأحداث ---- */
document.addEventListener('click',e=>{
  const c=e.target.closest('.chip');if(c){cur=c.dataset.id;showAll=false;loadAll();return}
  if(e.target.closest('#check')){checkNow();return}
  const t=e.target.closest('.tab');if(t){tab=t.dataset.k;showAll=false;loadAll();return}
  if(e.target.closest('#all')){showAll=!showAll;renderList();return}
  const x=e.target.closest('[data-t]');if(x)T[x.dataset.t]()});
$('acct').innerHTML=ic(REMOTE?'out':'key');$('acct').title=$('acct').ariaLabel=REMOTE?'تسجيل الخروج':'كلمة سر اللوحة';
$('acct').onclick=REMOTE?()=>{location='/logout'}:setToken;
if(!REMOTE){const b=$('toolsBtn');b.hidden=false;b.innerHTML=ic('tools');b.onclick=()=>{toolsOpen=!toolsOpen;b.setAttribute('aria-pressed',toolsOpen);const t=$('tools');t.hidden=!toolsOpen;if(toolsOpen)t.innerHTML=toolsHtml()}}
loadAll();
setInterval(()=>{if(document.visibilityState==='visible'&&!toolsOpen)loadAll()},15000);
</script></body></html>
"""
