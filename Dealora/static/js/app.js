/* Dealora front end — plain JS, no build step. Every button here calls the API. */
const S = { me: null, users: [] };
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const view = $('#view');

async function api(method, url, body) {
  const r = await fetch(url, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401) { location.href = '/login'; throw new Error('Please sign in'); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Something went wrong');
  return j;
}
function toast(msg, kind = '') {
  const t = document.createElement('div'); t.className = 'toast ' + kind; t.textContent = msg;
  $('#toasts').append(t); setTimeout(() => t.remove(), kind === 'bad' ? 6000 : 3500);
}
const inr = n => '₹' + Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 });
const short = n => { n = Number(n || 0); return n >= 1e7 ? '₹' + (n / 1e7).toFixed(2) + ' Cr' : n >= 1e5 ? '₹' + (n / 1e5).toFixed(1) + ' L' : inr(n); };
const localNow = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16); };
const when = iso => { if (!iso) return ''; const d = new Date(iso.length <= 10 ? iso + 'T00:00' : iso); return isNaN(d) ? iso : d.toLocaleString('en-IN', { day: 'numeric', month: 'short', year: d.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined, hour: iso.length > 10 ? '2-digit' : undefined, minute: iso.length > 10 ? '2-digit' : undefined }); };
const person = r => [r.first_name, r.last_name].filter(Boolean).join(' ');
const initials = n => (n || '?').split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase();
const debounce = (f, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms); }; };

/* ---------- icons ---------- */
const P = {
  lead: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4.5-6 8-6s7 2 8 6"/><path d="M19 3v4M17 5h4"/>',
  account: '<path d="M4 21V5l8-3 8 3v16"/><path d="M9 21v-4h6v4M8 8h2M14 8h2M8 12h2M14 12h2"/>',
  contact: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="11" r="2.5"/><path d="M5 17c.8-2 2.3-3 4-3s3.2 1 4 3M15 9h3M15 13h3"/>',
  opportunity: '<path d="M12 2v20M17 6H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  activity: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M8 15l2 2 4-4"/>',
  report: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  setup: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1A2 2 0 1 1 4.3 17l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1A2 2 0 1 1 7 4.3l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1A2 2 0 1 1 19.7 7l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  email: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
  call: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
  task: '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
  meeting: '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3"/>',
  note: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>',
  whatsapp: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M9 9.5c.5 2 2 3.5 4 4.5l1.2-1.2 2 1-.5 1.6c-3.6-.2-6.8-3.4-7-7l1.6-.5 1 2z"/>',
  telegram: '<path d="m22 3-20 8 7 2 2 7 4-5 5 4z"/><path d="m9 13 13-10"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', print: '<path d="M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
};
const ico = (k, cls = '') => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${P[k] || ''}</svg>`;
const TL_COLOR = { email: '#1360E2', call: '#0A8F86', task: '#2BA36B', meeting: '#E0702F', note: '#54698D', whatsapp: '#1E9E57', telegram: '#2A86C4' };

/* ---------- objects ---------- */
const OBJ = {
  leads: { one: 'Lead', type: 'lead', color: 'var(--o-lead)', icon: 'lead' },
  accounts: { one: 'Account', type: 'account', color: 'var(--o-account)', icon: 'account' },
  contacts: { one: 'Contact', type: 'contact', color: 'var(--o-contact)', icon: 'contact' },
  opportunities: { one: 'Opportunity', type: 'opportunity', color: 'var(--o-opp)', icon: 'opportunity' },
};
const TYPE2OBJ = { lead: 'leads', account: 'accounts', contact: 'contacts', opportunity: 'opportunities' };
const SOURCES = ['Website', 'WhatsApp', 'Telegram', 'Instagram', 'Facebook', 'Referral', 'Event', 'Walk-in', 'Phone', 'Other'];
const OPEN_STAGES = ['Prospecting', 'Qualification', 'Proposal', 'Negotiation'];
const LOSS = ['Price too high', 'Went silent', 'Chose a competitor', 'Timeline did not fit', 'No budget', 'Other'];
const FIELDS = {
  leads: [['first_name', 'First name'], ['last_name', 'Last name', 'text', 1], ['company', 'Company'], ['title', 'Job title'],
    ['email', 'Email', 'email'], ['phone', 'Phone', 'tel'], ['source', 'Source', SOURCES], ['rating', 'Rating', ['Hot', 'Warm', 'Cold']],
    ['status', 'Status', ['New', 'Working', 'Nurturing', 'Qualified', 'Unqualified'], 0, 'edit'], ['owner_id', 'Owner', 'owner'],
    ['telegram_chat_id', 'Telegram chat ID'], ['notes', 'What do they need?', 'textarea']],
  accounts: [['name', 'Account name', 'text', 1], ['industry', 'Industry'], ['phone', 'Phone', 'tel'], ['website', 'Website'],
    ['city', 'City'], ['annual_revenue', 'Annual revenue (₹)', 'number'], ['owner_id', 'Owner', 'owner']],
  contacts: [['first_name', 'First name'], ['last_name', 'Last name', 'text', 1], ['account_id', 'Account', 'account'], ['title', 'Job title'],
    ['email', 'Email', 'email'], ['phone', 'Phone', 'tel'], ['telegram_chat_id', 'Telegram chat ID'], ['owner_id', 'Owner', 'owner']],
  opportunities: [['name', 'Opportunity name', 'text', 1], ['account_id', 'Account', 'account'], ['contact_id', 'Contact', 'contact'],
    ['amount', 'Amount (₹)', 'number'], ['stage', 'Stage', OPEN_STAGES], ['close_date', 'Expected close', 'date'],
    ['next_step', 'Next step'], ['owner_id', 'Owner', 'owner']],
};

/* ---------- modal ---------- */
function modal({ title, body, ok = 'Save', onOk, okClass = 'primary', cancel = 'Cancel' }) {
  const sc = document.createElement('div'); sc.className = 'scrim';
  sc.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><div class="modal-h"><span>${esc(title)}</span><button class="btn ghost sm" data-x aria-label="Close">✕</button></div>
    <div class="modal-b">${body}<div class="err" hidden></div></div>
    <div class="modal-f">${cancel ? `<button class="btn" data-x>${cancel}</button>` : ''}${onOk ? `<button class="btn ${okClass}" data-ok>${ok}</button>` : ''}</div></div>`;
  const close = () => sc.remove();
  sc.addEventListener('click', e => { if (e.target === sc || e.target.closest('[data-x]')) close(); });
  document.body.append(sc);
  const first = $('input,select,textarea', sc); if (first) setTimeout(() => first.focus(), 30);
  const okBtn = $('[data-ok]', sc);
  if (okBtn) okBtn.onclick = async () => {
    const err = $('.err', sc); err.hidden = true; okBtn.disabled = true; const label = okBtn.innerHTML; okBtn.innerHTML = '<span class="spin"></span>';
    try { await onOk(sc); close(); } catch (e) { err.textContent = e.message; err.hidden = false; } finally { okBtn.disabled = false; okBtn.innerHTML = label; }
  };
  return sc;
}
const read = el => Object.fromEntries($$('[name]', el).map(i => [i.name, i.type === 'checkbox' ? i.checked : i.value.trim()]));

async function fieldHTML([name, label, type = 'text', req, only], v, mode) {
  if (only === 'edit' && mode !== 'edit') return '';
  const val = v?.[name] ?? '';
  const lab = `<label>${esc(label)}${req ? ' *' : ''}</label>`;
  const opts = (list, cur, blank = true) => (blank ? '<option value="">—</option>' : '') + list.map(o => { const [k, t] = Array.isArray(o) ? o : [o, o]; return `<option value="${esc(k)}" ${String(k) === String(cur) ? 'selected' : ''}>${esc(t)}</option>`; }).join('');
  let input;
  if (Array.isArray(type)) input = `<select class="sel" name="${name}">${opts(type, val || (name === 'rating' ? 'Warm' : name === 'stage' ? 'Prospecting' : ''), name !== 'stage')}</select>`;
  else if (type === 'owner') input = `<select class="sel" name="${name}">${opts(S.users.map(u => [u.id, u.name]), val || S.me.user.id, false)}</select>`;
  else if (type === 'account') { const a = await api('GET', '/api/accounts'); input = `<select class="sel" name="${name}">${opts(a.map(x => [x.id, x.name]), val)}</select>`; }
  else if (type === 'contact') { const c = await api('GET', '/api/contacts'); input = `<select class="sel" name="${name}">${opts(c.map(x => [x.id, person(x) + (x.account ? ' · ' + x.account : '')]), val)}</select>`; }
  else if (type === 'textarea') input = `<textarea class="input" name="${name}" rows="3">${esc(val)}</textarea>`;
  else input = `<input class="input" name="${name}" type="${type}" value="${esc(val)}" ${req ? 'required' : ''}>`;
  return `<div class="f ${type === 'textarea' ? 'full' : ''}">${lab}${input}</div>`;
}
async function recordForm(obj, rec, defaults = {}) {
  const mode = rec ? 'edit' : 'new';
  const v = { ...defaults, ...(rec || {}) };
  const parts = await Promise.all(FIELDS[obj].map(f => fieldHTML(f, v, mode)));
  modal({
    title: (rec ? 'Edit ' : 'New ') + OBJ[obj].one, body: `<div class="fgrid">${parts.join('')}</div>`,
    onOk: async el => {
      const data = read(el);
      if (rec) { await api('PATCH', `/api/${obj}/${rec.id}`, data); toast('Saved', 'ok'); render(); }
      else {
        const r = await api('POST', `/api/${obj}`, data);
        toast(obj === 'leads' ? 'Lead created — welcome email and follow-up task are being done (refresh in a few seconds)' : OBJ[obj].one + ' created', 'ok');
        location.hash = `#/r/${obj}/${r.id}`;
      }
    }
  });
}

