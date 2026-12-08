async (page) => {
  // Sonda del controllo dell'anteprima: gira dentro `playwright-cli run-code`, una volta per pagina.
  // I parametri li scrive controllo_anteprima.py al posto di PARAMETRI; il risultato è un JSON
  // che le funzioni pure di controllo_anteprima.py trasformano in rilievi. Nessuna parola di progetto.
  const P = /*PARAMETRI*/ null;
  const browser = page.context().browser();

  const apri = async (vp, opzioni = {}) => {
    const mobile = vp.mobile === true;
    const ctx = await browser.newContext({
      viewport: { width: vp.w, height: vp.h }, deviceScaleFactor: 1, isMobile: mobile, hasTouch: mobile,
      reducedMotion: opzioni.ridotto ? 'reduce' : 'no-preference', serviceWorkers: 'block',
    });
    if (opzioni.senzaWebgl) {
      await ctx.addInitScript(() => {
        const finto = (orig) => function (tipo, ...resto) { return /webgl/i.test(String(tipo)) ? null : orig.call(this, tipo, ...resto); };
        HTMLCanvasElement.prototype.getContext = finto(HTMLCanvasElement.prototype.getContext);
        if (window.OffscreenCanvas) OffscreenCanvas.prototype.getContext = finto(OffscreenCanvas.prototype.getContext);
        window.__rifiutati = [];
        addEventListener('unhandledrejection', (e) => window.__rifiutati.push(String((e.reason && e.reason.message) || e.reason)));
      });
    }
    const p = await ctx.newPage();
    const reg = { console: [], eccezioni: [], http: [], falliti: [] };
    p.on('console', (m) => { if (m.type() === 'error') reg.console.push({ testo: m.text(), url: (m.location() || {}).url || '' }); });
    p.on('pageerror', (e) => reg.eccezioni.push(String((e && e.message) || e)));
    p.on('response', (r) => { if (r.status() >= 400) reg.http.push({ stato: r.status(), url: r.url() }); });
    p.on('requestfailed', (r) => { const e = (r.failure() || {}).errorText || ''; if (!/ERR_ABORTED/.test(e)) reg.falliti.push({ url: r.url(), errore: e }); });
    return { ctx, p, reg };
  };

  const carica = async (p) => {
    await p.goto(P.url, { waitUntil: 'load', timeout: 45000 });
    await p.waitForLoadState('networkidle', { timeout: 3000 }).catch(() => {});
    await p.evaluate(() => document.fonts && document.fonts.ready).catch(() => {});
    await p.waitForTimeout(P.attesa);
  };

  const azioni = async (p, lista) => {
    const errori = [];
    for (const a of lista || []) {
      try {
        if (a.clic) await p.click(a.clic, { timeout: 4000, force: a.forza === true });
        else if (a.tasto) await p.keyboard.press(a.tasto);
        else if (a.attendi) await p.waitForTimeout(a.attendi);
        await p.waitForTimeout(a.pausa || 300);
      } catch (e) { errori.push(JSON.stringify(a) + ': ' + String(e.message).split('\n')[0]); }
    }
    return errori;
  };

  const testoPiccolo = (p) => p.evaluate((min) => {
    const nomina = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + [...el.classList].slice(0, 2).map((x) => '.' + x).join('');
    const gruppi = new Map();
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      const t = n.nodeValue.trim();
      const el = n.parentElement;
      if (!t || !el || el.closest('script,style,noscript,svg,[hidden]')) continue;
      const cs = getComputedStyle(el);
      const r = el.getClientRects()[0];
      if (cs.display === 'none' || cs.visibility === 'hidden' || !r || r.width === 0 || r.height === 0) continue;
      const px = parseFloat(cs.fontSize);
      if (px >= min) continue;
      const k = nomina(el) + '@' + px;
      const g = gruppi.get(k) || { selettore: nomina(el), px, n: 0, esempio: t.slice(0, 60) };
      g.n += 1;
      gruppi.set(k, g);
    }
    return [...gruppi.values()].sort((a, b) => b.n - a.n).slice(0, 25);
  }, P.testoMinPx);

  const collegamenti = (p) => p.evaluate(async () => {
    const nomina = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + [...el.classList].slice(0, 2).map((x) => '.' + x).join('');
    const tutti = [...document.querySelectorAll('a[href]')].map((a) => ({
      testo: (a.innerText || a.getAttribute('aria-label') || a.getAttribute('title') || '').replace(/\s+/g, ' ').trim().slice(0, 80),
      href: a.getAttribute('href'), url: a.href, doveSta: nomina(a),
    }));
    const relativo = (h) => h && !h.startsWith('#') && !/^([a-z][a-z0-9+.-]*:|\/\/)/i.test(h);
    const visti = new Map();
    for (const c of tutti) { if (relativo(c.href)) { const u = c.url.split('#')[0]; if (!visti.has(u)) visti.set(u, c); } }
    const lista = [...visti.entries()];
    const stati = [];
    for (let i = 0; i < lista.length; i += 8) {
      const blocco = lista.slice(i, i + 8);
      const r = await Promise.all(blocco.map(async ([u, c]) => {
        try { let x = await fetch(u, { method: 'HEAD' }); if (x.status === 405 || x.status === 501) x = await fetch(u); return { ...c, stato: x.status }; }
        catch (e) { return { ...c, stato: 0 }; }
      }));
      stati.push(...r);
    }
    return { tutti: tutti.map(({ testo, href, url }) => ({ testo, href, url })), verificati: stati };
  });

  const scorrimento = (p) => p.evaluate(() => {
    const nomina = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + [...el.classList].slice(0, 2).map((x) => '.' + x).join('');
    const de = document.documentElement;
    const larghezza = de.clientWidth;
    const scorrevole = Math.max(de.scrollWidth, document.body.scrollWidth);
    const elementi = [];
    if (scorrevole > larghezza + 1) {
      for (const el of document.body.querySelectorAll('*')) {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.right <= larghezza + 1) continue;
        let tagliato = false;
        for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
          const o = getComputedStyle(a).overflowX;
          if (o !== 'visible') { tagliato = true; break; }
        }
        if (!tagliato) elementi.push(nomina(el) + ' (destra ' + Math.round(r.right) + ')');
        if (elementi.length >= 8) break;
      }
    }
    return { larghezza, scorrevole, elementi };
  });

  const icona = (p) => p.evaluate(async () => {
    const l = document.querySelector('link[rel~="icon"]');
    const u = l ? l.href : new URL('/favicon.ico', location.href).href;
    if (u.startsWith('data:')) return { dichiarata: true, url: 'data:', stato: 200 };
    try { const r = await fetch(u); return { dichiarata: !!l, url: u, stato: r.status }; } catch (e) { return { dichiarata: !!l, url: u, stato: 0 }; }
  });

  const video = (p) => p.evaluate(() => [...document.querySelectorAll('video')].map((v) => ({
    src: v.currentSrc || v.getAttribute('src') || ((v.querySelector('source') || {}).src || ''),
    aspect: getComputedStyle(v).aspectRatio, w: v.videoWidth, h: v.videoHeight,
  })));

  const axe = async (p) => {
    if (!P.axe) return null;
    await p.addScriptTag({ path: P.axe });
    return p.evaluate(async (regole) => {
      const r = await axe.run(document, { runOnly: { type: 'rule', values: regole } });
      return r.violations.map((v) => ({
        id: v.id, aiuto: v.help, impatto: v.impact,
        nodi: v.nodes.slice(0, 10).map((n) => ({ target: n.target.join(' '), sommario: ((n.any[0] || n.all[0] || {}).message || '').slice(0, 160) })),
        totale: v.nodes.length,
      }));
    }, P.axeRegole);
  };

  const estratto = async (p) => p.evaluate(() => ({
    testo: document.body.innerText,
    attributi: [...document.querySelectorAll('[alt],[title],[aria-label]')].map((e) => e.getAttribute('alt') || e.getAttribute('title') || e.getAttribute('aria-label')).filter(Boolean),
  }));

  const t0 = Date.now();
  const risultato = { pagina: P.url };

  if (P.modo === 'estrazione') {
    const { ctx, p } = await apri(P.desktop);
    try {
      await carica(p);
      risultato.azioni_errore = await azioni(p, P.azioni);
      const e = await estratto(p);
      const c = await collegamenti(p);
      risultato.testo = e.testo;
      risultato.collegamenti = c.tutti;
    } finally { await ctx.close(); }
  } else if (P.modo === 'schermate') {
    // desktop e mobile (e le versioni con il movimento ridotto) in parallelo: contesti separati
    const lavori = [];
    for (const ridotto of P.ridotto ? [false, true] : [false]) {
      for (const [nome, vp] of [['desktop', P.desktop], ['mobile', P.mobile]]) {
        lavori.push((async () => {
          const file = [], errori = [];
          const { ctx, p } = await apri(vp, { ridotto });
          try {
            await carica(p);
            const base = P.cartella + '/' + P.nome + '-' + nome + (ridotto ? '-ridotto' : '');
            await p.screenshot({ path: base + '.png', fullPage: P.paginaIntera });
            file.push(base + '.png');
            for (const stato of P.stati || []) {
              errori.push(...await azioni(p, stato.azioni));
              await p.screenshot({ path: base + '-' + stato.nome + '.png', fullPage: false });
              file.push(base + '-' + stato.nome + '.png');
            }
          } finally { await ctx.close(); }
          return { file, errori };
        })());
      }
    }
    const fatti = await Promise.all(lavori);
    risultato.file = fatti.flatMap((f) => f.file);
    risultato.azioni_errore = fatti.flatMap((f) => f.errori);
  } else {
    const parti = new Set(P.parti);
    const desktop = (async () => {
      const { ctx, p, reg } = await apri(P.desktop);
      try {
        await carica(p);
        const errori = await azioni(p, P.azioni);
        // la fotografia dei registri si fa prima delle verifiche che fanno altre richieste (icona, collegamenti)
        const d = Object.fromEntries(Object.entries(reg).map(([k, v]) => [k, v.slice()]));
        d.icona = await icona(p);
        d.video = await video(p);
        const e = await estratto(p);
        d.testo = e.testo + '\n' + e.attributi.join('\n');
        if (parti.has('collegamenti')) d.collegamenti = (await collegamenti(p)).verificati;
        if (parti.has('testo-piccolo')) d.testo_piccolo = await testoPiccolo(p);
        if (parti.has('contrasto')) d.axe = await axe(p);
        return { d, errori };
      } finally { await ctx.close(); }
    })();
    const mobile = (parti.has('scorrimento') || parti.has('testo-piccolo')) ? (async () => {
      const { ctx, p } = await apri(P.mobile);
      try {
        await carica(p);
        return { scorrimento: await scorrimento(p), testo_piccolo: parti.has('testo-piccolo') ? await testoPiccolo(p) : [] };
      } finally { await ctx.close(); }
    })() : Promise.resolve(null);
    const senzaWebgl = parti.has('senza-webgl') ? (async () => {
      const { ctx, p, reg } = await apri(P.desktop, { senzaWebgl: true });
      try {
        await carica(p);
        const rifiutati = await p.evaluate(() => window.__rifiutati || []);
        return { eccezioni: [...reg.eccezioni, ...rifiutati], console: reg.console.map((c) => c.testo) };
      } finally { await ctx.close(); }
    })() : Promise.resolve(null);
    const [d, m, w] = await Promise.all([desktop, mobile, senzaWebgl]);
    risultato.desktop = d.d;
    risultato.azioni_errore = d.errori;
    if (m) risultato.mobile = m;
    if (w) risultato.senza_webgl = w;
  }
  risultato.ms = Date.now() - t0;
  return risultato;
}
