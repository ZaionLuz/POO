const { chromium, devices } = require('playwright');
(async () => {
  const S = process.argv[2] || 'docs/screenshots'; // uso: node tools/fantasy_screenshots.js [pasta] (servidor em :8765 com FANTASY_ADMIN_KEY=k)
  const b = await chromium.launch();
  const ctx = await b.newContext({ ...devices['iPhone 13'] });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push(String(e)));
  const shot = async (n) => { await page.waitForTimeout(400); await page.screenshot({ path: `${S}/fantasy/${n}.png` }); };
  await page.goto('http://localhost:8765/app/');
  await shot('01_login');
  await page.click('text=Criar conta');
  await page.fill("#u", 'demo' + Date.now() % 100000); await page.fill('#t', 'Cestinhas FC'); await page.fill('#p', 'segredo1');
  await page.click('button[type=submit]');
  await page.waitForSelector('.court'); await shot('02_time_vazio');
  for (const slot of ['PG', 'SG', 'SF', 'PF', 'C', 'B1', 'B2', 'B3']) {
    await page.click(`[data-slot=${slot}]`);
    await page.waitForSelector('.item');
    const btns = await page.$$('button.add:not([disabled]):not(.sell)');
    const pick = slot === 'PG' ? btns[0] : btns[btns.length - 1];
    await pick.click();
    await page.waitForSelector('.court');
  }
  await shot('03_time_cheio');
  await page.click('[data-slot=PG]'); await shot('04_jogador_sheet');
  await page.click('#cap'); await page.click('#save'); await page.waitForTimeout(600); await shot('05_salvo');
  await page.click('a[data-tab=mercado]'); await page.waitForSelector('.item'); await shot('06_mercado');
  await page.evaluate(async () => { await fetch('/api/fantasy/admin/process-round', { method: 'POST', headers: { 'X-Admin-Key': 'k' } }); });
  await page.goto('http://localhost:8765/app/#/mercado'); await page.waitForSelector('.item');
  await page.click('[data-info]'); await page.waitForTimeout(700); await shot('07_detalhe');
  await page.goto('http://localhost:8765/app/#/inicio'); await page.waitForSelector('.hero'); await shot('08_inicio');
  await page.goto('http://localhost:8765/app/#/rodada'); await page.waitForSelector('.hero'); await shot('09_rodada');
  await page.click('a[data-tab=ligas]'); await page.waitForSelector('#new'); await page.click('#new'); await page.fill('#n', 'Liga dos Amigos'); await page.click('#f button');
  await page.waitForSelector('.code'); await shot('10_liga');
  await page.click('a[data-tab=ranking]'); await page.waitForSelector('.item'); await shot('11_ranking');
  await page.goto('http://localhost:8765/app/#/regras'); await page.waitForSelector('.item'); await shot('12_regras');
  const sw = await page.evaluate(async () => !!(await navigator.serviceWorker.getRegistration()));
  console.log('SW registrado:', sw, '| erros:', JSON.stringify(errs));
  await b.close();
})().catch(e => { console.error('FALHA', e.message); process.exit(1); });