/* ---------- header: search, menu, ask ---------- */
const gs = $('#gsearch'), gr = $('#gresults');
gs.addEventListener('input', debounce(async () => {
  const q = gs.value.trim(); if (q.length < 2) { gr.hidden = true; return; }
  const res = await api('GET', '/api/search/all?q=' + encodeURIComponent(q));
  gr.innerHTML = res.length ? res.map((r, i) => `<a href="#/r/${r.obj}/${r.id}" class="${i ? '' : 'on'}"><span class="oicon" style="background:${OBJ[r.obj].color};width:26px;height:26px">${ico(OBJ[r.obj].icon)}</span><span><b>${esc(r.name)}</b><br><span class="small muted">${OBJ[r.obj].one}${r.sub ? ' · ' + esc(r.sub) : ''}</span></span></a>`).join('') : '<div class="empty">No matches</div>';
  gr.hidden = false;
}, 220));
gs.addEventListener('keydown', e => { if (e.key === 'Enter') { const a = $('a', gr); if (a) { location.hash = a.getAttribute('href'); gr.hidden = true; gs.value = ''; } } if (e.key === 'Escape') gr.hidden = true; });
gr.addEventListener('click', () => { gr.hidden = true; gs.value = ''; });
document.addEventListener('click', e => { if (!e.target.closest('.gsearch')) gr.hidden = true; if (!e.target.closest('#menu,#meBtn')) $('#menu').hidden = true; });

$('#meBtn').onclick = () => {
  const m = $('#menu'), me = S.me;
  m.innerHTML = `<div class="who"><b>${esc(me.user.name)}</b><div class="small muted">${esc(me.user.email)} · ${me.user.role === 'admin' ? 'Admin' : 'User'}</div><div class="small muted">${esc(me.company.name)}</div></div>
    ${me.gmail ? `<div class="small" style="padding:6px 12px;color:var(--green)">Gmail connected: ${esc(me.gmail)}</div><button data-a="disc">Disconnect Gmail</button>`
      : me.status.google ? `<a href="/auth/google/start?mode=connect">Connect Gmail &amp; Calendar</a>` : `<div class="small muted" style="padding:6px 12px">Gmail: admin must add Google keys first</div>`}
    ${me.user.role === 'admin' ? '<a href="#/setup">Setup</a>' : ''}
    <button data-a="out" style="color:var(--red)">Sign out</button>`;
  m.hidden = !m.hidden;
  m.onclick = async e => {
    const a = e.target.closest('[data-a]')?.dataset.a;
    if (a === 'out') { await api('POST', '/api/logout'); location.href = '/login'; }
    if (a === 'disc') { await api('POST', '/api/gmail/disconnect'); await loadMe(); toast('Gmail disconnected'); m.hidden = true; render(); }
    if (e.target.closest('a')) m.hidden = true;
  };
};

$('#askBtn').onclick = () => {
  const d = document.createElement('div'); d.className = 'scrim'; d.style.placeItems = 'stretch';
  const ready = S.me.status.ai;
  d.innerHTML = `<aside class="drawer"><div class="modal-h"><span>Ask about your sales</span><button class="btn ghost sm" data-x>✕</button></div><div class="modal-b">
    ${ready ? '' : '<div class="banner"><div class="grow"><b>Claude is not connected.</b><br><span class="small">The admin adds the Claude key with <code>./set-keys.sh</code>, then restarts.</span></div></div>'}
    <textarea class="input" id="q" rows="3" placeholder="e.g. Which leads haven't replied this week?" ${ready ? '' : 'disabled'}></textarea>
    <div class="row2" style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0">${['Which hot leads need a call today?', 'What is closing this month?', 'Why are we losing deals?', 'Summarise customer complaints'].map(x => `<button class="chip blue" data-ex>${x}</button>`).join('')}</div>
    <button class="btn primary" id="go" ${ready ? '' : 'disabled'}>Ask</button><div id="ans"></div></div></aside>`;
  document.body.append(d);
  d.addEventListener('click', e => { if (e.target === d || e.target.closest('[data-x]')) d.remove(); if (e.target.closest('[data-ex]') && ready) { $('#q', d).value = e.target.textContent; } });
  $('#go', d).onclick = async () => {
    const b = $('#go', d); b.disabled = true; b.innerHTML = '<span class="spin"></span> Thinking';
    try { const r = await api('POST', '/api/ai/ask', { question: $('#q', d).value }); $('#ans', d).innerHTML = `<div class="answer">${esc(r.answer)}</div>`; }
    catch (e) { $('#ans', d).innerHTML = `<div class="err">${esc(e.message)}</div>`; }
    b.disabled = false; b.textContent = 'Ask';
  };
};

/* ---------- pages ---------- */
function pageHead(icon, color, small, title, acts = '') {
  return `<div class="ph"><span class="oicon lg" style="background:${color}">${ico(icon)}</span><div class="t"><small>${esc(small)}</small><h1>${esc(title)}</h1></div><div class="acts">${acts}</div></div>`;
}
const statusChip = s => `<span class="chip ${{ New: 'blue', Working: 'gold', Nurturing: 'teal', Qualified: 'green', Converted: 'green', Unqualified: '', 'Closed Won': 'green', 'Closed Lost': 'red', Negotiation: 'gold', Proposal: 'blue', Qualification: 'teal', Prospecting: '' }[s] || ''}">${esc(s)}</span>`;
const ratingChip = r => r ? `<span class="chip ${{ Hot: 'red', Warm: 'gold', Cold: 'blue' }[r]}">${r}</span>` : '';

