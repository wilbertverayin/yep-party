import subprocess,time,json,sys
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','-m','http.server','8765','--directory','.'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
R=[];
def ck(name,cond,info=''):
    R.append(('PASS' if cond else 'FAIL',name,info));print(('PASS ' if cond else 'FAIL ')+name+(' — '+str(info) if info and not cond else ''),flush=True)
MOCK=open('fake_live_backend.js').read()
try:
  with sync_playwright() as p:
    b=p.chromium.launch();ctx=b.new_context(viewport={'width':1280,'height':900})
    ctx.add_init_script(MOCK)
    ctx.route('**/_blob/**',lambda r:r.fulfill(path='test_blob.png',content_type='image/png'))
    ctx.route('https://**/*',lambda r:r.abort())
    errs={}
    def open_(u,host=False):
        pg=ctx.new_page();errs[u]=[];pg.on('pageerror',lambda e,u=u:errs[u].append(str(e)))
        pg.goto(f'http://localhost:8765/yep.html?u={u}'+('&host=1' if host else ''));pg.wait_for_timeout(300);return pg
    def join(pg,nick,mode='email',contact=''):
        pg.wait_for_selector('#acct.ok,#acct.bad',timeout=12000);pg.click(f'[data-m={mode}]')
        if contact:pg.fill('#contact',contact)
        pg.fill('#nick',nick);pg.check('#agree');pg.click('#jf button[type=submit]');pg.wait_for_timeout(300)
    W=lambda pg,ms=350:pg.wait_for_timeout(ms)
    stage=lambda pg:pg.inner_text('#show')
    # ---------- join screen rules
    X=open_('x');X.wait_for_selector('#acct.ok',timeout=12000)
    ck('No nickname option on join screen',X.locator('[data-m=nick]').count()==0)
    ck('No Skip for now button',X.locator('#skip').count()==0 and 'Skip' not in X.inner_text('#join'))
    ck('Verified account shown on join screen','Verified Claude account' in X.inner_text('#acct'),X.inner_text('#acct'))
    ck('Account email pre-filled',X.input_value('#contact')=='x@example.com',X.input_value('#contact'))
    X.fill('#contact','');X.fill('#nick','Test');X.check('#agree');X.click('#jf button[type=submit]');W=lambda pg,ms=350:pg.wait_for_timeout(ms);W(X,200)
    ck('Cannot join without email or phone','valid email' in X.inner_text('#jerr'),X.inner_text('#jerr'))
    X.click('[data-m=phone]');X.fill('#contact','12');X.click('#jf button[type=submit]');W(X,200)
    ck('Phone number is checked','valid phone' in X.inner_text('#jerr'),X.inner_text('#jerr'))
    X.close()
    N=ctx.new_page();N.goto('http://localhost:8765/yep.html?u=nob&noacct=1');N.wait_for_selector('#acct.bad',timeout=12000)
    ck('Unverified visitor sees warning','could not verify' in N.inner_text('#acct'))
    N.fill('#nick','Stranger');N.fill('#contact','s@example.com');N.check('#agree');N.click('#jf button[type=submit]');N.wait_for_timeout(300)
    ck('Unverified visitor cannot join',N.is_visible('#join') and 'could not verify' in N.inner_text('#jerr'))
    N.close()
    # ---------- host
    H=open_('jess',True);join(H,'Jessica','email','jess@example.com')
    H.wait_for_selector('#rHost:not([disabled])',timeout=5000);ck('Host can choose organizer',True)
    H.click('#rHost');W(H)
    H.fill('[data-f=name]','Verayin YEP 2026');H.fill('[data-f=when]','Saturday, Dec 20 · 7 PM')
    H.click('.tabs [data-tab=sharing]');H.click('[data-set=photos][data-v="3"]');H.click('[data-set=min][data-v="1"]');H.click('[data-set=order][data-v=list]')
    H.click('.tabs [data-tab=gifts]');H.click('[data-set="gift.type"][data-v=cash]');H.fill('[data-f="gift.budget"]','1000')
    H.click('.tabs [data-tab=awards]');H.fill('#na','Best Dancer');H.click('#aadd')
    H.click('#ssave');W(H,500);ck('Settings saved',('Saved' in H.inner_text('#smsg')),H.inner_text('#smsg'))
    H.click('.tabs [data-tab=invite]');W(H);ck('Invite tab shows link',('localhost:8765/yep.html' in H.input_value('#sbody input[readonly]')))
    H.click('#sgo');W(H)
    ck('Header shows party name',H.inner_text('.top .pname')=='Verayin YEP 2026',H.inner_text('.top .pname'))
    # ---------- guests
    G={}
    for u,nick,mode,c in [('wil','Wilbert','email','wil@example.com'),('mon','Monica','phone','09171234567'),('joe','<b onclick=x>Joey</b>','phone','09181112222')]:
        pg=open_(u);join(pg,nick,mode,c);W(pg,300)
        ck(f'{u}: organizer option disabled for guest',pg.is_disabled('#rHost'))
        pg.click('#rGuest');W(pg);G[u]=pg
    wil,mon,joe=G['wil'],G['mon'],G['joe']
    ck('Guest goes straight to party (no photo step)',wil.is_visible('#app') and not wil.is_visible('#picstep'))
    ck('Guests see party name from settings',wil.inner_text('.top .pname')=='Verayin YEP 2026')
    ck('Randomizer hidden for guests',not wil.is_visible('#rollBtn'))
    ck('Party setup hidden for guests',not wil.is_visible('#setupBtn'))
    W(H,600);ck('Verified tick shown for guests',H.locator('#ppl [aria-label=Verified]').count()==4,H.locator('#ppl [aria-label=Verified]').count())
    ck('Host sees 4 participants',H.inner_text('#pc')=='4',H.inner_text('#pc'))
    ck('Guest sees 4 participants',joe.inner_text('#pc')=='4',joe.inner_text('#pc'))
    # guest tries to change stage
    wil.click('nav [data-a=gifts]');W(wil,500)
    ck('Guest nav click does not change stage for host','Welcome' in stage(H),stage(H)[:60])
    ck('Guest sees "organizer controls" message',wil.is_visible('#toast') and 'organizer' in wil.inner_text('#toast').lower())
    # profiles
    for u,pg in G.items():
        pg.click('#meTag');W(pg)
        ck(f'{u}: profile shows 3 photo slots (organizer setting)',pg.locator('#prof [data-pi]').count()==3,pg.locator('#prof [data-pi]').count())
        pg.set_input_files('#prof [data-pi="0"]','test_photo.jpg');W(pg,900)
        ck(f'{u}: photo uploaded and previewed',pg.locator('#prof .pimg.has img').count()==1,pg.inner_text('#prof .pedit')[:120])
        pg.fill('#prof [data-ci="0"]',f'{u} highlight of 2026');pg.press('#prof [data-ci="0"]','Tab')
        pg.fill('#pwish',f'{u} wants a book');pg.click('#pwsave')
        if u=='mon':
            ck('mon: phone prefilled in profile',pg.input_value('#pphone')=='09171234567',pg.input_value('#pphone'))
            pg.fill('#pemail','monica@example.com');pg.click('#pcsave');W(pg);ck('mon: contact saved',('Saved' in pg.inner_text('#pcst')))
        if u=='wil': ck('wil: email prefilled in profile',pg.input_value('#pemail')=='wil@example.com')
        ck(f'{u}: gift rules shown (cash, 1000)','Cash' in pg.inner_text('#pgl') and '1,000' in pg.inner_text('#pgl'),pg.inner_text('#pgl'))
        pg.click('#profX');W(pg,200)
    W(H,500)
    ck('Contact details never sent to others','monica@example.com' not in json.dumps(H.evaluate("localStorage.getItem('__db')")) and '0917' not in H.inner_text('body'))
    # chat + xss
    wil.fill('#ci','Hello everyone!');wil.press('#ci','Enter')
    joe.fill('#ci','<script>window.__xss=2</script><img src=x onerror="window.__xss=3">');joe.press('#ci','Enter');W(H,600)
    ck('Chat reaches host','Hello everyone!' in H.inner_text('#chat'))
    ck('Chat HTML shown as text, not run','<img src=x' in H.inner_text('#chat'))
    # sharing
    H.click('nav [data-a=sharing]');W(H,500)
    ck('Guests follow host to Sharing','Sharing' in stage(wil) and 'Intro round' in stage(mon),stage(wil)[:80])
    ck('Guests cannot see Pick/Timer buttons',wil.locator('[data-act=sh-ord],[data-act=sh-time]').count()==0)
    ck('Guests cannot tick done boxes',wil.locator('[data-tick]').first.is_disabled())
    H.click('[data-act=sh-ord]');W(H,500)
    first=H.inner_text('#show');ck('Next in order picks first guest',('Jessica' in first) or ('Joey' in first) or ('Monica' in first) or ('Wilbert' in first))
    H.click('[data-act=sh-pick][data-id]>>nth=3' if False else '[data-act=sh-pick]:has-text("Wilbert")');W(H,600)
    ck('Speaker Wilbert shown to all guests','Wilbert' in stage(mon) and 'Wilbert' in stage(joe))
    ck('Wilbert photo shows on stage for guests',mon.locator('#show img[src*="_blob"]').count()>=1)
    ck('Caption shown','wil highlight of 2026' in stage(mon),stage(mon)[:200])
    H.click('[data-act=sh-time]');W(H,1300)
    t=stage(mon);ck('Timer counts from 1:00 (organizer set 1 min)',('0:59' in t) or ('0:58' in t) or ('1:00' in t),t[:200])
    H.click('[data-tick]:near(:text("Wilbert"))>>nth=0') if False else H.locator('[data-tick]').nth([i for i in range(4) if 'Wilbert' in H.locator('[data-act=sh-pick]').nth(i).inner_text()][0]).check();W(H,600)
    ck('Tick syncs to guests','1 of 4 done' in stage(joe),stage(joe)[-200:])
    # gifts
    H.click('nav [data-a=gifts]');W(H,400);H.click('[data-act=g-draw]');W(H,700)
    ck('Stage hides matches','Names are drawn' in stage(wil))
    names={}
    for u,pg in G.items():
        pg.click('#meTag');W(pg,300);names[u]=pg.inner_text('#pmm');pg.click('#profX')
    H.click('#meTag');W(H,300);names['jess']=H.inner_text('#pmm');H.click('#profX')
    own={'wil':'Wilbert','mon':'Monica','joe':'Joey','jess':'Jessica'}
    ok=all('Your Monito Monita is' in v for v in names.values());ck('Everyone sees a private match',ok,names)
    selfmatch=[u for u,v in names.items() if [l for l in v.split('\n') if l.strip()][2].strip().endswith(own[u])];ck('Nobody drew themselves',not selfmatch,names)
    recips=[[l for l in v.split('\n') if l.strip()][2].strip() for v in names.values()];ck('Each person receives exactly one gift',len(set(recips))==4,recips)
    ck('Match shows cash rule','Cash' in names['wil'])
    # quiz
    H.click('#gsub [data-g=trivia]');W(H,400);H.fill('#qq','What is the star lantern called?');H.click('[data-act=q-pop]');W(H,600)
    ck('Question reaches guests','star lantern' in stage(joe))
    mon.click('[data-act=q-buzz]');W(mon,150);wil.mouse.click(5,880);wil.keyboard.press('Space');W(H,700)
    s=stage(H);ck('Host sees Monica answering first','Answering now' in s and s.index('Monica')<s.index('Next in line') ,s[:300])
    ck('Wilbert next in line (Space key works)','Next in line: Wilbert' in s,s[:300])
    H.click('[data-act=q-ok]');W(H,600);ck('Score syncs','Monica · 1' in stage(wil),stage(wil)[-200:])
    # henyo
    H.click('#gsub [data-g=henyo]');W(H,400);H.select_option('#hg',value=H.evaluate("[...document.querySelectorAll('#hg option')].find(o=>o.textContent.includes('Joey')).value"));H.fill('#hw','Lechon');H.click('[data-act=h-start]');W(H,700)
    ck('Guesser does not see the word','Lechon' not in joe.inner_text('body'))
    ck('Word not on main stage','Lechon' not in stage(wil))
    wil.locator('[data-peek]').dispatch_event('pointerdown');W(wil,100);ck('Others can peek the word',wil.inner_text('#pkw')=='Lechon',wil.inner_text('#pkw'))
    wil.locator('[data-peek]').dispatch_event('pointerup');W(wil,100);ck('Peek hides on release',wil.inner_text('#pkw')=='')
    H.click('[data-act=h-ok]');W(H,500);ck('Word revealed after round','Lechon' in stage(joe))
    # bingo
    H.click('#gsub [data-g=bingo]');W(H,300);H.click('[data-act=b-new]');W(H,300)
    for i in range(30):H.click('[data-act=b-call]')
    W(H,700)
    ck('All 30 items called','30 of 30' in stage(mon),stage(mon)[:80])
    cells=mon.locator('#dyn [data-act=b-mark]');n=cells.count()
    for i in range(5):cells.nth(i).click()
    W(mon,300);ck('Monica can call BINGO after a line',mon.is_enabled('#dyn [data-act=b-bingo]'))
    mon.click('#dyn [data-act=b-bingo]');W(H,700);ck('Host sees BINGO! Monica','BINGO! Monica' in stage(H),stage(H)[:200])
    H.click('[data-act=b-pay]');W(H,400)
    # truths
    H.click('#gsub [data-g=truths]');W(H,400)
    for u,pg in G.items():
        for i,s_ in enumerate([f'{u} truth one',f'{u} truth two',f'{u} lie three']):pg.fill(f'#tt{i}',s_)
        pg.check('input[name=tl][value="2"]');pg.click('[data-act=tt-save]');W(pg,300)
    W(H,800);H.click('nav [data-a=gifts]');W(H,200);H.click('#gsub [data-g=truths]');W(H,500)
    opts=H.evaluate("[...document.querySelectorAll('#ttp option')].map(o=>o.textContent)");ck('Host sees guests who are ready',len([o for o in opts if o in('Wilbert','Monica')])==2,opts)
    H.select_option('#ttp',label='Wilbert');H.click('[data-act=tt-present]');W(H,600)
    ck("Guests see Wilbert's statements",'wil truth one' in stage(mon))
    mon.click('[data-act=tv][data-i="2"]');joe.click('[data-act=tv][data-i="0"]');W(H,600)
    ck('Votes counted','2 votes in' in stage(H),stage(H)[-200:])
    H.click('[data-act=tt-rev]');W(H,600);ck('Reveal: Monica spotted the lie','Spotted the lie: Monica' in stage(joe),stage(joe)[-150:])
    # clash
    H.click('#gsub [data-g=clash]');W(H,400);H.locator('[data-ccp]').nth(1).check();H.locator('[data-ccp]').nth(2).check();H.click('[data-act=cc-start]');W(H,1900)
    plist=H.evaluate("[...document.querySelectorAll('[data-ccp]:checked')].map(x=>x.parentElement.textContent.trim())")
    s=stage(H);ck('Clash word shown after countdown','RED' in s or 'BLACK' in s,s[:200])
    # find which guest is a player
    played=None
    for u,pg in G.items():
        if pg.locator('[data-act=ca]').count()==2:
            ink=pg.evaluate("getComputedStyle(document.querySelector('#show .f[style*=\"clamp(64px\"]')).color")
            pg.mouse.click(5,880);pg.keyboard.press('ArrowLeft' if ink in('rgb(17, 17, 17)',) else 'ArrowRight');played=u;break
    W(H,700);ck('Player answered with arrow key and got ✓',played is not None and '✓' in stage(H),(played,stage(H)[:200]))
    H.click('[data-act=cc-next]');W(H,500)
    # bring me
    H.click('#gsub [data-g=bring]');W(H,300);H.fill('#bp','something red');H.click('[data-act=bm-post]');W(H,400)
    ck('Bring me prompt syncs','something red' in stage(joe))
    H.locator('[data-act=bm-pt]').filter(has_text='Monica').click();W(H,500)
    # raffle
    H.click('#gsub [data-g=wheel]');W(H,300)
    ck('Guests cannot spin',wil.locator('[data-act=w-spin]').count()==0)
    H.fill('#wpz','Win an electric fan');H.click('[data-act=w-spin]');W(H,800)
    ck('Prize name shows to guests while spinning','Spinning for: Win an electric fan' in stage(mon),stage(mon)[:120])
    W(H,4800)
    sh=stage(H).split('\n');sg=stage(wil).split('\n');wh=[l for l in sh if 'wins' in l];wg=[l for l in sg if 'wins' in l]
    ck('Raffle winner same for everyone',wh and wh==wg,(wh,wg))
    ck('Winner line names the prize',wh and 'electric fan' in wh[0],wh)
    before=stage(H);n0=int(before.split(' in the raffle')[0].split('\n')[-1])
    H.click('[data-act=w-remove]');W(H,600);n1=int(stage(mon).split(' in the raffle')[0].split('\n')[-1])
    ck('Remove takes winner out of the raffle',n1==n0-1,(n0,n1))
    ck('Winners list shows prize','Winners so far' in stage(mon) and 'electric fan' in stage(mon))
    H.fill('#wpz','Win a rice cooker');H.click('[data-act=w-spin]');W(H,5400);H.click('[data-act=w-keep]');W(H,600)
    n2=int(stage(wil).split(' in the raffle')[0].split('\n')[-1]);ck('Keep leaves winner in the raffle',n2==n1,(n1,n2))
    H.click('[data-act=w-back]');W(H,600);n3=int(stage(wil).split(' in the raffle')[0].split('\n')[-1]);ck('Add back works',n3==n1+1,(n1,n3))
    # 100-person stress: inject 96 more guests
    H.evaluate("""()=>{const bc=new BroadcastChannel('room');window.__bots=bc;for(let i=0;i<96;i++)bc.postMessage({t:'p',peer:'bot'+i,p:{id:'bot'+String(i).padStart(3,'0'),n:'Guest '+(i+1),c:'#2a6fdb',msgs:i%10==0?[{t:'Hi from guest '+(i+1),ts:Date.now()}]:[]}});}""")
    W(H,1500);ck('Host sees 100 participants',H.inner_text('#pc')=='100',H.inner_text('#pc'))
    ck('Guests see 100 too',joe.inner_text('#pc')=='100',joe.inner_text('#pc'))
    ck('Raffle pool is 100','100 in the raffle' in stage(H),stage(H)[:150])
    t0=time.time();H.fill('#wpz','Win the grand prize');H.click('[data-act=w-spin]');W(H,5400);el=time.time()-t0
    sh=[l for l in stage(H).split('\n') if 'wins' in l];sg=[l for l in stage(mon).split('\n') if 'wins' in l]
    ck('100-person spin picks one winner, same for all',sh and sh==sg,(sh,sg))
    ck('Wheel hides tiny labels above 24 people',H.locator('#wheel text').count()==0,H.locator('#wheel text').count())
    rt=H.evaluate("()=>{const t=performance.now();for(let i=0;i<20;i++){document.querySelector('#show').innerHTML='';}return 0}")
    ms=H.evaluate("()=>{const t=performance.now();document.querySelector('[data-a=lobby]').click();return performance.now()-t}")
    W(H,300);ck('Main stage with 100 tiles renders fast (<300 ms)',ms<300,round(ms))
    ck('Chat from 100 people still works','Hi from guest 91' in H.inner_text('#chat'))
    H.click('[data-act=w-remove]') if H.locator('[data-act=w-remove]').count() else None
    H.click('#gsub [data-g=wheel]');W(H,300);H.click('[data-act=w-remove]') if H.locator('[data-act=w-remove]').count() else None
    H.evaluate("()=>{for(let i=0;i<96;i++)window.__bots.postMessage({t:'bye',peer:'bot'+i});}");W(H,800)
    ck('Participants drop back to 4 when guests leave',H.inner_text('#pc')=='4',H.inner_text('#pc'))
    # awards
    H.click('nav [data-a=awards]');W(H,500)
    ck('Custom award category present','Best Dancer' in stage(wil))
    for u,pg in G.items():
        sels=pg.locator('[data-vote]');k=sels.count()
        for i in range(k):
            v=sels.nth(i).evaluate("(s,u)=>[...s.options].find(o=>o.textContent===(u==='mon'?'Wilbert':'Monica')).value",u)
            sels.nth(i).select_option(value=v);W(pg,150)
    W(H,800);ck('Votes reach host (3 per category)','3 votes so far' in stage(H),stage(H)[:300])
    H.click('[data-act=aw-close]');W(H,300)
    for i in range(5):H.click('[data-act=aw-next]');W(H,200)
    ck('Award reveal syncs to guests','Best Dancer' in stage(joe) and 'Monica' in stage(joe),stage(joe)[:200])
    # kind words
    H.click('nav [data-a=words]');W(H,400)
    wil.fill('#wt','Thank you Jessica for hosting!');wil.click('[data-act=w-post]')
    mon.select_option('#wto',label='Wilbert');mon.fill('#wt','You are the best, Wilbert');mon.click('[data-act=w-post]');W(H,800)
    ck('Kind words on everyone\'s stage','Thank you Jessica' in stage(joe) and 'You are the best' in stage(H))
    wil.click('#meTag');W(wil,900);ck("Wilbert's profile shows note for him",'You are the best' in wil.inner_text('#pmsg'));wil.click('#profX')
    # late joiner
    ch=open_('chan');join(ch,'Chandler','email','');ch.click('#rGuest');W(ch,900)
    ck('Late joiner lands on current stage (Kind words)','Thank-yous' in stage(ch),stage(ch)[:80])
    ck('Late joiner sees saved notes','Thank you Jessica' in stage(ch))
    ck('Late joiner sees 5 participants',ch.inner_text('#pc')=='5',ch.inner_text('#pc'))
    # wrap-up
    H.click('nav [data-a=wrap]');W(H,600)
    s=stage(ch);ck('Wrap-up shows champions','Game champions' in s and 'Monica' in s)
    ck('Wrap-up keeps gift pairs secret','still a secret' in s)
    ck('Wrap-up lists raffle winners','Raffle winners' in s and 'electric fan' in s,s[:400])
    H.click('[data-act=wr-save]');W(H,600);ck('Recap saved','Saved' in H.inner_text('#show'),H.inner_text('#show')[-200:])
    # security / limits
    xs={u:pg.evaluate('window.__xss') for u,pg in list(G.items())+[('jess',H),('chan',ch)]};ck('No injected script ran anywhere',all(v==0 for v in xs.values()),xs)
    ps={u:pg.evaluate('window.__presSize||0') for u,pg in list(G.items())+[('jess',H)]};ck('Shared data per person under 4 KB',all(v<4096 for v in ps.values()),ps)
    ck('Joey name shown as text','<b onclick=x>Joey</b>' in H.inner_text('#ppl'))
    # spam chat to test size
    for i in range(10):wil.fill('#ci','x'*160);wil.press('#ci','Enter')
    W(wil,300);ck('Long chat spam stays under limit',wil.evaluate('window.__presSize')<4096,wil.evaluate('window.__presSize'))
    # leave clears device
    mon.click('#logout');W(mon,800)
    left=mon.evaluate("Object.keys(localStorage).length")
    ck('Leave clears personal data on device',left==0,left)
    ck('After leave, sign-in shows',mon.is_visible('#join'))
    W(H,600);ck('Host sees Monica gone',H.inner_text('#pc')=='4',H.inner_text('#pc'))
    for u,e in errs.items():ck(f'No script errors ({u})',not e,e[:3])
    H.screenshot(path='host.png');joe.screenshot(path='guest.png')
finally:
    srv.terminate()
print('\nSUMMARY',sum(1 for r in R if r[0]=='PASS'),'pass',sum(1 for r in R if r[0]=='FAIL'),'fail')
