"""Check rendered Razor HTML at real CSS viewport widths using Chromium.
Run: python tests/mobile-layout-smoke.py page.html src/Web/wwwroot/style.css
No network requests, logins or database mutations are made by this test.
"""
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

page=pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
css=pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
page=re.sub(r'<link\b[^>]*href="[^"]*style\.css[^"]*"[^>]*>', "", page, flags=re.I)
page=page.replace("</head>", "<style>"+css+"</style></head>",1)
mode=sys.argv[3] if len(sys.argv)>3 else "fifp"
assert mode in ("fifp","fifp-filters","portal","search","archive","profile")
if mode=="fifp":
    assert 'name="year"' in page and 'name="seed"' in page
    assert 'name="kind"' in page and 'name="gender"' in page
elif mode=="fifp-filters":
    assert all(f'name="{name}"' in page for name in ("scope","gender","tournament","year"))
    assert 'name="seed"' not in page # visitors do not see administrative fields
elif mode=="archive":
    assert 'name="handler" value="Archive"' in page and 'name="federation"' in page
elif mode=="profile":
    assert 'class="profile-banner"' in page or 'data-best-xi="11"' in page
else:
    assert 'name="q"' in page and 'name="handler" value="Search"' in page
# The iframe's own viewport drives the media queries, even on a wide headless display.
script=r"""
const widths=[320,360,393,430,540,650,1024];
const failures=[];
const body=__HTML__;
const mode=__MODE__;
async function test(width){
 const frame=document.createElement('iframe');
 frame.style.cssText='border:0;display:block;width:'+width+'px;height:1800px';
 const ready=new Promise(resolve=>frame.addEventListener('load',resolve,{once:true}));
 frame.srcdoc=body;document.body.append(frame);await ready;
 const doc=frame.contentDocument;
 const epsilon=1.5;
 const root=doc.documentElement;
 if(root.scrollWidth>root.clientWidth+epsilon)failures.push(width+': document overflow '+root.scrollWidth+'/'+root.clientWidth);
 const forms=[...doc.querySelectorAll(mode==='fifp'?'.admin-tools .filters':mode==='fifp-filters'?'form[aria-label="Consultar competición internacional"]':mode==='portal'?'.portal-quick-search':mode==='archive'?'.archive-filters':mode==='profile'?'.filters':'.portal-search-form')];
 if(mode!=='profile'&&forms.length<(mode==='fifp'?2:1))failures.push(width+': missing forms');
 for(const card of doc.querySelectorAll(' .portal-region,.portal-metrics>div,.portal-result,.portal-champion,.profile-banner,.profile-related>a,.profile-xi-line>div')){
   const r=card.getBoundingClientRect();
   if(card.scrollWidth>card.clientWidth+epsilon||r.left<0||r.right>root.clientWidth+epsilon)failures.push(width+': card overflow '+(card.className||card.tagName)+' ['+card.textContent.trim().replace(/\s+/g,' ').slice(0,100)+'] '+card.scrollWidth+'/'+card.clientWidth);
 }
 for(const form of forms){
   const bounds=form.getBoundingClientRect();
   const controls=[...form.querySelectorAll('input:not([type=hidden]),select,button')];
   const boxes=controls.map(el=>({name:el.name||el.textContent.trim(),r:el.getBoundingClientRect()}));
   for(const {name,r} of boxes){
     if(r.left<bounds.left-epsilon||r.right>bounds.right+epsilon)failures.push(width+': overflow '+name);
   }
   for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){
     const a=boxes[i].r,b=boxes[j].r;
     if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>epsilon&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>epsilon)
       failures.push(width+': overlap '+boxes[i].name+' / '+boxes[j].name);
   }
 }
 frame.remove();
}
(async()=>{try{for(const width of widths)await test(width);document.querySelector('#result').textContent=failures.length?'FAIL '+failures.join('; '):'PASS 320,360,393,430,540,650,1024';}
catch(error){document.querySelector('#result').textContent='FAIL '+error.message;}})();
"""
# JSON is a JS string literal; escape script-closing markup from the rendered page.
script=script.replace("__HTML__",json.dumps(page,ensure_ascii=True).replace("<","\\u003c")).replace("__MODE__",json.dumps(mode))
doc='<!doctype html><meta charset="utf-8"><pre id="result">RUNNING</pre><script>'+script+'</script>'
chrome=next((p for name in ("google-chrome","google-chrome-stable","chromium","chromium-browser") if (p:=shutil.which(name))),None)
assert chrome,"Chromium/Chrome is required"
with tempfile.TemporaryDirectory(prefix="pfs-layout-") as tmp:
    folder=pathlib.Path(tmp)
    fixture=folder/"layout.html";fixture.write_text(doc,encoding="utf-8")
    result=subprocess.run([chrome,"--headless","--no-sandbox","--disable-gpu","--disable-dev-shm-usage",
        "--disable-background-networking","--no-first-run","--window-size=1300,900","--virtual-time-budget=8000",
        "--user-data-dir="+str(folder/"profile"),"--dump-dom",fixture.as_uri()],
        capture_output=True,text=True,timeout=40,check=True)
    m=re.search(r'<pre id="result">([^<]+)</pre>',result.stdout)
    assert m and m.group(1).startswith("PASS "), (html.unescape(m.group(1)) if m else result.stdout[:500],result.stderr[-800:])
    print("Layout móvil:",m.group(1))
