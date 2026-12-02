const { chromium, devices } = require('playwright');
const D = process.argv[2];
(async () => { const b = await chromium.launch(); const errs = [];
 for (const [name, ctx] of [["pc", { viewport: { width: 1360, height: 860 } }], ["tel", { ...devices["iPhone 13"] }]]) {
  const c = await b.newContext({ ...ctx, locale: "fr-FR" }); await c.addCookies([{ name: "dp_admin", value: "ok", url: "http://127.0.0.1:8766/admin/" }]);
  const p = await c.newPage(); p.on("pageerror", e => errs.push(e.message)); p.on("dialog", d => d.accept());
  await p.goto("http://127.0.0.1:8766/admin/"); await p.waitForTimeout(2000);
  await p.evaluate(() => goTab("photos")); await p.waitForTimeout(800);
  await p.screenshot({ path: D + `/adm-${name}-1.jpg`, quality: 80 });
  await p.click("[data-pt=photos]"); await p.waitForTimeout(500);
  for (const i of [1, 2, 4]) await p.locator(".pg input").nth(i).check(); await p.evaluate(()=>scrollTo(0,0)); await p.waitForTimeout(400);
  await p.screenshot({ path: D + `/adm-${name}-2.jpg`, quality: 80 });
  await p.click("[data-pt=sig]"); await p.waitForTimeout(400); await p.screenshot({ path: D + `/adm-${name}-3.jpg`, quality: 80 });
  await p.click("[data-pt=photographes]"); await p.click("[data-a=inv]"); await p.waitForTimeout(400); await p.screenshot({ path: D + `/adm-${name}-4.jpg`, quality: 80, fullPage: true });
  await c.close(); }
 console.log(errs); await b.close(); })();
