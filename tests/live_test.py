import json, os, re, subprocess, sys, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'http://localhost:8766/'
DOMAIN = 'yep.test'
R = []


def ck(name, cond, info=''):
    R.append(('PASS' if cond else 'FAIL', name))
    print(('PASS ' if cond else 'FAIL ') + name + (' : ' + str(info)[:300] if info and not cond else ''), flush=True)


def sh(cmd, stdin=None):
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True, check=True).stdout


E = dict(re.findall(r'^([A-Z_]+)=(.*)$', open(os.path.join(ROOT, '.env.test')).read(), re.M))
API = E['YEP_TEST_URL'].strip().rstrip('/')
ANON = E['YEP_TEST_ANON_KEY'].strip()
PASSWORD = 'yep-test-' + ANON[-10:]


USERS = ['jess', 'wil', 'mon', 'joe']

if '--prep' in sys.argv:
    for u in USERS:
        req = urllib.request.Request(f'{API}/auth/v1/signup', method='POST', headers={'apikey': ANON, 'Content-Type': 'application/json'},
                                     data=json.dumps({'email': f'{u}@{DOMAIN}', 'password': PASSWORD}).encode())
        try:
            print(u, urllib.request.urlopen(req).status)
        except urllib.error.HTTPError as e:
            print(u, e.code, e.read()[:120])
    sys.exit('Test accounts ready. Run tests/reset.sql in the SQL Editor, then run this script without --prep.')