async function home() {
  const h = await api('GET', '/api/home/summary');
  const me = S.me;
  const maxStage = Math.max(1, ...h.stages.map(s => s.amount));
  const stageMap = Object.fromEntries(h.stages.map(s => [s.stage, s]));
  const banner = !me.gmail ? `<div class="banner"><div class="grow"><b>Connect your Gmail</b><br><span class="small">So welcome and follow-up emails go out from your address and meetings get Google Meet links.</span></div>
    ${me.status.google ? '<a class="btn primary" href="/auth/google/start?mode=connect">Connect Gmail</a>' : me.user.role === 'admin' ? '<a class="btn" href="#/setup/connections">How to set up Google</a>' : '<span class="small muted">Ask your admin to set up Google</span>'}</div>` : '';
  view.innerHTML = `${banner}
  <div class="kpis">
    <div class="card kpi"><small>Open leads</small><b class="num">${h.open_leads}</b><span class="s">${h.new_leads_7d} new in 7 days</span></div>
    <div class="card kpi"><small>Open pipeline</small><b class="num">${short(h.pipeline)}</b><span class="s">all open opportunities</span></div>
    <div class="card kpi"><small>Won this month</small><b class="num">${short(h.won_month)}</b><span class="s">closed won</span></div>
    <div class="card kpi"><small>Overdue tasks</small><b class="num" style="color:${h.overdue ? 'var(--red)' : 'inherit'}">${h.overdue}</b><span class="s">need attention</span></div>
  </div>
  <div class="g2"><div class="stack">
    <div class="card"><div class="card-h"><h3>My open tasks</h3><a href="#/activities">View all</a></div>
      ${h.tasks.length ? h.tasks.map(t => `<div class="li"><button class="chk" data-done="${t.id}" title="Mark done"></button><div class="grow"><b>${esc(t.subject)}</b><span>${t.related_name ? `<a href="#/r/${TYPE2OBJ[t.related_type]}/${t.related_id}">${esc(t.related_name)}</a> · ` : ''}${t.due_at ? 'Due ' + when(t.due_at) : 'No due date'}</span></div>${t.due_at && t.due_at < localNow() ? '<span class="chip red">Overdue</span>' : ''}</div>`).join('') : '<div class="empty">Nothing open. Nice.</div>'}</div>
    <div class="card"><div class="card-h"><h3>Done automatically</h3><span class="small muted">emails, scores and follow-ups</span></div>
      ${h.auto.length ? h.auto.map(a => `<div class="li"><span class="tl-ic" style="background:${TL_COLOR[a.type] || '#54698D'}">${ico(a.type)}</span><div class="grow"><b>${esc(a.subject)}</b><span>${a.related_name ? esc(a.related_name) + ' · ' : ''}${when(a.created_at)}</span></div>${a.status === 'not_sent' ? '<span class="chip gold" title="' + esc(a.detail) + '">Not sent</span>' : a.status === 'sent' ? '<span class="chip green">Sent</span>' : ''}</div>`).join('') : '<div class="empty">Add a lead and watch this fill up.</div>'}</div>
  </div><div class="stack">
    <div class="card"><div class="card-h"><h3>Ask your data</h3></div><div class="card-b"><div class="ask"><input class="input" id="hq" placeholder="${me.status.ai ? 'Which deals close this month?' : 'Admin needs to add the Claude key first'}" ${me.status.ai ? '' : 'disabled'}><button class="btn primary" id="hgo" ${me.status.ai ? '' : 'disabled'}>Ask</button></div><div id="hans"></div></div></div>
    <div class="card"><div class="card-h"><h3>Pipeline</h3><a href="#/opportunities?view=board">Open board</a></div><div class="card-b">
      ${OPEN_STAGES.map(s => { const x = stageMap[s] || { n: 0, amount: 0 }; return `<div class="hbar"><span>${s} <span class="faint">(${x.n})</span></span><span class="tr"><i style="width:${x.amount / maxStage * 100}%;background:var(--blue)"></i></span><span class="num right">${short(x.amount)}</span></div>`; }).join('')}</div></div>
    <div class="card"><div class="card-h"><h3>Upcoming meetings</h3></div>
      ${h.meetings.length ? h.meetings.map(m => `<div class="li"><span class="tl-ic" style="background:${TL_COLOR.meeting}">${ico('meeting')}</span><div class="grow"><b>${esc(m.subject)}</b><span>${when(m.due_at)}${m.related_name ? ' · ' + esc(m.related_name) : ''}</span></div>${m.meet_link ? `<a class="btn sm" href="${esc(m.meet_link)}" target="_blank" rel="noopener">Join</a>` : ''}</div>`).join('') : '<div class="empty">No meetings booked.</div>'}</div>
    <div class="card"><div class="card-h"><h3>Newest leads</h3><button class="btn sm primary" id="hNewLead">${ico('plus')} New lead</button></div>
      ${h.recent_leads.length ? h.recent_leads.map(l => `<div class="li"><span class="av" style="background:var(--o-lead)">${initials(person(l))}</span><div class="grow"><b><a href="#/r/leads/${l.id}">${esc(person(l))}</a></b><span>${esc(l.company || '')} ${l.source ? '· ' + esc(l.source) : ''}</span></div>${ratingChip(l.rating)}</div>`).join('') : '<div class="empty">No leads yet.</div>'}</div>
  </div></div>`;
  $$('[data-done]').forEach(b => b.onclick = async () => { await api('PATCH', '/api/activities/' + b.dataset.done, { status: 'done' }); toast('Task done', 'ok'); home(); });
  $('#hNewLead').onclick = () => recordForm('leads');
  const ask = async () => {
    const out = $('#hans'), b = $('#hgo'); b.disabled = true; b.innerHTML = '<span class="spin"></span>';
    try { const r = await api('POST', '/api/ai/ask', { question: $('#hq').value }); out.innerHTML = `<div class="answer">${esc(r.answer)}</div>`; }
    catch (e) { out.innerHTML = `<div class="err">${esc(e.message)}</div>`; }
    b.disabled = false; b.textContent = 'Ask';
  };
  $('#hgo').onclick = ask; $('#hq').onkeydown = e => { if (e.key === 'Enter') ask(); };
}

