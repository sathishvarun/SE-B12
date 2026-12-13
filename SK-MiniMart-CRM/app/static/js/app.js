// SK Mini Mart CRM — small helpers. No inline scripts (strict Content-Security-Policy).
(function () {
  const csrf = document.querySelector('meta[name="csrf"]')?.content || '';

  // Bar widths come from data-w (0–100) so no inline styles are needed
  document.querySelectorAll('[data-w]').forEach(el => { el.style.width = Math.max(2, Math.min(100, +el.dataset.w || 0)) + '%'; });

  // Confirm before risky buttons
  document.querySelectorAll('[data-confirm]').forEach(el => el.addEventListener('click', e => {
    if (!window.confirm(el.dataset.confirm)) e.preventDefault();
  }));

  // Phone menu
  const mt = document.querySelector('.menu-toggle');
  if (mt) mt.addEventListener('click', () => { const bar = document.querySelector('.topbar'); const open = bar.classList.toggle('open'); mt.setAttribute('aria-expanded', open); mt.textContent = open ? 'Close' : 'Menu'; });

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
