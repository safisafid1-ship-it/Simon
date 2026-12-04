"""صفحة الحالة المصغّرة لتطبيق الحاسوب (web.mode: status): الشريحة + النظام + المودم فقط."""

STATUS_PAGE = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>SimMon</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{--bg:#f5f6fb;--card:#fff;--tx:#171b35;--mu:#626a85;--bd:#e6e8f0;--pri:#5948d5;--pri-s:#f0edff;--ok:#137a4b;--ok-s:#e9f8ef;--bad:#bd2835;--bad-s:#fff0f1;--wait:#8f5a0b;--wait-s:#fff3df;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#101426;--card:#191f35;--tx:#f1f2fb;--mu:#a4abc2;--bd:#2d3550;--pri:#9588ff;--pri-s:#2a264e;--ok:#5bd394;--ok-s:#173728;--bad:#ff858b;--bad-s:#3a2029;--wait:#f0bd69;--wait-s:#3a2d1b;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:16px;background:var(--bg);color:var(--tx);font-family:Tajawal,system-ui,"Segoe UI",Tahoma,sans-serif;font-size:15px;line-height:1.5;-webkit-font-smoothing:antialiased}
.box{width:min(100%,440px)}
.logo{display:flex;align-items:center;gap:8px;font-weight:700;font-size:21px;margin:0 0 16px}
.logo .i{width:36px;height:36px;padding:6px;border-radius:12px;background:var(--pri-s);color:var(--pri);stroke-width:1.7}
.i{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;flex:none}
.card{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:4px 16px;margin-bottom:12px;box-shadow:0 4px 16px rgba(22,27,55,.06)}
.row{display:flex;align-items:center;gap:12px;min-height:60px;padding:12px 0;border-top:1px solid var(--bd)}
.row:first-child{border-top:0}
.ic{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;flex:none;background:var(--pri-s);color:var(--pri)}
.ok .ic{background:var(--ok-s);color:var(--ok)}.bad .ic{background:var(--bad-s);color:var(--bad)}.wait .ic{background:var(--wait-s);color:var(--wait)}
.k{flex:none;color:var(--mu);font-size:14px;white-space:nowrap}
.v{flex:1;min-width:0;justify-content:flex-end;font-weight:700;font-size:15px;display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;text-align:end}
.ok .v{color:var(--ok)}.bad .v{color:var(--bad)}.wait .v{color:var(--wait)}
.dot{width:8px;height:8px;border-radius:50%;background:currentColor}
.num{direction:ltr;unicode-bidi:isolate;font-variant-numeric:tabular-nums;color:var(--mu);font-weight:500;font-size:13px}
.sim{margin-bottom:12px}
</style></head><body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="i-logo" viewBox="0 0 24 24"><path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M9.5 12.5h5v5h-5zM12 12.5v5M9.5 15h5"/></symbol>
<symbol id="i-sim" viewBox="0 0 24 24"><path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M9.5 12.5h5v5h-5z"/></symbol>
<symbol id="i-pulse" viewBox="0 0 24 24"><path d="M3 12h4l2.5-6 4 12 2.5-6H21"/></symbol>
<symbol id="i-plug" viewBox="0 0 24 24"><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0V8zM12 17v4"/></symbol>
</defs></svg>
<div class="box"><div class="logo"><svg class="i"><use href="#i-logo"/></svg>SimMon</div><div id="c"></div></div>
<script>
const q=location.search;
const ic=n=>'<svg class="i" aria-hidden="true"><use href="#i-'+n+'"/></svg>';
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function row(cls,icon,k,v){return '<div class="row '+cls+'"><span class="ic">'+ic(icon)+'</span><span class="k">'+k+'</span><span class="v">'+v+'</span></div>'}
const dot='<i class="dot"></i>';
function render(d){
  let h='';
  (d.sims||[]).forEach(s=>{
    const m=s.modem_ok===true?['ok','المودم متصل']:s.modem_ok===false?['bad','المودم غير متصل']:['wait','جارٍ الاتصال بالمودم…'];
    h+='<div class="card">'+row('','sim','الشريحة الحالية',esc(s.label)+' <span class="num">'+esc(s.number)+'</span>')
      +row('ok','pulse','النظام',dot+'النظام يعمل')+row(m[0],'plug','المودم',dot+m[1])+'</div>';
  });
  if(!h)h='<div class="card">'+row('ok','pulse','النظام',dot+'النظام يعمل')+row('wait','sim','الشريحة','لا توجد شريحة معرّفة في الإعدادات')+'</div>';
  document.getElementById('c').innerHTML=h;
}
async function tick(){
  try{const r=await fetch('/api/status'+q,{cache:'no-store'});if(!r.ok)throw 0;render(await r.json())}
  catch(e){document.getElementById('c').innerHTML='<div class="card">'+row('bad','pulse','النظام',dot+'النظام متوقف')+'</div>'}
}
tick();setInterval(tick,3000);
</script></body></html>
"""