/* list views */
const LIST_VIEWS = {
  leads: [['open', 'Open leads'], ['', 'All leads'], ['mine', 'My leads'], ['New', 'New'], ['Working', 'Working'], ['Qualified', 'Qualified'], ['Converted', 'Converted'], ['Unqualified', 'Unqualified']],
  accounts: [['', 'All accounts'], ['mine', 'My accounts']],
  contacts: [['', 'All contacts'], ['mine', 'My contacts']],
  opportunities: [['open', 'Open opportunities'], ['', 'All opportunities'], ['mine', 'My opportunities'], ['Closed Won', 'Closed won'], ['Closed Lost', 'Closed lost']],
};
const COLS = {
  leads: [['Name', r => `<a href="#/r/leads/${r.id}">${esc(person(r))}</a>`, 'name'], ['Company', r => esc(r.company)], ['Email', r => esc(r.email)], ['Phone', r => esc(r.phone)], ['Source', r => esc(r.source)], ['Status', r => statusChip(r.status)], ['Rating', r => ratingChip(r.rating) + ` <span class="faint num">${r.score || ''}</span>`], ['Owner', r => esc(r.owner)]],
  accounts: [['Account', r => `<a href="#/r/accounts/${r.id}">${esc(r.name)}</a>`, 'name'], ['Industry', r => esc(r.industry)], ['City', r => esc(r.city)], ['Phone', r => esc(r.phone)], ['Contacts', r => r.contacts_count], ['Open pipeline', r => short(r.open_amount)], ['Owner', r => esc(r.owner)]],
  contacts: [['Name', r => `<a href="#/r/contacts/${r.id}">${esc(person(r))}</a>`, 'name'], ['Account', r => r.account_id ? `<a href="#/r/accounts/${r.account_id}">${esc(r.account)}</a>` : ''], ['Title', r => esc(r.title)], ['Email', r => esc(r.email)], ['Phone', r => esc(r.phone)], ['Owner', r => esc(r.owner)]],
  opportunities: [['Opportunity', r => `<a href="#/r/opportunities/${r.id}">${esc(r.name)}</a>`, 'name'], ['Account', r => r.account_id ? `<a href="#/r/accounts/${r.account_id}">${esc(r.account)}</a>` : ''], ['Amount', r => `<span class="num">${inr(r.amount)}</span>`], ['Stage', r => statusChip(r.stage)], ['Close date', r => when(r.close_date)], ['Probability', r => r.probability + '%'], ['Owner', r => esc(r.owner)]],
};
async function listPage(obj, params) {
  const st = (listPage.st ||= {})[obj] ||= { filter: LIST_VIEWS[obj][0][0], q: '', view: 'list' };
  if (params.get('view')) st.view = params.get('view');
  const o = OBJ[obj];
  const isOpp = obj === 'opportunities';
  view.innerHTML = `<div class="card">${pageHead(o.icon, o.color, o.one + 's', LIST_VIEWS[obj].find(v => v[0] === st.filter)?.[1] || '', `<button class="btn primary" id="new">${ico('plus')} New</button>`)}
    <div class="toolbar"><select class="sel" id="flt">${LIST_VIEWS[obj].map(([k, t]) => `<option value="${esc(k)}" ${k === st.filter ? 'selected' : ''}>${t}</option>`).join('')}</select>
    <input class="input" id="lq" placeholder="Search this list" value="${esc(st.q)}" style="flex:1;max-width:320px">
    <span class="small muted" id="cnt"></span>
    ${isOpp ? `<span style="margin-left:auto" class="seg"><button data-v="list" class="${st.view === 'list' ? 'on' : ''}">List</button><button data-v="board" class="${st.view === 'board' ? 'on' : ''}">Board</button></span>` : ''}</div>
    <div id="lbody"></div></div>`;
  $('#new').onclick = () => recordForm(obj);
  $('#flt').onchange = e => { st.filter = e.target.value; listPage(obj, params); };
  $('#lq').oninput = debounce(e => { st.q = e.target.value; load(); }, 250);
  $$('[data-v]').forEach(b => b.onclick = () => { st.view = b.dataset.v; history.replaceState(null, '', '#/opportunities'); listPage(obj, new URLSearchParams()); });
  async function load() {
    const rows = await api('GET', `/api/${obj}?q=${encodeURIComponent(st.q)}&filter=${encodeURIComponent(isOpp && st.view === 'board' ? '' : st.filter)}`);
    $('#cnt').textContent = rows.length + (rows.length === 1 ? ' item' : ' items');
    if (isOpp && st.view === 'board') return board(rows);
    $('#lbody').innerHTML = rows.length ? `<div class="tbl-wrap"><table class="tbl cardify"><thead><tr>${COLS[obj].map(c => `<th>${c[0]}</th>`).join('')}</tr></thead><tbody>
      ${rows.map(r => `<tr data-id="${r.id}">${COLS[obj].map(c => `<td data-l="${c[0]}" class="${c[2] || ''}">${c[1](r) ?? ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
      : `<div class="empty">Nothing here yet. <a href="#" id="emptyNew">Create a ${o.one.toLowerCase()}</a></div>`;
    $$('#lbody tbody tr').forEach(tr => tr.onclick = e => { if (!e.target.closest('a')) location.hash = `#/r/${obj}/${tr.dataset.id}`; });
    const en = $('#emptyNew'); if (en) en.onclick = e => { e.preventDefault(); recordForm(obj); };
  }
  function board(rows) {
    const cols = [...OPEN_STAGES, 'Closed Won', 'Closed Lost'];
    $('#lbody').innerHTML = `<div class="board">${cols.map(s => { const list = rows.filter(r => r.stage === s); return `<div class="bcol" data-stage="${s}"><div class="bcol-h">${s} <span>${list.length} · ${short(list.reduce((a, r) => a + (r.amount || 0), 0))}</span></div><div class="cards">
      ${list.map(r => `<div class="dcard" draggable="true" data-id="${r.id}"><b>${esc(r.name)}</b><div class="amt num">${inr(r.amount)}</div><div class="m"><span>${esc(r.account || '')}</span><span>${when(r.close_date)}</span></div></div>`).join('')}</div></div>`; }).join('')}</div>
      <p class="small muted" style="padding:0 16px 14px">Drag a card to another column to change its stage. Tap a card to open it.</p>`;
    $$('.dcard').forEach(c => { c.ondragstart = e => e.dataTransfer.setData('text', c.dataset.id); c.onclick = () => location.hash = `#/r/opportunities/${c.dataset.id}`; });
    $$('.bcol').forEach(col => {
      col.ondragover = e => { e.preventDefault(); col.classList.add('over'); };
      col.ondragleave = () => col.classList.remove('over');
      col.ondrop = async e => {
        e.preventDefault(); col.classList.remove('over');
        const id = e.dataTransfer.getData('text'), s = col.dataset.stage;
        const r = rows.find(x => String(x.id) === id); if (!r || r.stage === s) return;
        if (s.startsWith('Closed')) return closeOpp(r, s === 'Closed Won', load);
        try { await api('PATCH', `/api/opportunities/${id}`, { stage: s }); toast(`Moved to ${s}`, 'ok'); load(); } catch (er) { toast(er.message, 'bad'); }
      };
    });
  }
  load();
}

function closeOpp(r, won, after) {
  modal({
    title: won ? 'Close as won' : 'Close as lost', okClass: won ? 'green' : 'primary', ok: won ? 'Mark won' : 'Mark lost',
    body: won ? `<div class="f"><label>Final amount (₹)</label><input class="input" name="amount" type="number" value="${r.amount || ''}" style="width:100%"></div>`
      : `<div class="fgrid"><div class="f full"><label>Why was it lost? *</label><select class="sel" name="reason">${'<option value="">Pick a reason</option>' + LOSS.map(x => `<option>${x}</option>`).join('')}</select></div></div>`,
    onOk: async el => { const d = read(el); await api('POST', `/api/opportunities/${r.id}/close`, { won, ...d }); toast(won ? 'Closed won 🎉' : 'Closed lost — reason saved for the year report', 'ok'); after(); }
  });
}

/* record page */
async function recordPage(obj, id) {
  const o = OBJ[obj];
  const { record: r, related, activities } = await api('GET', `/api/${obj}/${id}`);
  const name = r.name || person(r);
  const me = S.me;
  let hl, acts = '', path = '';
  if (obj === 'leads') {
    hl = [['Company', esc(r.company)], ['Email', r.email ? `<a href="mailto:${esc(r.email)}">${esc(r.email)}</a>` : ''], ['Phone', esc(r.phone)], ['Rating', ratingChip(r.rating) + ` <span class="faint">score ${r.score}</span>`]];
    const steps = ['New', 'Working', 'Nurturing', 'Qualified', 'Converted'];
    const idx = steps.indexOf(r.status);
    path = r.status === 'Unqualified' ? '<div class="path"><button class="lost">Unqualified</button></div>' : `<div class="path">${steps.map((s, i) => `<button data-step="${s}" class="${i < idx ? 'done' : i === idx ? (s === 'Converted' ? 'won' : 'cur') : ''}">${s}</button>`).join('')}</div>`;
    acts = r.status === 'Converted' ? `${r.converted_account_id ? `<a class="btn" href="#/r/accounts/${r.converted_account_id}">Account</a>` : ''}${r.converted_opportunity_id ? `<a class="btn" href="#/r/opportunities/${r.converted_opportunity_id}">Opportunity</a>` : ''}` : `<button class="btn green" id="convert">Convert</button>`;
  } else if (obj === 'opportunities') {
    hl = [['Account', r.account_id ? `<a href="#/r/accounts/${r.account_id}">${esc(r.account)}</a>` : ''], ['Amount', `<span class="num">${inr(r.amount)}</span>`], ['Close date', when(r.close_date)], ['Probability', r.probability + '%']];
    const closed = r.stage.startsWith('Closed'), idx = OPEN_STAGES.indexOf(r.stage);
    path = `<div class="path">${OPEN_STAGES.map((s, i) => `<button data-step="${s}" class="${closed || i < idx ? 'done' : i === idx ? 'cur' : ''}">${s}</button>`).join('')}<button data-step="close" class="${r.stage === 'Closed Won' ? 'won' : r.stage === 'Closed Lost' ? 'lost' : ''}">${closed ? r.stage : 'Closed'}</button></div>`;
    acts = closed ? `<button class="btn" id="reopen">Reopen</button>` : `<button class="btn green" id="won">Close won</button><button class="btn" id="lost">Close lost</button>`;
    if (r.loss_reason) hl.push(['Loss reason', esc(r.loss_reason)]);
  } else if (obj === 'accounts') {
    hl = [['Industry', esc(r.industry)], ['City', esc(r.city)], ['Phone', esc(r.phone)], ['Open pipeline', short(r.open_amount)]];
    acts = `<button class="btn" id="newContact">New contact</button><button class="btn" id="newOpp">New opportunity</button>`;
  } else {
    hl = [['Account', r.account_id ? `<a href="#/r/accounts/${r.account_id}">${esc(r.account)}</a>` : ''], ['Title', esc(r.title)], ['Email', r.email ? `<a href="mailto:${esc(r.email)}">${esc(r.email)}</a>` : ''], ['Phone', esc(r.phone)]];
    acts = `<button class="btn" id="newOpp">New opportunity</button>`;
  }
  acts += `<button class="btn" id="edit">Edit</button><button class="btn danger" id="del">Delete</button>`;
  const email = r.email || related.contact?.email || related.contacts?.[0]?.email || '';
  const details = FIELDS[obj].filter(f => !['owner_id'].includes(f[0])).map(([k, l, t]) => {
    let v = r[k];
    if (k === 'account_id') v = r.account; if (k === 'contact_id') v = related.contact ? person(related.contact) : '';
    if (t === 'number') v = v ? inr(v) : ''; if (t === 'date') v = when(v);
    return `<div class="f ${t === 'textarea' ? 'full' : ''}"><label>${esc(l)}</label><div class="v">${esc(v ?? '') || '<span class="faint">—</span>'}</div></div>`;
  }).join('') + `<div class="f"><label>Owner</label><div class="v">${esc(r.owner)}</div></div><div class="f"><label>Created</label><div class="v">${when(r.created_at)}</div></div>`;
  const relHTML = [];
  if (related.contacts) relHTML.push(`<div class="card-h"><h3>Contacts (${related.contacts.length})</h3></div>${related.contacts.map(c => `<div class="rel-item"><span class="oicon" style="background:var(--o-contact);width:28px;height:28px">${ico('contact')}</span><div style="flex:1"><a href="#/r/contacts/${c.id}"><b>${esc(person(c))}</b></a><div class="small muted">${esc(c.title || '')} ${esc(c.email || '')}</div></div></div>`).join('') || '<div class="empty">None</div>'}`);
  if (related.opportunities) relHTML.push(`<div class="card-h"><h3>Opportunities (${related.opportunities.length})</h3></div>${related.opportunities.map(x => `<div class="rel-item"><span class="oicon" style="background:var(--o-opp);width:28px;height:28px">${ico('opportunity')}</span><div style="flex:1"><a href="#/r/opportunities/${x.id}"><b>${esc(x.name)}</b></a><div class="small muted">${inr(x.amount)} · ${esc(x.stage)}</div></div></div>`).join('') || '<div class="empty">None</div>'}`);
  if (related.contact) relHTML.push(`<div class="card-h"><h3>Contact</h3></div><div class="rel-item"><span class="oicon" style="background:var(--o-contact);width:28px;height:28px">${ico('contact')}</span><div><a href="#/r/contacts/${related.contact.id}"><b>${esc(person(related.contact))}</b></a><div class="small muted">${esc(related.contact.email || '')} ${esc(related.contact.phone || '')}</div></div></div>`);

  view.innerHTML = `<div class="card rec-h"><div class="rec-top"><span class="oicon lg" style="background:${o.color}">${ico(o.icon)}</span><div class="t"><small>${o.one}</small><h1>${esc(name)}</h1></div><div class="ph acts" style="padding:0">${acts}</div></div>
    <div class="hl">${hl.map(([l, v]) => `<div><small>${l}</small><b>${v || '<span class="faint">—</span>'}</b></div>`).join('')}</div>${path}</div>
    <div class="cols"><div class="stack"><div class="card"><div class="card-h"><h3>Details</h3></div><div class="card-b"><div class="fgrid">${details}</div></div></div>${relHTML.length ? `<div class="card">${relHTML.join('')}</div>` : ''}</div>
    <div class="stack"><div class="card"><div class="tabs" id="ctabs">${['email', 'whatsapp', 'telegram', 'call', 'task', 'meeting'].map((t, i) => `<button data-t="${t}" class="${i ? '' : 'on'}">${{ email: 'Email', whatsapp: 'WhatsApp', telegram: 'Telegram', call: 'Log a call', task: 'New task', meeting: 'Meeting' }[t]}</button>`).join('')}</div><div id="comp"></div></div>
    <div class="card"><div class="card-h"><h3>Activity</h3><span class="small muted">${activities.length} items</span></div><div class="tl">${activities.length ? activities.map(tlItem).join('') : '<div class="empty">No activity yet.</div>'}</div></div></div></div>`;

  const rerender = () => recordPage(obj, id);
  $('#edit').onclick = () => recordForm(obj, r);
  $('#del').onclick = () => modal({ title: `Delete ${o.one.toLowerCase()}?`, body: `<p><b>${esc(name)}</b> and its activity will be removed. This cannot be undone.</p>`, ok: 'Delete', okClass: 'primary', onOk: async () => { await api('DELETE', `/api/${obj}/${id}`); toast('Deleted'); location.hash = '#/' + obj; } });
  $$('[data-step]').forEach(b => b.onclick = async () => {
    const s = b.dataset.step;
    if (obj === 'leads') { if (s === 'Converted') return convert(); if (r.status === 'Converted') return; await api('PATCH', `/api/leads/${id}`, { status: s }); toast('Status: ' + s, 'ok'); return rerender(); }
    if (s === 'close') { if (r.stage.startsWith('Closed')) return; return modal({ title: 'Close this opportunity', body: '<p>Did you win or lose it?</p>', cancel: '', onOk: null }).querySelector('.modal-f').append(...closeButtons()); }
    if (r.stage.startsWith('Closed')) return toast('Reopen it first', 'bad');
    try { await api('PATCH', `/api/opportunities/${id}`, { stage: s }); toast('Stage: ' + s, 'ok'); rerender(); } catch (e) { toast(e.message, 'bad'); }
  });
  function closeButtons() {
    const w = document.createElement('button'); w.className = 'btn green'; w.textContent = 'Won'; w.onclick = () => { w.closest('.scrim').remove(); closeOpp(r, true, rerender); };
    const l = document.createElement('button'); l.className = 'btn'; l.textContent = 'Lost'; l.onclick = () => { l.closest('.scrim').remove(); closeOpp(r, false, rerender); };
    return [l, w];
  }
  const convert = () => modal({
    title: 'Convert lead', ok: 'Convert',
    body: `<p class="small muted" style="margin-bottom:12px">Creates an account, a contact and (optionally) an opportunity. The lead's history moves with them.</p>
      <div class="fgrid"><div class="f full"><label>Account name</label><input class="input" name="account_name" value="${esc(r.company || person(r))}"></div>
      <div class="f full"><label><input type="checkbox" name="create_opportunity" checked> Create an opportunity</label></div>
      <div class="f"><label>Opportunity name</label><input class="input" name="opportunity_name" value="${esc((r.company || person(r)) + ' - New deal')}"></div>
      <div class="f"><label>Amount (₹)</label><input class="input" name="amount" type="number"></div>
      <div class="f"><label>Expected close</label><input class="input" name="close_date" type="date"></div></div>`,
    onOk: async el => { const res = await api('POST', `/api/leads/${id}/convert`, read(el)); toast('Converted', 'ok'); location.hash = res.opportunity_id ? `#/r/opportunities/${res.opportunity_id}` : `#/r/contacts/${res.contact_id}`; }
  });
  $('#convert') && ($('#convert').onclick = convert);
  $('#won') && ($('#won').onclick = () => closeOpp(r, true, rerender));
  $('#lost') && ($('#lost').onclick = () => closeOpp(r, false, rerender));
  $('#reopen') && ($('#reopen').onclick = async () => { await api('POST', `/api/opportunities/${id}/reopen`); toast('Reopened'); rerender(); });
  $('#newOpp') && ($('#newOpp').onclick = () => recordForm('opportunities', null, { account_id: obj === 'accounts' ? r.id : r.account_id, contact_id: obj === 'contacts' ? r.id : '', name: (r.name || r.account || person(r)) + ' - New deal' }));
  $('#newContact') && ($('#newContact').onclick = () => recordForm('contacts', null, { account_id: r.id }));

  /* composer */
  const rt = o.type;
  const hint = t => `<div class="small" style="color:var(--gold)">${t}</div>`;
  const C = {
    email: () => `${me.gmail ? `<div class="small muted">From ${esc(me.gmail)}</div>` : hint(me.status.google ? 'Gmail not connected — the email will be saved here but not sent. <a href="/auth/google/start?mode=connect">Connect Gmail</a>' : 'Gmail not connected — the email will be saved here but not sent. Admin must add Google keys first.')}
      <input class="input" name="to" placeholder="To" value="${esc(email)}"><input class="input" name="subject" placeholder="Subject"><textarea class="input" name="body" rows="6" placeholder="Write your email"></textarea>
      <div class="row2"><input class="input" name="instruction" placeholder="Tell AI what to write (optional)" style="flex:1;min-width:160px"><button class="btn" data-ai ${me.status.ai ? '' : 'disabled title="Claude key not set"'}>Write with AI</button><button class="btn primary" data-send>Send</button></div>`,
    whatsapp: () => `${me.status.whatsapp ? '' : hint('WhatsApp is not set up yet. Admin: Setup → Connections.')}<div class="small muted">To ${esc(r.phone || related.contact?.phone || 'no phone on record')}</div><textarea class="input" name="body" rows="4" placeholder="Message"></textarea><div class="row2"><button class="btn primary" data-send ${me.status.whatsapp ? '' : 'disabled'}>Send WhatsApp</button></div>`,
    telegram: () => `${me.status.telegram ? '' : hint('Telegram is not set up yet. Admin: Setup → Connections.')}<div class="small muted">Chat ID: ${esc(r.telegram_chat_id || related.contact?.telegram_chat_id || 'not added — edit the record')}</div><textarea class="input" name="body" rows="4" placeholder="Message"></textarea><div class="row2"><button class="btn primary" data-send ${me.status.telegram ? '' : 'disabled'}>Send on Telegram</button></div>`,
    call: () => `<input class="input" name="subject" placeholder="Call subject (optional)"><textarea class="input" name="body" rows="4" placeholder="What did they say?"></textarea>${rt === 'lead' ? '<label class="small"><input type="checkbox" name="replied"> They responded — stop automatic follow-ups</label>' : ''}<div class="row2"><button class="btn primary" data-send>Log call</button></div>`,
    task: () => `<input class="input" name="subject" placeholder="What needs doing?"><div class="row2"><label class="small muted">Due</label><input class="input" type="datetime-local" name="due_at"><button class="btn primary" data-send>Save task</button></div>`,
    meeting: () => `${me.gmail ? '<div class="small muted">A Google Meet link and calendar invite will be sent to the person.</div>' : hint('Without Gmail connected the meeting is saved here only (no invite).')}
      <input class="input" name="subject" placeholder="Meeting title" value="Meeting with ${esc(r.first_name || r.name || '')}"><div class="row2"><input class="input" type="datetime-local" name="due_at"><select class="sel" name="minutes"><option value="15">15 min</option><option value="30" selected>30 min</option><option value="45">45 min</option><option value="60">1 hour</option></select></div>
      <input class="input" name="to" placeholder="Invite email" value="${esc(email)}"><textarea class="input" name="body" rows="2" placeholder="Agenda (optional)"></textarea><div class="row2"><button class="btn primary" data-send>Book meeting</button></div>`,
  };
  const showComp = t => {
    $$('#ctabs button').forEach(b => b.classList.toggle('on', b.dataset.t === t));
    const c = $('#comp'); c.innerHTML = `<div class="composer">${C[t]()}</div>`;
    const ai = $('[data-ai]', c);
    if (ai) ai.onclick = async () => {
      ai.disabled = true; ai.innerHTML = '<span class="spin"></span> Writing';
      try { const d = await api('POST', '/api/ai/draft', { related_type: rt, related_id: id, instruction: $('[name=instruction]', c).value }); $('[name=subject]', c).value = d.subject; $('[name=body]', c).value = d.body; }
      catch (e) { toast(e.message, 'bad'); } ai.disabled = false; ai.textContent = 'Write with AI';
    };
    $('[data-send]', c).onclick = async e => {
      const b = e.currentTarget; const d = read(c); delete d.instruction;
      b.disabled = true;
      try {
        const res = await api('POST', '/api/activities', { ...d, type: t, related_type: rt, related_id: id });
        toast(res.status === 'not_sent' ? res.detail : res.meet_link ? 'Meeting booked — Meet invite sent' : t === 'task' ? 'Task saved' : t === 'call' ? 'Call logged' : res.detail || 'Done', res.status === 'not_sent' ? 'bad' : 'ok');
        rerender();
      } catch (er) { toast(er.message, 'bad'); b.disabled = false; }
    };
  };
  $$('#ctabs button').forEach(b => b.onclick = () => showComp(b.dataset.t));
  showComp('email');
  bindTimeline(rerender, obj === 'leads' && r.status !== 'Converted' ? convert : null);
}

function tlItem(a) {
  const st = { sent: '<span class="chip green">Sent</span>', not_sent: '<span class="chip gold">Not sent</span>', open: '<span class="chip blue">Open</span>', done: a.type === 'task' ? '<span class="chip green">Done</span>' : '', scheduled: '<span class="chip teal">Scheduled</span>' }[a.status] || '';
  const senti = a.sentiment ? `<span class="chip ${{ positive: 'green', negative: 'red', neutral: '' }[a.sentiment]}">${a.sentiment}</span>` : '';
  const check = a.type === 'task' ? `<button class="chk ${a.status === 'done' ? 'on' : ''}" data-task="${a.id}" data-st="${a.status}" title="Mark ${a.status === 'done' ? 'open' : 'done'}">${a.status === 'done' ? '✓' : ''}</button>` : '';
  return `<div class="tl-item"><span class="tl-ic" style="background:${TL_COLOR[a.type] || '#54698D'}">${ico(a.type)}</span><div class="tl-b">
    <div class="top">${check}<b>${esc(a.subject)}</b>${st}${senti}${a.by_ai ? '<span class="ai-tag">AUTO</span>' : ''}</div>
    <div class="meta">${when(a.created_at)}${a.by_name ? ' · ' + esc(a.by_name) : ''}${a.due_at ? ' · ' + (a.type === 'meeting' ? 'at ' : 'due ') + when(a.due_at) : ''}</div>
    ${a.detail && a.status !== 'sent' ? `<div class="why ${a.status === 'not_sent' ? '' : 'muted'}" style="${a.status === 'not_sent' ? 'color:var(--gold)' : ''}">${esc(a.detail)}</div>` : ''}
    ${a.body ? `<div class="body">${esc(a.body)}</div>` : ''}
    ${a.type === 'meeting' ? `<div class="row2" style="display:flex;gap:6px;margin-top:8px;flex-wrap:wrap">${a.meet_link ? `<a class="btn sm" href="${esc(a.meet_link)}" target="_blank" rel="noopener">Join Google Meet</a>` : ''}${a.status === 'scheduled' ? `<button class="btn sm primary" data-notes="${a.id}">Add meeting notes</button>` : ''}</div>` : ''}
  </div></div>`;
}
function bindTimeline(rerender, convert) {
  $$('[data-task]').forEach(b => b.onclick = async () => { await api('PATCH', '/api/activities/' + b.dataset.task, { status: b.dataset.st === 'done' ? 'open' : 'done' }); rerender(); });
  $$('[data-notes]').forEach(b => b.onclick = () => modal({
    title: 'Meeting notes', ok: S.me.status.ai ? 'Summarise with AI' : 'Save notes',
    body: `<p class="small muted" style="margin-bottom:8px">Paste the transcript (from Google Meet or a recorder) or your rough notes. ${S.me.status.ai ? 'Claude writes a summary, action items (as tasks) and the mood.' : 'Claude is not connected, so notes are saved as they are.'}</p><textarea class="input" name="transcript" rows="10"></textarea>`,
    onOk: async el => {
      const res = await api('POST', `/api/activities/${b.dataset.notes}/notes`, read(el));
      toast(res.ai ? `Notes saved · ${res.action_items.length} tasks created` : 'Notes saved', 'ok');
      await rerender();
      if (res.interested && convert) modal({ title: 'They sound interested', body: '<p>Convert this lead into an account, contact and opportunity now?</p>', ok: 'Convert now', onOk: async () => convert() });
    }
  }));
}

/* activities */
async function activitiesPage(params) {
  const tab = params.get('tab') || 'open';
  const q = { open: 'type=task&status=open', done: 'type=task&status=done', meetings: 'type=meeting', emails: 'type=email' }[tab];
  const rows = await api('GET', '/api/activities/list?' + q);
  view.innerHTML = `<div class="card">${pageHead('activity', 'var(--o-act)', 'Activities', { open: 'Open tasks', done: 'Completed tasks', meetings: 'Meetings', emails: 'Emails' }[tab])}
    <div class="toolbar"><span class="seg">${[['open', 'Open tasks'], ['done', 'Done'], ['meetings', 'Meetings'], ['emails', 'Emails']].map(([k, t]) => `<button class="${k === tab ? 'on' : ''}" onclick="location.hash='#/activities?tab=${k}'">${t}</button>`).join('')}</span><span class="small muted">${rows.length} items</span></div>
    ${rows.length ? `<div class="tbl-wrap"><table class="tbl cardify"><thead><tr>${tab.includes('open') || tab === 'done' ? '<th></th>' : ''}<th>Subject</th><th>Related to</th><th>${tab === 'emails' ? 'Sent' : 'Due / when'}</th><th>Status</th></tr></thead><tbody>
    ${rows.map(a => `<tr data-href="#/r/${TYPE2OBJ[a.related_type]}/${a.related_id}">${tab.includes('open') || tab === 'done' ? `<td data-l=""><button class="chk ${a.status === 'done' ? 'on' : ''}" data-task="${a.id}" data-st="${a.status}">${a.status === 'done' ? '✓' : ''}</button></td>` : ''}
      <td class="name"><b>${esc(a.subject)}</b>${a.by_ai ? ' <span class="ai-tag">AUTO</span>' : ''}</td><td data-l="Related to"><a href="#/r/${TYPE2OBJ[a.related_type]}/${a.related_id}">${esc(a.related_name)}</a></td>
      <td data-l="When">${when(a.due_at || a.created_at)}</td><td data-l="Status">${a.status === 'not_sent' ? '<span class="chip gold">Not sent</span>' : statusChip(a.status === 'open' && a.due_at && a.due_at < localNow() ? 'Overdue' : a.status)}${a.meet_link ? ` <a href="${esc(a.meet_link)}" target="_blank" rel="noopener">Meet</a>` : ''}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">Nothing here.</div>'}</div>`;
  $$('[data-task]').forEach(b => b.onclick = async e => { e.stopPropagation(); await api('PATCH', '/api/activities/' + b.dataset.task, { status: b.dataset.st === 'done' ? 'open' : 'done' }); toast('Updated', 'ok'); activitiesPage(params); });
  $$('tr[data-href]').forEach(tr => tr.onclick = e => { if (!e.target.closest('a,button')) location.hash = tr.dataset.href; });
}

/* reports */
async function reportsPage(params) {
  const now = new Date(), cur = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1;
  const fy = Number(params.get('fy')) || cur;
  const d = await api('GET', '/api/reports/fy?fy=' + fy);
  const mx = Math.max(1, ...d.months, ...d.costs);
  const M = ['Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar'];
  const sTotal = Object.values(d.sentiment).reduce((a, b) => a + b, 0) || 0;
  const pct = k => sTotal ? Math.round(100 * (d.sentiment[k] || 0) / sTotal) : 0;
  const pos = pct('positive'), neu = pct('neutral');
  const rmax = Math.max(1, ...d.reasons.map(x => x[1]));
  const smax = Math.max(1, ...d.sources.map(x => x.n));
  view.innerHTML = `<div class="card" style="margin-bottom:16px">${pageHead('report', 'var(--o-rep)', 'Report', `Financial year ${d.label.slice(3)}`, `<select class="sel" id="fy">${[cur, cur - 1, cur - 2].map(y => `<option value="${y}" ${y === fy ? 'selected' : ''}>FY ${y}-${String(y + 1).slice(2)}</option>`).join('')}</select><button class="btn" onclick="print()">${ico('print')} Print / PDF</button>`)}</div>
  <div class="kpis">
    <div class="card kpi"><small>Revenue (won)</small><b class="num">${short(d.revenue)}</b><span class="s">${d.won} deals won</span></div>
    <div class="card kpi"><small>Expenses</small><b class="num">${short(d.cost)}</b><span class="s">from the expenses list</span></div>
    <div class="card kpi"><small>${d.profit >= 0 ? 'Profit' : 'Loss'}</small><b class="num" style="color:${d.profit >= 0 ? 'var(--green)' : 'var(--red)'}">${short(Math.abs(d.profit))}</b><span class="s">${d.revenue ? Math.round(100 * d.profit / d.revenue) + '% margin' : '—'}</span></div>
    <div class="card kpi"><small>Win rate</small><b class="num">${d.win_rate}%</b><span class="s">${d.lost} lost · ${short(d.lost_amount)} value</span></div>
  </div>
  <div class="g2"><div class="card"><div class="card-h"><h3>Revenue vs expenses by month</h3><div class="legend"><span><i style="background:var(--blue)"></i>Revenue</span><span><i style="background:#F2A516"></i>Expenses</span></div></div><div class="card-b"><div class="bars">
    ${M.map((m, i) => `<div class="b" title="${m}: revenue ${inr(d.months[i])}, expenses ${inr(d.costs[i])}"><div class="pair"><i style="height:${d.months[i] / mx * 100}%;background:var(--blue)"></i><i style="height:${d.costs[i] / mx * 100}%;background:#F2A516"></i></div><span class="lb">${m}</span></div>`).join('')}</div></div></div>
    <div class="card"><div class="card-h"><h3>Why deals were lost</h3></div><div class="card-b">${d.reasons.length ? d.reasons.map(([k, n]) => `<div class="hbar"><span>${esc(k)}</span><span class="tr"><i style="width:${n / rmax * 100}%;background:var(--red)"></i></span><span class="num right">${n}</span></div>`).join('') : '<div class="empty">No lost deals this year.</div>'}</div></div></div>
  <div class="g2e" style="margin-top:16px">
    <div class="card"><div class="card-h"><h3>Customer feedback</h3><span class="small muted">mood of calls, notes and meetings</span></div><div class="card-b" style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">
      <div class="donut" style="background:${sTotal ? `conic-gradient(var(--green) 0 ${pos}%,#C9D1DD ${pos}% ${pos + neu}%,var(--red) ${pos + neu}% 100%)` : 'var(--line-2)'}"><div><span><b>${sTotal ? pos + '%' : '—'}</b>positive</span></div></div>
      <div style="flex:1;min-width:180px">${['positive', 'neutral', 'negative'].map(k => `<div class="hbar"><span style="text-transform:capitalize">${k}</span><span class="tr"><i style="width:${pct(k)}%;background:${{ positive: 'var(--green)', neutral: '#C9D1DD', negative: 'var(--red)' }[k]}"></i></span><span class="num right">${d.sentiment[k] || 0}</span></div>`).join('')}</div></div>
      ${d.negative.length ? `<div class="card-h"><h3>Negative feedback</h3></div>${d.negative.map(n => `<div class="li"><div class="grow"><b>${esc(n.body || n.subject)}</b><span><a href="#/r/${TYPE2OBJ[n.related_type]}/${n.related_id}">${esc(n.related_name)}</a> · ${when(n.created_at)}</span></div></div>`).join('')}` : ''}</div>
    <div class="stack"><div class="card"><div class="card-h"><h3>Leads by source</h3></div><div class="card-b">${d.sources.length ? d.sources.map(s => `<div class="hbar"><span>${esc(s.source)}</span><span class="tr"><i style="width:${s.n / smax * 100}%;background:var(--o-lead)"></i></span><span class="num right">${s.n} · ${s.converted || 0} conv.</span></div>`).join('') : '<div class="empty">No leads this year.</div>'}</div></div>
    <div class="card"><div class="card-h"><h3>Open pipeline</h3></div><div class="card-b">${d.pipeline.length ? d.pipeline.map(p => `<div class="hbar"><span>${esc(p.stage)}</span><span class="tr"><i style="width:${Math.min(100, p.amount / Math.max(...d.pipeline.map(x => x.amount), 1) * 100)}%;background:var(--o-opp)"></i></span><span class="num right">${short(p.amount)}</span></div>`).join('') : '<div class="empty">No open deals.</div>'}</div></div></div></div>
  <div class="card" style="margin-top:16px"><div class="card-h"><h3>Expenses (${d.expenses.length})</h3></div>
    <div class="toolbar no-print"><input class="input" type="date" id="exD" value="${localNow().slice(0, 10)}"><select class="sel" id="exC">${['Materials', 'Salaries', 'Marketing', 'Rent', 'Software', 'Travel', 'Other'].map(x => `<option>${x}</option>`).join('')}</select><input class="input" id="exA" type="number" placeholder="Amount ₹" style="width:130px"><input class="input" id="exN" placeholder="Note" style="flex:1;min-width:120px"><button class="btn primary" id="exAdd">Add expense</button></div>
    ${d.expenses.length ? `<div class="tbl-wrap"><table class="tbl cardify"><thead><tr><th>Date</th><th>Category</th><th>Note</th><th class="right">Amount</th><th></th></tr></thead><tbody>${d.expenses.map(e => `<tr style="cursor:default"><td data-l="Date">${when(e.date)}</td><td data-l="Category">${esc(e.category)}</td><td data-l="Note">${esc(e.note)}</td><td data-l="Amount" class="right num">${inr(e.amount)}</td><td data-l=""><button class="btn sm danger no-print" data-exdel="${e.id}">Remove</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">No expenses this year.</div>'}</div>`;
  $('#fy').onchange = e => location.hash = '#/reports?fy=' + e.target.value;
  $('#exAdd').onclick = async () => { try { await api('POST', '/api/expenses/add', { date: $('#exD').value, category: $('#exC').value, amount: $('#exA').value, note: $('#exN').value }); toast('Expense added', 'ok'); reportsPage(params); } catch (e) { toast(e.message, 'bad'); } };
  $$('[data-exdel]').forEach(b => b.onclick = async () => { await api('DELETE', '/api/expenses/' + b.dataset.exdel); toast('Removed'); reportsPage(params); });
}

/* setup (admin) */
async function setupPage(sec) {
  if (S.me.user.role !== 'admin') { view.innerHTML = '<div class="card empty">Only admins can open Setup.</div>'; return; }
  sec ||= 'users';
  const secs = [['users', 'Users'], ['connections', 'Connections'], ['automation', 'Automation'], ['company', 'Company'], ['data', 'Sample data'], ['audit', 'Activity log']];
  view.innerHTML = `<div class="card" style="margin-bottom:16px">${pageHead('setup', 'var(--o-setup)', 'Setup', secs.find(s => s[0] === sec)[1])}</div>
    <div class="setup"><div class="card snav">${secs.map(([k, t]) => `<button class="${k === sec ? 'on' : ''}" onclick="location.hash='#/setup/${k}'">${t}</button>`).join('')}</div><div id="sbody"></div></div>`;
  const B = $('#sbody'), st = S.me.status;
  if (sec === 'users') {
    const users = await api('GET', '/api/admin/users');
    B.innerHTML = `<div class="card"><div class="card-h"><h3>Invite a person</h3><span class="small muted">They join with their Google account — no password to share.</span></div>
      <div class="toolbar"><input class="input" id="iN" placeholder="Full name"><input class="input" id="iE" type="email" placeholder="Their Gmail / work email" style="flex:1;min-width:200px"><select class="sel" id="iR"><option value="user">User</option><option value="admin">Admin</option></select><button class="btn primary" id="iGo">Invite</button></div></div>
      <div class="card" style="margin-top:16px"><div class="card-h"><h3>People (${users.length})</h3></div><div class="tbl-wrap"><table class="tbl cardify"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Gmail</th><th>Last sign-in</th><th></th></tr></thead><tbody>
      ${users.map(u => `<tr style="cursor:default"><td class="name"><b>${esc(u.name)}</b></td><td data-l="Email">${esc(u.email)}</td>
        <td data-l="Role"><select class="sel" data-role="${u.id}" ${u.id === S.me.user.id ? 'disabled' : ''}><option value="user" ${u.role === 'user' ? 'selected' : ''}>User</option><option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option></select></td>
        <td data-l="Status"><span class="chip ${{ active: 'green', invited: 'gold', disabled: 'red' }[u.status]}">${u.status}</span></td><td data-l="Gmail">${u.gmail ? esc(u.gmail) : '<span class="faint">not connected</span>'}</td><td data-l="Last sign-in">${when(u.last_login) || '—'}</td>
        <td data-l="">${u.invite_link ? `<button class="btn sm" data-copy="${esc(u.invite_link)}">Copy invite link</button>` : ''}${u.id !== S.me.user.id ? (u.status === 'disabled' ? `<button class="btn sm" data-st="${u.id}" data-v="active">Enable</button>` : `<button class="btn sm danger" data-st="${u.id}" data-v="disabled">Disable</button>`) : ''}</td></tr>`).join('')}</tbody></table></div></div>`;
    $('#iGo').onclick = async () => {
      try {
        const r = await api('POST', '/api/admin/users', { name: $('#iN').value, email: $('#iE').value, role: $('#iR').value });
        modal({ title: 'Invite created', cancel: 'Close', body: `<p>${r.emailed ? '✅ Invite email sent.' : '⚠️ ' + esc(r.detail) + '<br>Send them this link yourself (WhatsApp or email):'}</p><div class="f" style="margin-top:10px"><input class="input" value="${esc(r.invite_link)}" readonly style="width:100%" onclick="this.select()"></div><button class="btn" style="margin-top:10px" onclick="navigator.clipboard.writeText('${esc(r.invite_link)}');this.textContent='Copied'">Copy link</button>` });
        setupPage('users');
      } catch (e) { toast(e.message, 'bad'); }
    };
    $$('[data-copy]').forEach(b => b.onclick = () => { navigator.clipboard.writeText(b.dataset.copy); toast('Invite link copied', 'ok'); });
    $$('[data-role]').forEach(s => s.onchange = async () => { try { await api('PATCH', '/api/admin/users/' + s.dataset.role, { role: s.value }); toast('Role changed', 'ok'); } catch (e) { toast(e.message, 'bad'); } });
    $$('[data-st]').forEach(b => b.onclick = async () => { try { await api('PATCH', '/api/admin/users/' + b.dataset.st, { status: b.dataset.v }); toast('Updated', 'ok'); setupPage('users'); } catch (e) { toast(e.message, 'bad'); } });
  }
  if (sec === 'connections') {
    const pill = ok => `<span class="chip ${ok ? 'green' : 'gold'}">${ok ? 'Connected' : 'Not set up'}</span>`;
    const base = location.origin;
    B.innerHTML = `<div class="card">
      <div class="conn"><span class="oicon" style="background:#fff;border:1px solid var(--line)"><img src="/static/img/logo.svg" width="18" alt=""></span><div class="grow"><b>Keys are never typed in the browser.</b><div class="small muted">On the computer or server running ${esc(S.me.app)}, run <code>./set-keys.sh</code>, paste each key when asked (hidden), then restart with <code>./start.sh</code>.</div></div></div>
      <div class="conn"><span class="oicon" style="background:#4285F4">G</span><div class="grow"><b>Google sign-in (single sign-on)</b> ${pill(st.google)}<div class="small muted">Lets your team sign in with Google and connect Gmail.</div>
        <ol><li>Open <a href="https://console.cloud.google.com" target="_blank" rel="noopener">console.cloud.google.com</a> → create a project.</li><li>APIs &amp; Services → Library → enable <b>Gmail API</b> and <b>Google Calendar API</b>.</li><li>OAuth consent screen → External → add app name, your email; add your team as <b>test users</b>.</li><li>Credentials → Create credentials → OAuth client ID → Web application.</li><li>Authorised redirect URI: <code>${esc(base)}/auth/google/callback</code></li><li>Copy the Client ID and Client secret → <code>./set-keys.sh</code>.</li></ol></div></div>
      <div class="conn"><span class="oicon" style="background:#EA4335">${ico('email')}</span><div class="grow"><b>My Gmail &amp; Calendar</b> ${pill(!!S.me.gmail)}<div class="small muted">${S.me.gmail ? 'Sending as ' + esc(S.me.gmail) : 'Each person connects their own Gmail from the top-right menu.'}</div></div>${st.google && !S.me.gmail ? '<a class="btn primary" href="/auth/google/start?mode=connect">Connect</a>' : ''}</div>
      <div class="conn"><span class="oicon" style="background:#D97757">AI</span><div class="grow"><b>Claude AI</b> ${pill(st.ai)}<div class="small muted">Model: <code>${esc(st.ai_model)}</code>. Writes emails, scores leads, summarises meetings, answers questions. Get a key at <a href="https://console.anthropic.com" target="_blank" rel="noopener">console.anthropic.com</a> → API keys → <code>./set-keys.sh</code>.</div></div></div>
      <div class="conn"><span class="oicon" style="background:#1E9E57">${ico('whatsapp')}</span><div class="grow"><b>WhatsApp Business</b> ${pill(st.whatsapp)}<ol><li><a href="https://developers.facebook.com/apps" target="_blank" rel="noopener">developers.facebook.com/apps</a> → Create app → Business → add WhatsApp.</li><li>Copy the <b>Phone number ID</b> and a <b>permanent access token</b> (System user).</li><li>Paste both with <code>./set-keys.sh</code>.</li><li>First messages to new people must use an approved template (Meta rule).</li></ol></div></div>
      <div class="conn"><span class="oicon" style="background:#2A86C4">${ico('telegram')}</span><div class="grow"><b>Telegram</b> ${pill(st.telegram)}<ol><li>In Telegram, message <b>@BotFather</b> → <code>/newbot</code> → copy the token.</li><li>Paste it with <code>./set-keys.sh</code>.</li><li>Customer sends any message to your bot; their chat ID goes on their record.</li></ol><div class="small muted">Receiving replies automatically needs the app on a public web address (after go-live).</div></div></div>
    </div>`;
  }
  if (sec === 'automation') {
    const s = await api('GET', '/api/admin/settings');
    const sw = (k, t, d) => `<div class="conn"><div class="grow"><b>${t}</b><div class="small muted">${d}</div></div><button class="switch ${s[k] === '1' ? 'on' : ''}" data-sw="${k}" aria-label="${t}"></button></div>`;
    B.innerHTML = `<div class="card">${sw('auto_welcome', 'Welcome email for every new lead', 'Sent within seconds from the owner’s Gmail, written by Claude. A follow-up task is created too.')}
      ${sw('auto_followup', 'Follow up until they reply', 'Checks Gmail for a reply first. Stops as soon as they reply or the lead is converted.')}
      <div class="conn"><div class="grow"><b>Days between follow-ups</b></div><input class="input" type="number" min="0" id="fd" value="${esc(s.followup_days)}" style="width:90px"></div>
      <div class="conn"><div class="grow"><b>Maximum follow-ups</b></div><input class="input" type="number" min="0" max="10" id="fm" value="${esc(s.max_followups)}" style="width:90px"></div>
      <div class="conn"><div class="grow"><b>Run follow-ups now</b><div class="small muted">Normally runs by itself every 15 minutes.</div><div id="runOut" class="small"></div></div><button class="btn" id="runNow">Run now</button><button class="btn primary" id="saveAuto">Save</button></div></div>`;
    $$('[data-sw]').forEach(b => b.onclick = () => b.classList.toggle('on'));
    $('#saveAuto').onclick = async () => { await api('PUT', '/api/admin/settings', { auto_welcome: $('[data-sw=auto_welcome]').classList.contains('on') ? '1' : '0', auto_followup: $('[data-sw=auto_followup]').classList.contains('on') ? '1' : '0', followup_days: $('#fd').value, max_followups: $('#fm').value }); toast('Automation saved', 'ok'); };
    $('#runNow').onclick = async () => { const r = await api('POST', '/api/admin/followups/run'); $('#runOut').textContent = `Checked ${r.checked} leads · ${r.sent} sent · ${r.not_sent} not sent (no Gmail) · ${r.replies} replied`; };
  }
  if (sec === 'company') {
    B.innerHTML = `<div class="card"><div class="card-b"><div class="f"><label>Company name (shown in emails)</label><input class="input" id="cn" value="${esc(S.me.company.name)}" style="width:100%;max-width:420px"></div><button class="btn primary" style="margin-top:12px" id="cs">Save</button></div></div>`;
    $('#cs').onclick = async () => { await api('PUT', '/api/admin/settings', { company_name: $('#cn').value }); await loadMe(); toast('Saved', 'ok'); };
  }
  if (sec === 'data') {
    B.innerHTML = `<div class="card"><div class="conn"><div class="grow"><b>Sample data</b><div class="small muted">Adds 8 accounts, contacts, 30 opportunities, leads, feedback and expenses so you can try everything. Sample rows are marked and can be removed in one click. Remove it before real customers start.</div></div><button class="btn" id="dl">Load sample data</button><button class="btn danger" id="dc">Remove sample data</button></div></div>`;
    $('#dl').onclick = async () => { await api('POST', '/api/admin/demo'); toast('Sample data added', 'ok'); };
    $('#dc').onclick = () => modal({ title: 'Remove sample data?', body: '<p>Only rows marked as sample are removed. Your real records stay.</p>', ok: 'Remove', onOk: async () => { await api('DELETE', '/api/admin/demo'); toast('Sample data removed'); } });
  }
  if (sec === 'audit') {
    const rows = await api('GET', '/api/admin/audit');
    B.innerHTML = `<div class="card">${rows.length ? `<div class="tbl-wrap"><table class="tbl cardify"><thead><tr><th>When</th><th>Who</th><th>Action</th><th>Detail</th></tr></thead><tbody>${rows.map(a => `<tr style="cursor:default"><td data-l="When">${when(a.created_at)}</td><td data-l="Who">${esc(a.by_name || 'System')}</td><td class="name">${esc(a.action)}</td><td data-l="Detail">${esc(a.detail)}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">No activity yet.</div>'}</div>`;
  }
}

/* ---------- router ---------- */
async function render() {
  const [path, qs] = (location.hash.slice(2) || 'home').split('?');
  const params = new URLSearchParams(qs || '');
  const parts = path.split('/');
  $$('.scrim').forEach(s => s.remove());
  const top = parts[0] === 'r' ? parts[1] : parts[0];
  $$('#nav a').forEach(a => a.classList.toggle('on', a.dataset.r === top));
  if (params.get('connected')) { toast('Gmail connected', 'ok'); history.replaceState(null, '', '#/home'); await loadMe(); }
  view.innerHTML = '<div class="empty"><span class="spin"></span></div>';
  try {
    if (parts[0] === 'r' && OBJ[parts[1]]) await recordPage(parts[1], Number(parts[2]));
    else if (OBJ[parts[0]]) await listPage(parts[0], params);
    else if (parts[0] === 'activities') await activitiesPage(params);
    else if (parts[0] === 'reports') await reportsPage(params);
    else if (parts[0] === 'setup') await setupPage(parts[1]);
    else await home();
  } catch (e) { view.innerHTML = `<div class="card empty">${esc(e.message)} · <a href="#/home">Go home</a></div>`; }
  window.scrollTo(0, 0);
}
async function loadMe() {
  S.me = await api('GET', '/api/me'); S.users = S.me.users;
  document.title = S.me.app; $('#appName').textContent = S.me.app;
  $('#meBtn').textContent = initials(S.me.user.name);
  $('#setupTab').hidden = S.me.user.role !== 'admin';
}
addEventListener('hashchange', render);
loadMe().then(render);