RUN = os.path.join(ROOT, '.run', 'live')
sh(['rm', '-rf', RUN]); os.makedirs(RUN)
sh(['cp', '-R', os.path.join(ROOT, 'vendor'), os.path.join(ROOT, 'claude-shim.js'), RUN])
sh(['cp', os.path.join(ROOT, 'index.html'), os.path.join(RUN, 'index.html')])
open(os.path.join(RUN, 'config.js'), 'w').write('window.YEP_CONFIG=' + json.dumps({
    'url': API, 'anonKey': ANON, 'privacyContact': 'test@yep.test', 'retentionDays': 30, 'testLogin': True}) + ';')
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766', '--directory', RUN], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errs = {}

        def profile(name):
            ctx = b.new_context(viewport={'width': 1280, 'height': 900})
            pg = ctx.new_page()
            errs[name] = []
            pg.on('pageerror', lambda e, n=name: errs[n].append(str(e)))
            pg.goto(SITE)
            return ctx, pg

        def sign_in(pg, email):
            pg.wait_for_selector('#yepgate #yg-ok', timeout=15000)
            pg.check('#yg-ok')
            pg.fill('#yg-email', email)
            pg.fill('#yg-pass', PASSWORD)
            pg.click('#yg-test')
            pg.wait_for_selector('#yepgate', state='detached', timeout=20000)
            pg.wait_for_selector('#acct.ok', timeout=20000)

        def join(pg, nick, role):
            pg.fill('#nick', nick)
            pg.check('#agree')
            pg.click('#jf button[type=submit]')
            pg.wait_for_timeout(600)
            pg.click('#rHost' if role == 'host' else '#rGuest')
            pg.wait_for_timeout(600)

        W = lambda pg, ms=1200: pg.wait_for_timeout(ms)
        stage = lambda pg: pg.inner_text('#show')

        N_ctx, N = profile('signed-out')
        N.wait_for_selector('#yepgate', timeout=15000)
        ck('Signed-out visitor sees the sign-in screen', N.is_visible('#yepgate'))
        ck('Sign-in button stays off until consent is ticked', N.is_disabled('#yg-google'))
        ck('Privacy notice mentions RA 10173', 'RA 10173' in N.inner_text('#yepgate'))
        W(N, 9500)
        ck('Signed-out visitor never reaches the party', not N.is_visible('#app') and N.is_visible('#yepgate'))
        anon = N.evaluate("""async ([u,k])=>{const h={apikey:k,Authorization:'Bearer '+k};
          const d=await fetch(u+'/rest/v1/docs?select=path',{headers:h});
          const w=await fetch(u+'/rest/v1/docs',{method:'POST',headers:{...h,'Content-Type':'application/json'},body:JSON.stringify({path:'party/live',data:{a:'x'}})});
          return {read:d.status, rows:d.ok?(await d.json()).length:0, write:w.status};}""", [API, ANON])
        ck('Signed-out API read returns nothing', anon['rows'] == 0, anon)
        ck('Signed-out API write refused', anon['write'] in (401, 403), anon)
        anon_rt = N.evaluate("""([u,k])=>new Promise(r=>{const c=window.supabase.createClient(u,k,{auth:{persistSession:false}});
          const ch=c.channel('yep:party',{config:{private:true}});ch.subscribe(s=>{if(s!=='SUBSCRIBING')r(s)});setTimeout(()=>r('timeout'),8000);})""", [API, ANON])
        ck('Signed-out visitor cannot join the live channel', anon_rt != 'SUBSCRIBED', anon_rt)

        H_ctx, H = profile('host')
        sign_in(H, f'jess@{DOMAIN}')
        ck('Organizer account shown as verified', 'Verified Google account' in H.inner_text('#acct'), H.inner_text('#acct'))
        join(H, 'Jessica', 'host')
        H.fill('[data-f=name]', 'Verayin YEP Live')
        H.click('.tabs [data-tab=sharing]'); H.click('[data-set=photos][data-v="3"]')
        H.click('#ssave'); W(H)
        ck('Organizer saves settings', 'Saved' in H.inner_text('#smsg'), H.inner_text('#smsg'))
        H.click('.tabs [data-tab=invite]'); W(H, 400)
        ck('Invite link is the site URL', H.input_value('#sbody input[readonly]') == SITE, H.input_value('#sbody input[readonly]'))
        H.click('#sgo'); W(H)

        G = {}
        for key, email, nick in [('wil', f'wil@{DOMAIN}', 'Wilbert'), ('mon', f'mon@{DOMAIN}', 'Monica')]:
            ctx, pg = profile(key)
            sign_in(pg, email)
            ck(f'{key}: organizer option disabled', pg.is_disabled('#rHost'))
            join(pg, nick, 'guest')
            G[key] = pg
        wil, mon = G['wil'], G['mon']
        W(H, 2500)
        ck('Guests see party name from settings', wil.inner_text('.top .pname') == 'Verayin YEP Live', wil.inner_text('.top .pname'))
        for n, pg in [('host', H), ('wil', wil), ('mon', mon)]:
            ck(f'{n}: participant list shows 3', pg.inner_text('#pc') == '3', pg.inner_text('#pc'))
        ck('Verified ticks for all 3', H.locator('#ppl [aria-label=Verified]').count() == 3, H.locator('#ppl [aria-label=Verified]').count())
        ck('Party setup hidden for guests', not wil.is_visible('#setupBtn'))

        wil.click('nav [data-a=gifts]'); W(wil, 1500)
        ck('Guest nav click does not change the stage', 'Welcome' in stage(H), stage(H)[:80])

        wil.fill('#ci', 'Hello from Wilbert'); wil.press('#ci', 'Enter')
        mon.fill('#ci', '<img src=x onerror="window.__xss=1">'); mon.press('#ci', 'Enter'); W(H, 2500)
        ck('Chat syncs to organizer', 'Hello from Wilbert' in H.inner_text('#chat'))
        ck('Chat syncs between guests', 'Hello from Wilbert' in mon.inner_text('#chat'))
        ck('Chat HTML shown as text', '<img src=x' in wil.inner_text('#chat'))

        wil.click('#meTag'); W(wil, 600)
        wil.set_input_files('#prof [data-pi="0"]', os.path.join(ROOT, 'tests', 'test_photo.jpg')); W(wil, 4000)
        src = wil.get_attribute('#prof .pimg.has img', 'src') or ''
        ck('Photo uploads to private storage with a signed link', '/storage/v1/object/sign/photos/' in src, src)
        wil.fill('#prof [data-ci="0"]', 'Wil live caption'); wil.press('#prof [data-ci="0"]', 'Tab')
        wil.click('#profX'); W(wil, 2500)
        H.click('nav [data-a=sharing]'); W(H, 1500)
        H.click('[data-act=sh-pick]:has-text("Wilbert")'); W(mon, 4000)
        loaded = mon.evaluate("""()=>[...document.querySelectorAll('#show img')].filter(i=>i.src.includes('/object/sign/photos/')&&i.complete&&i.naturalWidth>0).length""")
        ck('Photo shows for other guests', loaded >= 1, mon.evaluate("[...document.querySelectorAll('#show img')].map(i=>i.src.slice(0,90))"))
        ck('Guests follow organizer to Sharing', 'Wil live caption' in stage(mon), stage(mon)[:200])
        unsigned = mon.evaluate(f"fetch('{API}/storage/v1/object/public/photos/x').then(r=>r.status)")
        ck('Photos bucket is not public', unsigned >= 400, unsigned)

        H.click('nav [data-a=words]'); W(H, 1500)
        wil.fill('#wt', 'Thank you Jessica!'); wil.click('[data-act=w-post]'); W(H, 2500)
        ck('Kind words reach everyone', 'Thank you Jessica' in stage(mon) and 'Thank you Jessica' in stage(H))
        H.click('nav [data-a=awards]'); W(H, 1500)
        sel = mon.locator('[data-vote]').first
        sel.select_option(value=sel.evaluate("s=>[...s.options].find(o=>o.textContent==='Wilbert').value")); W(H, 2500)
        ck('Vote reaches organizer', '1 vote' in stage(H), stage(H)[:300])
        H.click('nav [data-a=gifts]'); W(H, 800); H.click('#gsub [data-g=truths]'); W(H, 1500)
        for i, s_ in enumerate(['mon truth one', 'mon truth two', 'mon lie three']):
            mon.fill(f'#tt{i}', s_)
        mon.check('input[name=tl][value="2"]'); mon.click('[data-act=tt-save]'); W(H, 2500)
        opts = H.evaluate("[...document.querySelectorAll('#ttp option')].map(o=>o.textContent)")
        ck('Truths reach organizer', 'Monica' in opts, opts)

        for pg in (wil, mon):
            pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('yep.')&&k!=='yep.me').forEach(k=>localStorage.removeItem(k))")
            pg.reload(); pg.wait_for_selector('#app', state='visible', timeout=20000)
        W(H, 3000)
        opts = []
        for _ in range(15):
            opts = H.evaluate("[...document.querySelectorAll('#ttp option')].map(o=>o.textContent)")
            if 'Monica' in opts:
                break
            W(H, 1000)
        ck('Truths survive reload (from server)', 'Monica' in opts, (opts, H.inner_text('#pc')))
        H.click('nav [data-a=words]'); W(mon, 2500)
        ck('Kind words survive reload (from server)', 'Thank you Jessica' in stage(mon), stage(mon)[:200])
        H.click('nav [data-a=awards]'); W(H, 2500)
        ck('Votes survive reload (from server)', '1 vote' in stage(H), stage(H)[:300])
        H.click('nav [data-a=words]'); W(H, 1500)
        ck('Participants back to 3 after reloads', H.inner_text('#pc') == '3', H.inner_text('#pc'))

        L_ctx, L = profile('late')
        sign_in(L, f'joe@{DOMAIN}')
        join(L, 'Joey', 'guest'); W(L, 3000)
        ck('Late joiner lands on current stage (Kind words)', 'Thank-yous' in stage(L), stage(L)[:120])
        ck('Late joiner sees saved notes', 'Thank you Jessica' in stage(L))
        ck('Late joiner sees 4 participants', L.inner_text('#pc') == '4', L.inner_text('#pc'))

        host_id = H.evaluate("async()=>(await window.claude.use('user')).id()")
        attack = wil.evaluate("""async ([hostId])=>{const db=await window.claude.use('db');const out={};
          for(const p of ['party/live','party/settings','party/recap','words/'+hostId,'votes/'+hostId,'truths/'+hostId]){
            try{await db.doc(p).set({a:'hacked',notes:[{to:'Everyone',t:'hacked',ts:1}]});out[p]='ALLOWED';}catch(e){out[p]=e.code;}}
          return out;}""", [host_id])
        ck('Guest cannot write party/live', attack['party/live'] == 'permission_denied', attack)
        ck('Guest cannot write party/settings or recap', attack['party/settings'] == attack['party/recap'] == 'permission_denied', attack)
        ck("Guest cannot write another user's words/votes/truths", all(attack[k] == 'permission_denied' for k in attack if '/' + host_id in k), attack)
        raw = wil.evaluate("""async ([u,k,hostId])=>{const key=Object.keys(localStorage).find(x=>x.startsWith('sb-')&&x.endsWith('-auth-token'));
          const t=JSON.parse(localStorage.getItem(key)).access_token;const h={apikey:k,Authorization:'Bearer '+t,'Content-Type':'application/json'};
          const r={};
          r.upsertLive=(await fetch(u+'/rest/v1/docs?on_conflict=path',{method:'POST',headers:{...h,Prefer:'resolution=merge-duplicates'},body:JSON.stringify({path:'party/live',data:{a:'x'}})})).status;
          r.makeHost=(await fetch(u+'/rest/v1/party_hosts',{method:'POST',headers:h,body:JSON.stringify({user_id:JSON.parse(atob(t.split('.')[1])).sub})})).status;
          const pu=await fetch(u+'/rest/v1/presence_state?user_id=eq.'+hostId,{method:'PATCH',headers:{...h,Prefer:'return=representation'},body:JSON.stringify({data:{n:'fake'}})});
          r.editHostPresence=pu.ok?(await pu.json()).length:pu.status;
          r.uploadToHostFolder=(await fetch(u+'/storage/v1/object/photos/'+hostId+'/evil.jpg',{method:'POST',headers:{apikey:k,Authorization:'Bearer '+t,'Content-Type':'image/jpeg'},body:new Blob([new Uint8Array([255,216,255])])})).status;
          return r;}""", [API, ANON, host_id])
        ck('Raw API: guest cannot overwrite party/live', raw['upsertLive'] in (401, 403), raw)
        ck('Raw API: guest cannot make themselves organizer', raw['makeHost'] in (401, 403), raw)
        ck("Raw API: guest cannot edit organizer's presence", raw['editHostPresence'] == 0, raw)
        ck("Raw API: guest cannot upload into organizer's folder", raw['uploadToHostFolder'] >= 400, raw)
        before = stage(H)
        sent = wil.evaluate("""([u,k])=>new Promise(r=>{const c=window.supabase.createClient(u,k);c.realtime.setAuth().then(()=>{
          const ch=c.channel('yep:party',{config:{private:true}});ch.subscribe(async s=>{if(s==='SUBSCRIBED'){
            await ch.send({type:'broadcast',event:'doc',payload:{path:'party/live',data:{a:'lobby',ph:'intro',ts:Date.now()+9e9},t:Date.now()+9e9}});
            await ch.send({type:'broadcast',event:'pres',payload:{peer:'fake-peer-123',by:'x',p:{id:'zz',n:'Intruder'},t:Date.now()}});r(s);}else if(s!=='SUBSCRIBING')r(s);});});setTimeout(()=>r('timeout'),8000);})""", [API, ANON])
        W(H, 2500)
        ck('Forged live broadcast does not reach others', 'Thank-yous' in stage(H) and 'Intruder' not in H.inner_text('#ppl'), (sent, stage(H)[:80]))
        live = H.evaluate("async()=>{const db=await window.claude.use('db');const s=await db.doc('party/live').get();return s.data().a;}")
        ck('party/live unchanged in the database', live != 'hacked' and live != 'x', live)

        mon.click('#logout'); W(mon, 3000)
        ck('Leave signs the guest out', mon.is_visible('#yepgate'))
        ck('Leave clears sign-in from the device', mon.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('sb-')&&k.endsWith('-auth-token')).length") == 0)
        W(H, 2500)
        ck('Organizer sees the guest leave', H.inner_text('#pc') == '3', H.inner_text('#pc'))
        xs = {n: pg.evaluate('window.__xss||0') for n, pg in [('host', H), ('wil', wil), ('late', L)]}
        ck('No injected script ran', all(v == 0 for v in xs.values()), xs)
        for n, e in errs.items():
            ck(f'No script errors ({n})', not e, e[:3])
        H.screenshot(path=os.path.join(ROOT, '.run', 'live-host.png'))
        L.screenshot(path=os.path.join(ROOT, '.run', 'live-guest.png'))
finally:
    srv.terminate()
print('\nSUMMARY', sum(1 for r in R if r[0] == 'PASS'), 'pass', sum(1 for r in R if r[0] == 'FAIL'), 'fail')
