// SK Mini Mart CRM — small helpers. No inline scripts (strict Content-Security-Policy).
(function () {
  const csrf = document.querySelector('meta[name="csrf"]')?.content || '';

  // Bar widths come from data-w (0–100) so no inline styles are needed
  document.querySelectorAll('[data-w]').forEach(el => { el.style.width = Math.max(2, Math.min(100, +el.dataset.w || 0)) + '%'; });

  // Saved / error messages pop up and fade away (errors stay a little longer)
  document.querySelectorAll('.toasts .flash').forEach(t => {
    const hide = () => { t.classList.add('out'); setTimeout(() => t.remove(), 320); };
    setTimeout(hide, t.classList.contains('error') ? 9000 : 4500);
    t.addEventListener('click', hide);
  });

  // Confirm before risky buttons
  document.querySelectorAll('[data-confirm]').forEach(el => el.addEventListener('click', e => {
    if (!window.confirm(el.dataset.confirm)) e.preventDefault();
  }));

  // Phone menu
  const mt = document.querySelector('.menu-toggle');
  if (mt) mt.addEventListener('click', () => { const bar = document.querySelector('.topbar'); const open = bar.classList.toggle('open'); mt.setAttribute('aria-expanded', open); mt.textContent = open ? 'Close' : 'Menu'; });

  // Phone tab bar: Menu opens the full menu, the round mic opens the voice assistant
  const tbMenu = document.querySelector('.tabbar [data-menu]');
  if (tbMenu) tbMenu.addEventListener('click', () => {
    const bar = document.querySelector('.topbar'); const open = bar.classList.toggle('open');
    tbMenu.setAttribute('aria-expanded', open); if (open) window.scrollTo({ top: 0, behavior: 'smooth' });
  });
  const tbMic = document.querySelector('.tabbar [data-voice]');
  if (tbMic) tbMic.addEventListener('click', () => document.getElementById('voice-btn')?.click());

  // Every table scrolls inside its own box on small screens instead of pushing the page sideways
  document.querySelectorAll('main table').forEach(t => {
    if (t.parentElement.classList.contains('tscroll')) return;
    const w = document.createElement('div'); w.className = 'tscroll'; t.parentNode.insertBefore(w, t); w.appendChild(t);
  });

  // Only one drop-down open at a time; click outside or Esc closes them
  const drops = document.querySelectorAll('details.drop');
  drops.forEach(d => d.addEventListener('toggle', () => { if (d.open) drops.forEach(o => { if (o !== d) o.open = false; }); }));
  document.addEventListener('click', e => { if (!e.target.closest('details.drop')) drops.forEach(d => { d.open = false; }); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') drops.forEach(d => { d.open = false; }); });

  // Tabs on record pages
  document.querySelectorAll('[data-tabs]').forEach(group => {
    const buttons = group.querySelectorAll('[role="tab"]');
    buttons.forEach(b => b.addEventListener('click', () => {
      buttons.forEach(x => { x.setAttribute('aria-selected', x === b); document.getElementById(x.getAttribute('aria-controls')).hidden = x !== b; });
    }));
  });

  // Print buttons
  document.querySelectorAll('[data-print]').forEach(b => b.addEventListener('click', () => window.print()));

  // Auto-submit selects
  document.querySelectorAll('select[data-autosubmit]').forEach(s => s.addEventListener('change', () => s.form.submit()));

  // =========================================================== Interactive layer (v2)
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Thin loading bar while the next page opens
  const bar = document.createElement('div'); bar.className = 'nprogress'; document.body.appendChild(bar);
  const startBar = () => { bar.classList.remove('done'); void bar.offsetWidth; bar.classList.add('go'); };
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href]');
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.target === '_blank' || a.hasAttribute('download')) return;
    const href = a.getAttribute('href');
    if (href.startsWith('/') && !href.startsWith('//') && !href.includes('.csv') && !href.includes('.xlsx')) startBar();
  });
  document.addEventListener('submit', e => { if (!e.defaultPrevented && (e.target.method || '').toLowerCase() === 'post') startBar(); });
  window.addEventListener('pageshow', () => bar.classList.remove('go'));

  // Cards and tiles ease in as they come into view
  if (!calm && 'IntersectionObserver' in window) {
    const items = document.querySelectorAll('main .card, main .app-tile, main .kpi, main .col, .tour-card');
    const io = new IntersectionObserver(es => es.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } }), { rootMargin: '0px 0px -40px 0px' });
    items.forEach((el, i) => { el.classList.add('reveal'); el.style.transitionDelay = Math.min(i % 8, 7) * 40 + 'ms'; io.observe(el); });
  }

  // Big numbers count up (₹2.79 Cr, ₹3,48,558, 17 …)
  function countUp(el) {
    const txt = el.textContent.trim(); const m = txt.match(/[\d,]+(\.\d+)?/);
    if (!m || el.dataset.counted) return; el.dataset.counted = '1';
    const raw = m[0], target = parseFloat(raw.replace(/,/g, '')); if (!isFinite(target) || target === 0) return;
    const dec = (m[1] || '').length ? m[1].length - 1 : 0, commas = raw.includes(','), pre = txt.slice(0, m.index), post = txt.slice(m.index + raw.length);
    const fmt = v => commas ? Math.round(v).toLocaleString('en-IN') : v.toFixed(dec);
    const t0 = performance.now(), dur = 900;
    const step = now => { const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3); el.textContent = pre + fmt(target * e) + post; if (k < 1) requestAnimationFrame(step); else el.textContent = txt; };
    requestAnimationFrame(step);
  }
  if (!calm) {
    const nums = document.querySelectorAll('.kpi .num, .num, .kpis .kpi b, .pub-pass b:not(.mono)');
    if ('IntersectionObserver' in window) {
      const io2 = new IntersectionObserver(es => es.forEach(en => { if (en.isIntersecting) { countUp(en.target); io2.unobserve(en.target); } }));
      nums.forEach(n => io2.observe(n));
    }
  }

  // Bars grow from zero
  if (!calm) document.querySelectorAll('[data-w]').forEach(el => { const w = el.style.width; el.style.width = '0%'; el.classList.add('grow'); requestAnimationFrame(() => requestAnimationFrame(() => { el.style.width = w; })); });

  // Buttons: soft press ripple
  document.addEventListener('pointerdown', e => {
    const b = e.target.closest('.btn, .tab, .chip'); if (!b || calm) return;
    const r = b.getBoundingClientRect(), s = document.createElement('span'); s.className = 'ripple';
    const d = Math.max(r.width, r.height); s.style.width = s.style.height = d + 'px';
    s.style.left = (e.clientX - r.left - d / 2) + 'px'; s.style.top = (e.clientY - r.top - d / 2) + 'px';
    b.appendChild(s); setTimeout(() => s.remove(), 600);
  });

  // Table rows open their record when you click anywhere on the row
  document.querySelectorAll('main table tbody tr').forEach(tr => {
    const links = tr.querySelectorAll('a[href]'); if (links.length !== 1 || tr.querySelector('form, input, select, button')) return;
    tr.classList.add('rowlink');
    tr.addEventListener('click', e => { if (!e.target.closest('a')) { startBar(); location.href = links[0].href; } });
  });

  // Small pop-up message (used by drag & drop and copy)
  function toast(text, bad) {
    let box = document.querySelector('.toasts'); if (!box) { box = document.createElement('div'); box.className = 'toasts'; document.body.appendChild(box); }
    const t = document.createElement('div'); t.className = 'flash' + (bad ? ' error' : ''); t.setAttribute('role', 'status'); t.textContent = text; box.appendChild(t);
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 320); }, bad ? 6000 : 3000);
  }

  // Lead board: drag a card to another column to change its stage
  const board = document.querySelector('.board[data-drag]');
  if (board) {
    let dragged = null;
    board.addEventListener('dragstart', e => { const c = e.target.closest('.lcard'); if (!c) return; dragged = c; c.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', c.dataset.lead); });
    board.addEventListener('dragend', () => { if (dragged) dragged.classList.remove('dragging'); board.querySelectorAll('.col.over').forEach(c => c.classList.remove('over')); dragged = null; });
    board.querySelectorAll('.col').forEach(col => {
      col.addEventListener('dragover', e => { if (!dragged) return; e.preventDefault(); col.classList.add('over'); });
      col.addEventListener('dragleave', e => { if (!col.contains(e.relatedTarget)) col.classList.remove('over'); });
      col.addEventListener('drop', async e => {
        e.preventDefault(); col.classList.remove('over'); if (!dragged) return;
        const from = dragged.closest('.col'); if (from === col) return;
        const card = dragged, recount = () => board.querySelectorAll('.col').forEach(c => {
          const n = c.querySelectorAll('.lcard').length; c.querySelector('.count').textContent = n;
          let em = c.querySelector('.empty'); if (!n && !em) { em = document.createElement('p'); em.className = 'tiny muted empty'; em.textContent = 'Nothing here.'; c.appendChild(em); } else if (n && em) em.remove();
        });
        col.querySelector('.colhead').after(card); recount(); card.classList.add('landed'); setTimeout(() => card.classList.remove('landed'), 700);
        try {
          const r = await fetch(`/api/leads/${card.dataset.lead}/stage`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify({ stage: col.dataset.stage }) });
          const d = await r.json().catch(() => ({}));
          if (!r.ok) throw new Error(d.error || 'Could not move it.');
          toast(`${card.querySelector('b').textContent} moved to ${d.label}. The agents will leave it there.`);
        } catch (err) { from.querySelector('.colhead').after(card); recount(); toast(err.message, true); }
      });
    });
  }

  // Quick jump: Ctrl+K (or ⌘K, or "/") to find any page you can open
  const links = [...document.querySelectorAll('#mainnav a[href^="/"], .dropmenu a[href^="/"], .app-tile a[href^="/"]')]
    .map(a => ({ href: a.getAttribute('href'), label: (a.querySelector('b') || a).textContent.trim(), hint: (a.querySelector('span') || {}).textContent || '' }))
    .filter((v, i, arr) => v.label && arr.findIndex(x => x.href === v.href) === i);
  if (links.length) {
    const pal = document.createElement('div'); pal.className = 'palette'; pal.hidden = true;
    pal.innerHTML = '<div class="pal-box" role="dialog" aria-label="Jump to a page"><input type="search" placeholder="Where to? Type a page, e.g. leave, invoices, leads…" aria-label="Find a page"><ul role="listbox"></ul><p class="pal-foot"><kbd>↑</kbd><kbd>↓</kbd> move · <kbd>Enter</kbd> open · <kbd>Esc</kbd> close</p></div>';
    document.body.appendChild(pal);
    const inp = pal.querySelector('input'), ul = pal.querySelector('ul'); let sel = 0, shown = [];
    const draw = () => {
      const q = inp.value.toLowerCase().trim();
      shown = links.filter(l => !q || (l.label + ' ' + l.hint + ' ' + l.href).toLowerCase().includes(q)).slice(0, 9);
      if (q && document.querySelector('.search input')) shown.push({ href: '/search?q=' + encodeURIComponent(inp.value), label: `Search for “${inp.value}”`, hint: 'customers, deals, people' });
      sel = Math.min(sel, Math.max(0, shown.length - 1));
      ul.innerHTML = ''; shown.forEach((l, i) => { const li = document.createElement('li'); li.setAttribute('role', 'option'); li.className = i === sel ? 'on' : ''; const b = document.createElement('b'); b.textContent = l.label; const sp = document.createElement('span'); sp.textContent = l.hint; li.append(b, sp); li.addEventListener('click', () => go(i)); ul.appendChild(li); });
    };
    const open = () => { pal.hidden = false; inp.value = ''; sel = 0; draw(); inp.focus(); };
    const close = () => { pal.hidden = true; };
    const go = i => { const l = shown[i]; if (l) { startBar(); location.href = l.href; } };
    inp.addEventListener('input', () => { sel = 0; draw(); });
    inp.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { sel = Math.min(sel + 1, shown.length - 1); draw(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
      else if (e.key === 'Enter') { go(sel); e.preventDefault(); }
    });
    pal.addEventListener('click', e => { if (e.target === pal) close(); });
    document.addEventListener('keydown', e => {
      const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
      if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing)) { e.preventDefault(); pal.hidden ? open() : close(); }
      else if (e.key === 'Escape' && !pal.hidden) close();
    });
    document.querySelectorAll('[data-palette]').forEach(b => b.addEventListener('click', open));
  }

  // ---------------------------------------------------------- Voice assistant (speak instead of typing)
  const vBtn = document.getElementById('voice-btn'), vBox = document.getElementById('voice');
  if (vBtn && vBox) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const mic = vBox.querySelector('.v-mic'), txt = vBox.querySelector('#voice-text'), hint = vBox.querySelector('.v-hint');
    const planBox = vBox.querySelector('.v-plan'), sayEl = vBox.querySelector('.v-say'), fieldsEl = vBox.querySelector('.v-fields');
    const result = vBox.querySelector('.v-result');
    let lang = localStorageGet('voiceLang') || 'ta-IN', rec = null, plan = null;
    function localStorageGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
    function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
    vBox.querySelectorAll('.v-lang .chip').forEach(c => {
      c.classList.toggle('on', c.dataset.lang === lang);
      c.addEventListener('click', () => { lang = c.dataset.lang; localStorageSet('voiceLang', lang); vBox.querySelectorAll('.v-lang .chip').forEach(x => x.classList.toggle('on', x === c)); });
    });
    const open = show => { vBox.hidden = !show; vBtn.setAttribute('aria-expanded', show); if (show) mic.focus(); };
    vBtn.addEventListener('click', () => open(vBox.hidden));
    vBox.querySelector('.close').addEventListener('click', () => { open(false); vBtn.focus(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !vBox.hidden) open(false); });
    if (!SR) { hint.textContent = 'This browser cannot listen. Use Chrome or Edge, or type below. · இந்த உலாவியில் பேச முடியாது; கீழே தட்டச்சு செய்யுங்கள்.'; }

    function speak(text) {
      if (!window.speechSynthesis || !text) return;
      const u = new SpeechSynthesisUtterance(text); u.lang = /[஀-௿]/.test(text) ? 'ta-IN' : 'en-IN';
      window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
    }
    function setResult(t, ok) { result.textContent = t; result.className = 'v-result ' + (ok ? 'ok' : 'err'); }
    async function post(url, body) {
      const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify(body) });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.error || data.detail || 'Something went wrong. Please try again.');
      return data;
    }
    function field(label, name, value, options) {
      const l = document.createElement('label'); l.textContent = label;
      let el;
      if (options) { el = document.createElement('select'); options.forEach(o => { const op = document.createElement('option'); op.value = o.value; op.textContent = o.label; if (String(o.value) === String(value)) op.selected = true; el.appendChild(op); }); }
      else { el = document.createElement('input'); el.value = value ?? ''; if (/^(start|end|due|spent_on)$/.test(name)) el.type = 'date'; if (name === 'amount') { el.type = 'number'; el.step = '0.01'; el.min = '1'; } }
      el.name = name; l.appendChild(el); fieldsEl.appendChild(l);
    }
    const LABELS = { title: 'Task', owner_id: 'For', due: 'Due', priority: 'Priority', kind: 'Leave type', start: 'From', end: 'To', reason: 'Reason',
      category: 'Category', amount: 'Amount (₹)', description: 'Details', spent_on: 'Spent on', name: 'Name', phone: 'Phone', email: 'Email', city: 'City',
      interest: 'Needs', text: 'Note', subject: 'Problem', mode: 'Where' };
    function showPlan(p) {
      plan = p; fieldsEl.innerHTML = ''; sayEl.textContent = p.say; result.textContent = '';
      if (p.intent === 'none') { planBox.hidden = false; vBox.querySelector('.v-yes').hidden = true; speak(p.say); return; }
      vBox.querySelector('.v-yes').hidden = false;
      const f = p.fields || {}, o = p.options || {};
      Object.keys(f).forEach(k => {
        if (['owner', 'contact', 'contact_id', 'body'].includes(k)) return;
        if (k === 'owner_id') field(LABELS[k], k, f[k], (o.people || []).map(x => ({ value: x.id, label: x.name })));
        else if (k === 'kind' && o.kinds) field(LABELS[k], k, f[k], o.kinds.map(x => ({ value: x, label: x })));
        else if (k === 'category' && o.categories) field(LABELS[k], k, f[k], o.categories.map(x => ({ value: x, label: x })));
        else if (k === 'priority') field(LABELS[k], k, f[k], ['high', 'normal', 'low'].map(x => ({ value: x, label: x })));
        else if (k === 'mode') field(LABELS[k], k, f[k], ['Office', 'Field visit', 'Work from home'].map(x => ({ value: x, label: x })));
        else field(LABELS[k] || k, k, f[k]);
      });
      if (f.contact) { const p2 = document.createElement('p'); p2.className = 'small'; p2.textContent = 'Customer: ' + f.contact; fieldsEl.prepend(p2); }
      planBox.hidden = false; speak(p.say);
    }
    async function understand() {
      const text = txt.value.trim(); if (!text) { setResult('Please speak or type first.', false); return; }
      try { showPlan(await post('/api/voice/understand', { text })); } catch (e) { setResult(e.message, false); }
    }
    vBox.querySelector('.v-check').addEventListener('click', understand);
    vBox.querySelector('.v-no').addEventListener('click', () => { planBox.hidden = true; plan = null; setResult('Cancelled. Nothing was saved.', true); });
    vBox.querySelector('.v-yes').addEventListener('click', async () => {
      if (!plan) return;
      const fields = Object.assign({}, plan.fields);
      fieldsEl.querySelectorAll('input,select').forEach(el => { fields[el.name] = el.value; });
      try {
        const r = await post('/api/voice/do', { intent: plan.intent, fields, text: plan.text });
        planBox.hidden = true; setResult(r.say, true); speak(r.say); txt.value = ''; plan = null;
        if (r.url) { const a = document.createElement('a'); a.href = r.url; a.textContent = ' Open'; result.appendChild(a); }
      } catch (e) { setResult(e.message, false); speak(e.message); }
    });
    mic.addEventListener('click', () => {
      if (!SR) { txt.focus(); return; }
      if (rec) { rec.stop(); return; }
      rec = new SR(); rec.lang = lang; rec.interimResults = true; rec.maxAlternatives = 1;
      mic.classList.add('listening'); hint.textContent = lang === 'ta-IN' ? 'கேட்கிறேன்… பேசுங்கள்' : 'Listening… speak now';
      let finalText = '';
      rec.onresult = e => { let interim = ''; for (let i = e.resultIndex; i < e.results.length; i++) { const t = e.results[i][0].transcript; if (e.results[i].isFinal) finalText += t + ' '; else interim += t; } txt.value = (finalText + interim).trim(); };
      rec.onerror = e => { setResult(e.error === 'not-allowed' ? 'Please allow the microphone for this site.' : 'Could not hear you. Try again or type.', false); };
      rec.onend = () => { mic.classList.remove('listening'); hint.textContent = 'Tap the mic and speak. · மைக்கை தொட்டு பேசுங்கள்.'; rec = null; if (txt.value.trim()) understand(); };
      rec.start();
    });
  }

  // ---------------------------------------------------------- Quick help
  const btn = document.getElementById('chat-btn'), box = document.getElementById('chat');
  if (btn && box) {
    const log = box.querySelector('.log'), form = box.querySelector('form'), input = form.querySelector('input[name="q"]');
    const emailRow = form.querySelector('.email-row'), emailInput = form.querySelector('input[name="email"]');
    const add = (text, who, sources) => {
      const b = document.createElement('div');
      b.className = 'bubble ' + who;
      b.textContent = text;
      if (sources && sources.length) {
        const s = document.createElement('span'); s.className = 'src'; s.textContent = 'From: ' + sources.join(' · '); b.appendChild(s);
      }
      log.appendChild(b); log.scrollTop = log.scrollHeight;
    };
    const toggle = open => { box.classList.toggle('open', open); btn.setAttribute('aria-expanded', open); if (open) input.focus(); };
    btn.addEventListener('click', () => toggle(!box.classList.contains('open')));
    box.querySelector('.close').addEventListener('click', () => toggle(false));
    const ask = async q => {
      add(q, 'me');
      input.value = '';
      const wait = document.createElement('div'); wait.className = 'bubble bot'; wait.textContent = '…'; log.appendChild(wait);
      try {
        const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
          body: JSON.stringify({ q, page: location.pathname, email: emailInput ? emailInput.value : '' }) });
        const d = await r.json();
        wait.remove();
        if (!r.ok) { add(d.error || 'Something went wrong.', 'bot'); return; }
        add(d.answer, 'bot', d.sources);
        if (d.need_email && emailRow) emailRow.hidden = false;
      } catch (e) { wait.remove(); add('Network problem. Please try again.', 'bot'); }
    };
    form.addEventListener('submit', e => { e.preventDefault(); const q = input.value.trim(); if (q) ask(q); });
    box.querySelectorAll('.chip').forEach(c => c.addEventListener('click', () => ask(c.textContent)));
  }

  // ---------------------------------------------------------- Voice desk (browser speech-to-text + text-to-speech)
  const vd = document.getElementById('voicedesk');
  if (vd) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const out = vd.querySelector('.log'), status = vd.querySelector('.status');
    const leadSel = vd.querySelector('select[name="lead_id"]'), langSel = vd.querySelector('select[name="lang"]');
    const startB = vd.querySelector('.start'), talkB = vd.querySelector('.talk'), endB = vd.querySelector('.end'), typed = vd.querySelector('input[name="typed"]');
    let lines = [], started = 0, rec = null;
    const line = (who, text) => {
      lines.push(who + ': ' + text);
      const p = document.createElement('div'); p.className = 'bubble ' + (who === 'Customer' ? 'me' : 'bot'); p.textContent = who + ': ' + text;
      out.appendChild(p); out.scrollTop = out.scrollHeight;
    };
    const speak = text => {
      if (!window.speechSynthesis) return;
      const u = new SpeechSynthesisUtterance(text); u.lang = langSel.value; window.speechSynthesis.speak(u);
    };
    const turn = async text => {
      const r = await fetch('/api/voice/turn', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ lead_id: leadSel.value, text, lang: langSel.value }) });
      const d = await r.json();
      if (!r.ok) { status.textContent = d.error || 'Error'; return; }
      line('Agent', d.reply); speak(d.reply);
    };
    startB.addEventListener('click', async () => {
      if (!leadSel.value) { status.textContent = 'Pick a lead first.'; return; }
      lines = []; out.textContent = ''; started = Date.now();
      talkB.disabled = endB.disabled = false; status.textContent = 'Call started.';
      await turn('');
    });
    talkB.addEventListener('click', () => {
      if (typed.value.trim()) { const t = typed.value.trim(); typed.value = ''; line('Customer', t); turn(t); return; }
      if (!SR) { status.textContent = 'This browser cannot listen. Type what the customer said and press Customer spoke.'; return; }
      rec = new SR(); rec.lang = langSel.value; rec.interimResults = false;
      status.textContent = 'Listening…';
      rec.onresult = e => { const t = e.results[0][0].transcript; status.textContent = ''; line('Customer', t); turn(t); };
      rec.onerror = () => { status.textContent = 'Could not hear clearly. Try again or type it.'; };
      rec.start();
    });
    endB.addEventListener('click', async () => {
      if (!lines.length) return;
      const r = await fetch('/api/voice/save', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ lead_id: leadSel.value, transcript: lines.join('\n'), minutes: Math.max(1, Math.round((Date.now() - started) / 60000)) }) });
      const d = await r.json();
      if (r.ok) location.href = d.url; else status.textContent = d.error || 'Could not save.';
    });
  }
})();
