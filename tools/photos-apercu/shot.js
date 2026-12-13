const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch();const out=process.argv[2];
const shots=[['hub','/photos/'],['course','/photos/villele/'],['bib','/photos/villele/',async p=>{await p.fill('#bib','154');await p.waitForTimeout(300)}],['lb','/photos/villele/',async p=>{await p.click('.th');await p.waitForTimeout(600)}],['depot','/photos/depot/?demo=1&i=x&p=Prénom&n=Nom']];
for(const [mode,ctxo] of [['tel',{...devices['iPhone 13']}],['pc',{viewport:{width:1366,height:900},deviceScaleFactor:1}]]){
 const c=await b.newContext(ctxo);const p=await c.newPage();p.on('pageerror',e=>console.log('ERR',e.message));
 for(const [n,u,f] of shots){await p.goto('http://localhost:8820'+u,{waitUntil:'networkidle'});await p.waitForTimeout(500);if(f)await f(p);
  const full=!['lb'].includes(n);
  if(n==='bib'||n==='course'){await p.evaluate(()=>window.scrollTo(0,document.querySelector('.hfind').getBoundingClientRect().top+scrollY-20))}
  await p.screenshot({path:`${out}/${mode}-${n}.jpg`,quality:80,fullPage:n==='hub'||n==='depot'});}
 await c.close()}
await b.close()})();
