(() => {
  if (window.claude) return;

  const CFG = window.YEP_CONFIG || {};
  const TOPIC = 'yep:party';
  const CONSENT_VERSION = '2026-12';
  const CONSENT_KEY = 'yep-consent-pending';
  const PRESENCE_LIMIT = 4096;
  const WRITE_GAP_MS = 500;
  const SIGN_SECONDS = 6 * 3600;
  const BLANK = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
  const EXT = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp', 'video/mp4': 'mp4', 'video/webm': 'webm', 'application/pdf': 'pdf' };
  const here = location.origin + location.pathname;
  const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
  const randomId = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (b) => 'abcdefghijklmnopqrstuvwxyz0123456789'[b % 36]).join('');
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const denied = (error) => ({
    code: error && (error.code === '42501' || error.status === 401 || error.status === 403) ? 'permission_denied' : 'unavailable',
    message: (error && error.message) || 'Request failed',
  });

  window.YEP_ACCOUNT = CFG.accountLabel || 'Google account';

  const configured = /^https?:\/\//.test(CFG.url || '') && CFG.anonKey && !/YOUR-/.test(CFG.url + CFG.anonKey);
  const sb = configured && window.supabase
    ? window.supabase.createClient(CFG.url, CFG.anonKey, { auth: { flowType: 'pkce', detectSessionInUrl: true, persistSession: true, autoRefreshToken: true } })
    : null;

  let session = null;
  const ready = new Promise((resolve) => { gate(resolve); });

  async function gate(resolve) {
    const ui = mountGate();
    if (!sb) return ui.show('setup');
    const params = new URLSearchParams(location.search + '&' + location.hash.slice(1));
    const urlError = params.get('error_description');
    const { data } = await sb.auth.getSession();
    if (params.has('code') || urlError || location.hash.includes('access_token')) history.replaceState(null, '', location.pathname);
    session = data.session;
    sb.auth.onAuthStateChange((_event, next) => { session = next; });
    if (!session) return ui.show('signin', urlError);

    const enter = () => { localStorage.removeItem(CONSENT_KEY); ui.remove(); resolve(session); };
    ui.onConsent = async () => { if (await saveConsent(ui)) enter(); };
    const { data: rows, error } = await sb.from('consents').select('version').eq('user_id', session.user.id);
    if (error) return ui.show('error', error.message);
    if (rows.length) return enter();
    if (localStorage.getItem(CONSENT_KEY) !== CONSENT_VERSION) return ui.show('consent');
    ui.onConsent();
  }

  async function saveConsent(ui) {
    const { error } = await sb.from('consents').insert({ user_id: session.user.id, version: CONSENT_VERSION });
    if (error && error.code !== '23505') { ui.show('error', error.message); return false; }
    return true;
  }

  function mountGate() {
    const wrap = document.createElement('div');
    wrap.id = 'yepgate';
    wrap.setAttribute('role', 'dialog');
    wrap.setAttribute('aria-modal', 'true');
    wrap.setAttribute('aria-labelledby', 'yg-title');
    wrap.innerHTML = `<style>
#yepgate{position:fixed;inset:0;z-index:1000;display:grid;place-items:center;padding:20px;overflow:auto;background:radial-gradient(circle at 30% 10%,#c8102e,#2a0a10 70%);font-family:'Nunito Sans',system-ui,sans-serif;color:#2a0a10}
#yepgate .yg{background:#fff;border-radius:22px;max-width:520px;width:100%;padding:28px;box-shadow:0 20px 60px #0006}
#yepgate h1{font-family:Fredoka,system-ui,sans-serif;font-size:34px;margin:0 0 4px;color:#c8102e}
#yepgate p,#yepgate li{line-height:1.5;margin:0 0 10px}
#yepgate .note{max-height:38vh;overflow:auto;border:1px solid #ead7da;border-radius:14px;padding:14px 16px;margin:14px 0;font-size:14px;background:#fff8f6}
#yepgate .note h2{font-size:15px;margin:10px 0 4px}#yepgate .note h2:first-child{margin-top:0}
#yepgate ul{margin:0 0 8px;padding-left:20px}
#yepgate label.agree{display:flex;gap:10px;align-items:flex-start;font-weight:700;margin:12px 0}
#yepgate input[type=checkbox]{width:20px;height:20px;margin-top:2px;flex:none}
#yepgate button{font:inherit;font-weight:800;border:0;border-radius:14px;padding:14px 18px;width:100%;cursor:pointer;background:#c8102e;color:#fff;margin-top:6px}
#yepgate button.alt{background:#f3e7e9;color:#2a0a10}
#yepgate button:disabled{opacity:.45;cursor:not-allowed}
#yepgate input[type=email],#yepgate input[type=text]{font:inherit;width:100%;box-sizing:border-box;padding:12px 14px;border:2px solid #ead7da;border-radius:12px;margin-top:6px}
#yepgate .err{color:#a1001b;font-weight:700}
#yepgate .small{font-size:13px;color:#6b4b50}
</style><div class="yg"><h1 id="yg-title">YEP!</h1><div id="yg-body" aria-live="polite"><p>Loading…</p></div></div>`;
    document.body.append(wrap);
    const body = wrap.querySelector('#yg-body');
    const contact = esc(CFG.privacyContact || 'the party organizer');
    const days = Number(CFG.retentionDays) || 30;
    const notice = `<div class="note" tabindex="0" aria-label="Privacy notice">
<h2>Privacy notice</h2>
<p>YEP! is a private online party room. This notice follows the Philippine Data Privacy Act of 2012 (RA 10173).</p>
<h2>What we collect</h2><ul>
<li>From your Google account: your name and email address, used only to confirm who you are.</li>
<li>What you add during the party: your display name, photos and files, captions, wishlist, chat messages, kind words, votes and game answers.</li>
<li>Any contact number or email you type into your profile stays on your own device and is not shared.</li></ul>
<h2>Why and who sees it</h2>
<p>Only to run the party. Other signed-in guests see your display name and what you share in the room. Your email is never shown to other guests. Data is stored with Supabase (servers in Japan), and sign-in is handled by Google. Nothing is sold or used for advertising.</p>
<h2>How long</h2>
<p>Party data is deleted within ${days} days after the party.</p>
<h2>Your rights</h2>
<p>You can ask to see, correct or delete your data, or withdraw your consent, by contacting ${contact}. You may also file a complaint with the National Privacy Commission.</p></div>`;
    const consentBox = `<label class="agree"><input type="checkbox" id="yg-ok"> I have read the privacy notice and I agree to YEP! using my information as described.</label>`;
    const api = { onConsent: null, remove: () => wrap.remove() };
    const bindAgree = (btnIds) => {
      const ok = body.querySelector('#yg-ok');
      const sync = () => btnIds.forEach((id) => { const b = body.querySelector(id); if (b) b.disabled = !ok.checked; });
      ok.addEventListener('change', sync);
      sync();
    };
    api.show = (state, msg) => {
      if (state === 'setup') {
        body.innerHTML = '<p class="err">This party site is not set up yet.</p><p class="small">The organizer needs to add the Supabase settings to config.js.</p>';
        return;
      }
      if (state === 'error') {
        body.innerHTML = `<p class="err">Something went wrong: ${esc(msg)}</p><button type="button" id="yg-retry">Try again</button>`;
        body.querySelector('#yg-retry').onclick = () => location.reload();
        return;
      }
      if (state === 'consent') {
        body.innerHTML = `<p>You are signed in as <b>${esc(session.user.email)}</b>. Please read and accept the privacy notice to join the party.</p>${notice}${consentBox}<button type="button" id="yg-accept">Agree and continue</button><button type="button" class="alt" id="yg-out">Use a different account</button>`;
        bindAgree(['#yg-accept']);
        body.querySelector('#yg-accept').onclick = () => api.onConsent && api.onConsent();
        body.querySelector('#yg-out').onclick = async () => { await sb.auth.signOut(); location.reload(); };
        return;
      }
      const testForm = CFG.testLogin ? `<p class="small" style="margin-top:14px">Test project only: sign in with a test account.</p>
<form id="yg-tf"><input type="email" id="yg-email" autocomplete="username" placeholder="test@example.com" aria-label="Test email" required><input type="text" id="yg-pass" autocomplete="current-password" placeholder="Test password" aria-label="Test password" required><button type="submit" id="yg-test">Sign in with test account</button></form>` : '';
      body.innerHTML = `<p>Welcome to the party! Sign in so everyone knows it's really you.</p>${msg ? `<p class="err">${esc(msg)}</p>` : ''}${notice}${consentBox}<button type="button" id="yg-google">Continue with Google</button>${testForm}<p class="small" id="yg-msg" role="status"></p>`;
      bindAgree(['#yg-google', '#yg-test']);
      const say = (t) => { body.querySelector('#yg-msg').textContent = t; };
      body.querySelector('#yg-google').onclick = async () => {
        localStorage.setItem(CONSENT_KEY, CONSENT_VERSION);
        const { error } = await sb.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: here } });
        if (error) say('Could not start Google sign-in: ' + error.message);
      };
      if (!CFG.testLogin) return;
      body.querySelector('#yg-tf').onsubmit = async (e) => {
        e.preventDefault();
        const email = body.querySelector('#yg-email').value.trim();
        const password = body.querySelector('#yg-pass').value;
        localStorage.setItem(CONSENT_KEY, CONSENT_VERSION);
        let { error } = await sb.auth.signInWithPassword({ email, password });
        if (error) ({ error } = await sb.auth.signUp({ email, password }));
        if (error) return say('Test sign-in failed: ' + error.message);
        location.reload();
      };
    };
    return api;
  }

  const uid = () => session && session.user.id;

  const user = {
    id: async () => (await ready).user.id,
    me: async () => {
      const u = (await ready).user;
      const m = u.user_metadata || {};
      return { id: u.id, name: String(m.full_name || m.name || '').trim(), email: u.email || null };
    },
    canEdit: async () => {
      await ready;
      const { data, error } = await sb.rpc('is_host');
      if (error) throw denied(error);
      return !!data;
    },
  };
  user.isOwner = user.canEdit;

  const docs = new Map();
  const docSubs = new Set();
  const docSnap = (path) => ({ exists: docs.has(path), data: () => clone(docs.has(path) ? docs.get(path).data : undefined), id: path.split('/').pop(), metadata: { fromCache: false } });
  const putDoc = (path, data, t) => {
    const cur = docs.get(path);
    if (cur && cur.t > t) return false;
    docs.set(path, { data, t });
    return true;
  };
  const fireDocs = (path) => docSubs.forEach((s) => { if (!path || s.match(path)) s.run(); });
  let docsLoaded = null;
  async function loadDocs() {
    const { data, error } = await sb.from('docs').select('path,data,updated_at');
    if (error) throw denied(error);
    for (const r of data) putDoc(r.path, r.data, Date.parse(r.updated_at));
  }
  const docsReady = () => docsLoaded || (docsLoaded = ready.then(connect).then(loadDocs));
  const subscribe = (match, run, onErr) => {
    const s = { match, run: () => { try { run(); } catch (e) { console.error(e); } } };
    docSubs.add(s);
    docsReady().then(s.run, (e) => onErr && onErr(e));
    return () => docSubs.delete(s);
  };

  const db = {
    doc(path) {
      return {
        async set(value) {
          await docsReady();
          const data = clone(value);
          const { error } = await sb.from('docs').upsert({ path, data }, { onConflict: 'path' });
          if (error) throw denied(error);
          putDoc(path, data, Date.now());
          fireDocs(path);
        },
        get: async () => { await docsReady(); return docSnap(path); },
        onSnapshot: (fn, onErr) => subscribe((p) => p === path, () => fn(docSnap(path)), onErr),
      };
    },
    collection(col) {
      const inCol = (p) => p.startsWith(col + '/') && p.split('/').length === 2;
      return {
        onSnapshot: (fn, onErr) => subscribe(inCol, () => fn({ docs: [...docs.keys()].filter(inCol).map(docSnap) }), onErr),
      };
    },
  };

  const urls = new Map();
  const pathOf = (id) => {
    const m = /^([0-9a-f-]{36})_([a-z0-9]{8,20})_([a-z0-9]{2,4})$/.exec(id || '');
    return m ? `${m[1]}/${m[2]}.${m[3]}` : null;
  };
  let signQueue = new Set();
  let signRun = null;
  function sign(ids) {
    const fresh = Date.now() + 15 * 60000;
    ids.filter((id) => pathOf(id) && !(urls.get(id) && urls.get(id).exp > fresh)).forEach((id) => signQueue.add(id));
    if (!signQueue.size) return Promise.resolve();
    return signRun || (signRun = new Promise((r) => setTimeout(r, 30)).then(async () => {
      const batch = [...signQueue];
      signQueue = new Set();
      const { data, error } = await sb.storage.from('photos').createSignedUrls(batch.map(pathOf), SIGN_SECONDS);
      if (!error) data.forEach((d, i) => { if (d.signedUrl) urls.set(batch[i], { url: d.signedUrl, exp: Date.now() + SIGN_SECONDS * 1000 }); });
    }).finally(() => { signRun = null; }));
  }
  window.yepPicUrl = (id) => {
    const e = urls.get(id);
    if (e && e.exp > Date.now() + 15 * 60000) return e.url;
    if (sb && session) sign([id]).then(emitSoon);
    return e ? e.url : BLANK;
  };

  const assets = {
    async upload(blob, opts) {
      await ready;
      const type = (opts && opts.type) || blob.type;
      const ext = EXT[type];
      if (!ext) throw { code: 'unsupported_type', message: 'Unsupported file type' };
      if (blob.size > 32 * 1024 * 1024) throw { code: 'too_large', message: 'File too large' };
      const key = randomId(16);
      const id = `${uid()}_${key}_${ext}`;
      const { error } = await sb.storage.from('photos').upload(pathOf(id), blob, { contentType: type, upsert: false });
      if (error) {
        const status = Number(error.statusCode || error.status);
        throw { code: status === 413 ? 'too_large' : status === 415 ? 'unsupported_type' : 'upload_failed', message: error.message };
      }
      await sign([id]);
      return { id, url: window.yepPicUrl(id), sizeBytes: blob.size, contentType: type };
    },
    async delete(id) {
      await ready;
      const path = pathOf(id);
      if (!path) return { deleted: false };
      const { error } = await sb.storage.from('photos').remove([path]);
      if (error) throw denied(error);
      urls.delete(id);
      return { deleted: true };
    },
  };

  const peerId = crypto.randomUUID();
  let mine = {};
  let mineAt = Date.now();
  const others = new Map();
  let online = new Set();
  let channel = null;
  let connected = false;
  let connecting = null;
  const peerFns = new Set();
  const connFns = new Set();

  const snapshot = () => [
    { peer: peerId, by: uid(), isMe: true, sameTab: true, kind: 'viewer', guest: false, presence: clone(mine), updatedAt: mineAt },
    ...[...online].filter((k) => k !== peerId && others.has(k)).map((k) => {
      const o = others.get(k);
      return { peer: k, by: o.by, isMe: false, sameTab: false, kind: 'viewer', guest: false, presence: clone(o.p), updatedAt: o.t };
    }),
  ];
  const picIds = (peers) => peers.flatMap((p) => ((p.presence && Array.isArray(p.presence.pics)) ? p.presence.pics : []).map((x) => x && x.id).filter(Boolean));

  let emitTimer = 0;
  function emitSoon() {
    if (emitTimer) return;
    emitTimer = setTimeout(async () => {
      emitTimer = 0;
      const peers = snapshot();
      await Promise.race([sign(picIds(peers)), new Promise((r) => setTimeout(r, 4000))]).catch(() => {});
      const latest = snapshot();
      peerFns.forEach((fn) => { try { fn({ peers: latest, joined: [], left: [], updated: [] }); } catch (e) { console.error(e); } });
    }, 0);
  }
  const setConnected = (ok) => {
    if (ok === connected) return;
    connected = ok;
    connFns.forEach((fn) => { try { fn(ok); } catch (e) { console.error(e); } });
  };

  async function fetchPeers(keys) {
    const want = keys.filter((k) => k !== peerId && !others.has(k));
    if (!want.length) return;
    const { data, error } = await sb.from('presence_state').select('peer,user_id,data,updated_at').in('peer', want);
    if (error) return;
    data.forEach((r) => {
      const t = Date.parse(r.updated_at);
      const cur = others.get(r.peer);
      if (!cur || cur.t < t) others.set(r.peer, { by: r.user_id, p: r.data, t });
    });
    emitSoon();
  }

  function connect() {
    return connecting || (connecting = ready.then(async () => {
      await sb.realtime.setAuth();
      let joinedOnce = false;
      channel = sb.channel(TOPIC, { config: { private: true, presence: { key: peerId } } });
      channel.on('presence', { event: 'sync' }, () => {
        online = new Set(Object.keys(channel.presenceState()));
        fetchPeers([...online]);
        emitSoon();
      });
      channel.on('broadcast', { event: 'pres' }, ({ payload }) => {
        if (!payload || payload.peer === peerId) return;
        const cur = others.get(payload.peer);
        if (cur && cur.t > payload.t) return;
        others.set(payload.peer, { by: payload.by, p: payload.p, t: payload.t });
        emitSoon();
      });
      channel.on('broadcast', { event: 'doc' }, ({ payload }) => {
        if (payload && putDoc(payload.path, payload.data, payload.t)) fireDocs(payload.path);
      });
      await new Promise((resolve) => {
        channel.subscribe(async (status) => {
          if (status === 'SUBSCRIBED') {
            await channel.track({ by: uid() });
            if (joinedOnce) { others.clear(); await loadDocs().catch(() => {}); fireDocs(); writePresence(); }
            joinedOnce = true;
            setConnected(true);
            resolve();
          } else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT' || status === 'CLOSED') {
            setConnected(false);
            resolve();
          }
        });
      });
    }));
  }

  let lastWrite = 0;
  let writeTimer = 0;
  function writePresence() {
    if (writeTimer) return;
    const wait = Math.max(0, lastWrite + WRITE_GAP_MS - Date.now());
    writeTimer = setTimeout(async () => {
      writeTimer = 0;
      lastWrite = Date.now();
      const { error } = await sb.from('presence_state').upsert({ peer: peerId, data: mine }, { onConflict: 'peer' });
      if (error) console.warn('YEP presence save failed', error.message);
    }, wait);
  }

  addEventListener('pagehide', () => {
    if (!session) return;
    fetch(`${CFG.url}/rest/v1/presence_state?peer=eq.${peerId}`, {
      method: 'DELETE', keepalive: true,
      headers: { apikey: CFG.anonKey, Authorization: `Bearer ${session.access_token}` },
    }).catch(() => {});
  });

  document.addEventListener('click', (e) => {
    if (!e.target.closest || !e.target.closest('#logout') || !sb) return;
    Object.keys(localStorage).filter((k) => k.startsWith('sb-')).forEach((k) => localStorage.removeItem(k));
    sb.auth.signOut({ scope: 'local' }).catch(() => {});
  }, true);

  const room = {
    presence(patch) {
      const next = { ...mine };
      for (const k in patch) { if (patch[k] === null) delete next[k]; else next[k] = patch[k]; }
      const size = new TextEncoder().encode(JSON.stringify(next)).length;
      if (size > PRESENCE_LIMIT) return Promise.reject({ code: 'invalid_argument', message: `presence over 4 KiB (${size})` });
      mine = clone(next);
      mineAt = Date.now();
      writePresence();
      emitSoon();
      return Promise.resolve();
    },
    onPeers(fn) { peerFns.add(fn); emitSoon(); return () => peerFns.delete(fn); },
    onConnection(fn) { connFns.add(fn); setTimeout(() => fn(connected), 0); return () => connFns.delete(fn); },
    peers: snapshot,
    connected: () => connected,
    emit: () => Promise.resolve(),
    on: () => () => {},
  };

  const spaces = { user, db, assets, room };
  window.claude = {
    use: async (name) => {
      if (!(name in spaces)) return null;
      await ready;
      if (name === 'room' || name === 'db') await connect();
      return spaces[name];
    },
  };
})();
