// Runs inside the demo page: uses the board like a person would and checks what it saves.
(async () => {
  const q = s => document.querySelector(s), all = s => [...document.querySelectorAll(s)], done = [], bad = [];
  addEventListener('error', e => bad.push('error: ' + e.message)); addEventListener('unhandledrejection', e => bad.push('rejection: ' + e.reason));
  const wait = ms => new Promise(r => setTimeout(r, ms)), T = claude.test, taps = () => [...T.store].filter(([k]) => k.startsWith('taps/')).map(([, v]) => v);
  const ok = (c, m) => { if (!c) throw Error(m); }, step = async (n, f) => { try { await f(); done.push(n); } catch (e) { bad.push(n + ': ' + e.message); } };
  const icons = n => { const big = all('svg[viewBox="0 0 24 24"]').map(x => x.getBoundingClientRect()).find(b => b.width > 34 || b.height > 34); ok(!big, n + ' has an icon ' + Math.round(big?.width) + ' wide'); };
  const fits = n => icons(n) || ok(document.documentElement.scrollWidth <= innerWidth, n + ' scrolls sideways by ' + (document.documentElement.scrollWidth - innerWidth));
  const send = (form, text) => { form.querySelector('input,textarea').value = text; form.requestSubmit(); };
  const back = async () => { q('#un').click(); await wait(20); };
  await wait(300);
  await step('day shows everything', () => { ok(q('#ttl').textContent.includes('clash'), q('#ttl').textContent); ok(q('.qa'), 'quick'); ok(q('[data-held]'), 'held'); ok(!!q('.pin.x') === new Date().getHours() < 12, 'the 11:00 clash is marked until it is over'); fits('day'); });
  await step('every item opens', () => { for (const id of new Set(all('main [data-open]').map(x => x.dataset.open))) { q(`main [data-open="${id}"]`)?.click(); ok(q('.pane h2').textContent, id); fits(id); if (q('.side.open')) q('.pane [data-back]').click(); } });
  await step('handled, then undo', async () => { const n = all('main .ck').length; q('main .ck').click(); await wait(20); ok(all('main .ck').length === n - 1, 'still listed'); ok(taps().length === 1 && taps()[0].act === 'handled' && taps()[0].rev, 'tap'); await back(); ok(all('main .ck').length === n && !taps().length, 'undo'); });
  await step('choice', async () => { const it = Object.values(T.store.get('board/items').byId).find(i => i.kind === 'clash'); q(`main [data-open="${it.id}"]`).click(); ok(q('.ops em'), 'suggested'); q('.pane .ops button').click(); await wait(20); ok(taps()[0].act === 'choose' && taps()[0].value.startsWith('Go to the demo'), 'tap'); await back(); });
  await step('dropping asks why', async () => { const it = Object.values(T.store.get('board/items').byId).find(i => i.kind === 'reply'); q(`main [data-open="${it.id}"]`).click(); q('[data-why]').click(); ok(all('[data-drop]').length === 5, 'reasons'); q('[data-drop=not-mine]').click(); await wait(20); ok(taps()[0].value === 'not-mine', 'reason'); await back(); });
  await step('a draft survives new data', async () => { const it = Object.values(T.store.get('board/items').byId).find(i => i.kind === 'reply'); q(`main [data-open="${it.id}"]`).click(); const t = q('[data-draft]'); t.focus(); t.value = 'My words'; t.dispatchEvent(new Event('input', { bubbles: true })); T.put('board/day', { ...T.store.get('board/day'), title: 'New headline' }); ok(q('[data-draft]') === t && t.value === 'My words', 'replaced while typing'); t.blur(); await wait(260); ok(q('#ttl').textContent === 'New headline', 'never redrawn'); ok(q('[data-draft]').value === 'My words', 'lost'); if (q('.side.open')) q('.pane [data-back]').click(); });
  await step('an edited draft is kept, and can be taken back', async () => { const it = Object.values(T.store.get('board/items').byId).find(i => i.kind === 'reply'), k = 'drafts/' + it.id; ok(T.store.get(k)?.text === 'My words', 'not saved'); T.put(k, { text: 'From my phone', at: new Date().toISOString() }); q(`main [data-open="${it.id}"]`).click(); ok(q('[data-draft]').value === 'From my phone', 'other device'); icons('draft'); q('[data-resetdraft]').click(); await wait(20); ok(!T.store.has(k) && q('[data-draft]').value === it.draft && !q('[data-resetdraft]'), 'back to what TARS wrote'); if (q('.side.open')) q('.pane [data-back]').click(); });
  await step('quick answer', async () => { const h = q('.qa h3').textContent; q('.qa [data-tap=answer]').click(); await wait(20); ok(q('.qa h3').textContent !== h, 'next question'); await back(); });
  await step('text is formatted, and nothing else gets in', async () => {
    const lines = root => [...root.querySelectorAll('.md li')].map(l => l.textContent);
    const items = T.store.get('board/items'), it = Object.values(items.byId).find(i => i.body?.join().includes('old list ends'));
    T.put('board/items', { ...items, byId: { ...items.byId, [it.id]: { ...it, body: [...it.body, '<img src=x onerror=1> [bad](javascript:alert(1)) **<b>x</b>** and the snake_case_name stay as text.'] } } }); q(`main [data-open="${it.id}"]`).click();
    const p = q('.pane'); ok(lines(p)[1] === '•Dates: when the old list ends' && p.querySelector('.md strong').textContent === 'Prices', lines(p).join('|'));
    ok([...p.querySelectorAll('.md a')].map(a => a.href).join() === 'https://example.com/sheet', 'link'); ok(!p.querySelector('img,p b,p em,a[href^=java]') && p.textContent.includes('<img src=x') && p.textContent.includes('snake_case_name'), 'escaped');
    if (q('.side.open')) q('.pane [data-back]').click();
    const day = T.store.get('board/day'), quick = Object.values(T.store.get('board/items').byId).find(i => i.body?.join().includes('booth_plan')); T.put('board/day', { ...day, quick: [quick.id] });
    ok(lines(q('.qa')).join('|').startsWith('1.Ines to confirm the date with the organiser|2.Tomas to move the booth_plan file|3.Mara') && q('.qa code').textContent === 'booth_plan', q('.qa').textContent); fits('quick list');
    T.put('board/day', { ...day, quick: ['q-choose'] }); T.put('board/items', { ...T.store.get('board/items'), byId: { ...T.store.get('board/items').byId, 'q-choose': { ...quick, id: 'q-choose', body: ['Pick (1) or (2) today, 3 * 4 * 5 apart.'] } } });
    ok(!q('.qa .md') && q('.qa .m').textContent === 'Pick (1) or (2) today, 3 * 4 * 5 apart.', 'plain text kept'); T.put('board/items', items); T.put('board/day', day); });
  await step('every description is formatted', async () => {
    const kept = ['day', 'items', 'people', 'work', 'tars'].map(k => ['board/' + k, T.store.get('board/' + k)]), text = new Set(['title', 'sub', 'line', 'why', 'note', 'summary', 'label', 'text', 'message']);
    const mark = v => typeof v === 'string' && v ? '**Zq** ' + v : v, walk = (v, key) => key === 'events' ? v : Array.isArray(v) ? v.map(x => key === 'body' || key === 'seen' ? mark(x) : key === 'facts' ? [x[0], mark(x[1])] : walk(x))
      : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, k === 'sees' ? x.map(mark) : text.has(k) ? mark(x) : walk(x, k)])) : v;
    for (const [k, v] of kept) T.put(k, walk(v));
    const raw = [], look = n => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) { const e = w.currentNode.parentElement; if (w.currentNode.data.includes('**') && !e.closest('script,style,textarea')) raw.push(n + ': ' + w.currentNode.data.slice(0, 60)); } for (const e of all('[aria-label*="**"]')) raw.push(n + ' label: ' + e.getAttribute('aria-label')); };
    const shut = () => { if (q('.side.open')) q('.pane [data-back]').click(); };
    ok(q('#ttl strong') && q('#sub strong'), 'headline');
    for (const tab of ['day', 'people', 'work', 'tars']) { q(`[data-tab=${tab}]`).click(); look(tab); ok(q('main strong'), tab + ' has no bold');
      for (const id of new Set(all('main [data-open]').map(x => x.dataset.open))) { q(`main [data-open="${id}"]`)?.click(); look(tab + ' ' + id); shut(); }
      for (const p of all('.st [data-person]').map(b => b.dataset.person)) { q(`.st [data-person="${p}"]`).click(); look(p); }
      for (const a of all('[data-area]').map(x => x.dataset.area)) { q(`[data-area="${a}"]`).click(); look(a); shut(); }
      for (const b of ['held', 'left', 'log']) if (q(`main [data-${b}]`)) { q(`main [data-${b}]`).click(); look(b); q('#log [data-close]').click(); } }
    for (const [k, v] of kept) T.put(k, v); q('[data-tab=day]').click(); ok(!raw.length, [...new Set(raw)].slice(0, 6).join(' / ')); });
  await step('held list', () => { q('[data-held]').click(); ok(all('#log .it').length >= 3, 'rows'); icons('held'); q('#log [data-close]').click(); });
  await step('text without a story is not a link', () => { for (const c of all('div.nw')) ok(getComputedStyle(c.lastElementChild).color === getComputedStyle(c).color, c.textContent); });
  await step('a refused write is not lost', async () => { window.boardOffline = 1; const n = all('main .ck').length; q('main .ck').click(); await wait(20); window.boardOffline = 0; ok(all('main .ck').length === n && q('#tm').textContent.startsWith('Not saved'), q('#tm').textContent); });
  await step('people', async () => { q('[data-tab=people]').click(); for (const p of all('.st button').map(b => b.dataset.person)) { q(`.st [data-person="${p}"]`).click(); fits(p); } q('.st [data-person="Ines Duarte"]').click(); q('[data-room]').click(); ok(!q('.st'), 'others hidden'); fits('room'); q('.room [data-tap=discussed]').click(); await wait(20); ok(taps()[0].act === 'discussed', 'tap'); await back(); q('[data-room]').click(); });
  await step('work', async () => { q('[data-tab=work]').click(); ok(all('.gt button').length >= 3, 'bars'); fits('work'); for (const a of all('[data-area]').map(x => x.dataset.area)) { q(`[data-area="${a}"]`).click(); fits(a); if (q('.side.open')) q('.pane [data-back]').click(); }
    q('[data-area*=Dealer]').click(); ok(q('.pane').textContent.includes('Eleven dealers'), 'sees'); q('.sg [data-value=at-risk]').click(); await wait(20); ok(q('.pane .tag').textContent === 'At risk', 'status'); await back();
    if (!q('.pane') || !q('[data-move]')) q('[data-area*=Dealer]').click(); const n = all('[data-move]').length; q('[data-move]').click(); q('[data-to=none]').click(); await wait(20); ok(all('[data-move]').length === n - 1, 'moved'); await back(); if (q('.side.open')) q('.pane [data-back]').click();
    q('[data-area=recall]').click(); q('[data-tap=area_take]').click(); await wait(20); ok(!q('[data-area=recall]'), 'taken'); await back(); q('[data-left]').click(); q('#log [data-close]').click(); });
  await step('new focus area, hostile name', async () => { q('[data-add]').click(); q('#log [name=name]').value = '<img src=x onerror=1>'; q('#log form').requestSubmit(); await wait(20); ok(!q('main img') && q('main').textContent.includes('<img'), 'escaped'); await back(); });
  await step('tars page', async () => { q('[data-tab=tars]').click(); fits('tars'); const n = all('.rl').length; q('.rl [data-tap=keep]').click(); await wait(20); ok(all('.rl').length === n - 1, 'keep'); send(q('[data-paste]'), 'Notes\nfrom a call'); await wait(20); ok(taps().some(t => t.act === 'paste' && t.value === 'Notes\nfrom a call'), 'paste'); send(q('#cap'), 'Remind me to call the printer'); await wait(20); ok(taps().some(t => t.act === 'tell'), 'tell'); });
  await step('tour', () => { q('[data-tour]').click(); for (let i = 0; i < 4; i++) q('[data-next]').click(); ok(!q('#log').open, 'ends'); });
  await step('refresh warns, waits, runs, finishes', async () => {
    q('[data-tab=day]').click(); q('#rf').click(); ok(q('#log').textContent.includes('several minutes'), 'warning'); q('#log [data-close]').click(); ok(!T.store.has('refresh/request'), 'cancel must not ask');
    q('#rf').click(); q('[data-start]').click(); await wait(40); ok(q('#rf').textContent.includes('Waiting') && q('#log').textContent.includes('refresh my board') && q('#log [data-start]'), 'waiting'); q('#log [data-close]').click();
    const meta = T.store.get('board/meta'), now = () => new Date().toISOString(), run = r => T.put('board/meta', { ...meta, refresh: { request: T.store.get('refresh/request').id, started_at: now(), updated_at: now(), ...r } });
    run({ state: 'running', step: 2 }); ok(q('#rf').textContent.includes('2 of 5'), q('#rf').textContent); q('#rf').click(); ok(q('#log .go') && !q('[data-start]'), 'no second start');
    ok(!q('#log [data-start]'), 'restart offered too soon'); q('#log [data-close]').click();
    run({ state: 'running', step: 2, started_at: new Date(Date.now() - 9e5).toISOString(), updated_at: new Date(Date.now() - 66e4).toISOString() }); q('#rf').click(); ok(q('#log .late').textContent.includes('11 minutes'), 'quiet run'); q('#log [data-start]').click(); await wait(40); ok(T.store.get('refresh/request').again && q('#rf').textContent.includes('Waiting'), 'start again'); q('#log [data-close]').click();
    run({ state: 'running', step: 2 }); ok(q('#rf').textContent.includes('2 of 5'), 'restarted'); q('#rf').click();
    run({ state: 'done', finished_at: now() }); ok(q('#rf').classList.contains('fin') && !q('#log').open && q('#tm').textContent.includes('complete'), 'done');
    run({ state: 'partial', finished_at: now(), note: 'Chat could not be read' }); ok(q('#rf').textContent.includes('Partly'), 'partial');
    run({ state: 'running', step: 3, updated_at: new Date(Date.now() - 36e5).toISOString() }); ok(q('#rf').textContent.includes('stopped early'), 'stopped'); fits('refresh'); });
  await step('an old board says so', () => { T.put('board/day', { ...T.store.get('board/day'), date: '2020-01-06' }); ok(q('#ttl').textContent.startsWith('This is'), q('#ttl').textContent); ok(!q('.pin'), 'old meetings'); });
  document.title = 'OK ' + done.length + ' ' + JSON.stringify(bad);
})();
