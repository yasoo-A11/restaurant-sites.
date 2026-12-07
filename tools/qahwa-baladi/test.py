"""Every-control test for the Qahwa Baladi menu (needs Playwright with Chromium).

Usage: python3 tools/qahwa-baladi/test.py [url]
Default url is the live page. It checks every item and price against data/products.json,
then clicks every control at phone, small-phone and desktop sizes. Takes about 6 minutes.
Screenshots of a few states go to $SHOTS (default /tmp/qahwa-shots).
"""
import sys, re, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS', '/tmp/qahwa-shots')
os.makedirs(SHOTS, exist_ok=True)
from menu import source, FIX, HIDDEN, MENU, ar
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://yasoo-a11.github.io/restaurant-sites./qahwa-baladi/'
SRC = source()
EXP, ORDER, HAY, SEC_IDS = {}, [], {}, {}
for slug, title, chip, groups in MENU:
    SEC_IDS[slug] = []
    for sub, ids in groups:
        for i in ids:
            EXP[i] = (ar(FIX.get(i, SRC[i]['name'])), SRC[i]['price'])
            HAY[i] = EXP[i][0] + ' ' + (sub + ' ' + title).strip()
            ORDER.append(i)
            SEC_IDS[slug].append(i)
TOTAL = sum(p for _, p in EXP.values())
R = []


def ok(name, cond, detail=''):
    R.append((bool(cond), name))
    if not cond:
        print('  BAD  %s  %s' % (name, detail), flush=True)


# an independent copy of the page's matching rule, to predict search results
def norm(s):
    s = re.sub('[ً-ٰٟـ]', '', s.lower())
    s = re.sub('[أإآٱ]', 'ا', s).replace('ة', 'ه')
    s = re.sub('[ىئ]', 'ي', s).replace('ؤ', 'و')
    s = s.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))
    return ' '.join(s.split())


def bare(s):
    return re.sub('[اوي]', '', s)


def expect(query):
    words = norm(query).split()
    out = set()
    for i in ORDER:
        k = norm(HAY[i]); b = bare(k)
        if all((w in k) or (len(bare(w)) >= 3 and bare(w) in b) for w in words):
            out.add(i)
    return out


def pieces(n):
    return 'حاجة واحدة' if n == 1 else 'حاجتين' if n == 2 else ar(n) + (' حاجات' if n <= 10 else ' حاجة')


def kinds(n):
    return 'صنف واحد' if n == 1 else 'صنفين' if n == 2 else ar(n) + (' أصناف' if n <= 10 else ' صنف')


def settle(pg, quiet=180, limit=4000):
    last, t0, same = None, time.time(), time.time()
    while (time.time() - t0) * 1000 < limit:
        y = pg.evaluate('window.scrollY')
        if y != last:
            last, same = y, time.time()
        elif (time.time() - same) * 1000 >= quiet:
            return
        pg.wait_for_timeout(40)


def new_page(b, w, h, errs, touch=False, **kw):
    cx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if w < 700 else 1, locale='ar-EG', has_touch=touch, is_mobile=touch, **kw)
    pg = cx.new_page()
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('requestfailed', lambda r: errs.append('requestfailed: ' + r.url))
    pg.on('response', lambda r: errs.append('http %d: %s' % (r.status, r.url)) if r.status >= 400 else None)
    return cx, pg


def load(pg):
    pg.goto(URL)
    pg.wait_for_load_state('networkidle')
    pg.evaluate('document.fonts.ready')
    pg.wait_for_timeout(150)


VISIBLE = "[...document.querySelectorAll('.it')].filter(li=>!li.hidden&&li.querySelector('.row').offsetParent!==null).map(li=>+li.dataset.id)"
BAR = "({hidden:document.getElementById('obar').hidden,oc:document.getElementById('oc').textContent,ot:document.getElementById('ot').textContent,cls:document.body.classList.contains('has-order')})"


def hit(pg, sel):
    """True when the centre of the element is on screen and not covered by something else."""
    return pg.evaluate("""(sel)=>{const el=document.querySelector(sel);if(!el)return false;const r=el.getBoundingClientRect();
      const x=r.left+r.width/2,y=r.top+r.height/2;if(y<0||y>innerHeight||x<0||x>innerWidth)return false;
      const t=document.elementFromPoint(x,y);return !!t&&(t===el||el.contains(t))}""", sel)


def data_tests(b, errs):
    print('== data', flush=True)
    cx, pg = new_page(b, 390, 844, errs, touch=True)
    load(pg)
    rows = pg.evaluate("""[...document.querySelectorAll('.it')].map(li=>({id:+li.dataset.id,p:+li.dataset.p,name:li.querySelector('.nm').textContent,price:li.querySelector('.pr').textContent,
        ph:li.dataset.ph||'',thumb:li.querySelector('img.th')?li.querySelector('img.th').getAttribute('src'):'',sec:li.closest('.sec').id}))""")
    ids = [r['id'] for r in rows]
    ok('row count is 211', len(rows) == 211, len(rows))
    ok('ids unique', len(set(ids)) == len(ids))
    ok('every source item shown except the hidden one', set(ids) == set(SRC) - HIDDEN, sorted(set(SRC) - HIDDEN - set(ids)))
    ok('rows in the planned order', ids == ORDER)
    bad = [r for r in rows if r['p'] != SRC[r['id']]['price'] or r['price'] != ar(SRC[r['id']]['price'])]
    ok('every price equals the source price', not bad, bad[:5])
    bad = [r for r in rows if r['name'] != EXP[r['id']][0]]
    ok('every name is the source name or its listed fix', not bad, bad[:5])
    bad = [r for r in rows if r['id'] not in FIX and r['name'] != ar(SRC[r['id']]['name'])]
    ok('unfixed names are unchanged from the source', not bad, bad[:5])
    ok('rows sit in their sections', all(r['id'] in SEC_IDS[r['sec']] for r in rows))
    soft = []
    for r in rows:
        if r['ph']:
            w, h, shown = [int(v) for v in r['ph'].split('x')]
            long_shown = shown * max(w, h) / w
            if not (w >= 3 * shown and 50 <= long_shown <= 227 and max(w, h) <= 960):
                soft.append((r['id'], r['ph']))
    ok('every photo has 3 or more file pixels per shown pixel (sharp on 3x phone screens)', not soft, soft[:5])
    nophoto = sorted(r['id'] for r in rows if not r['ph'])
    ok('only the 9 known items lack a photo', nophoto == [216, 217, 218, 219, 220, 221, 222, 223, 224], nophoto)
    secs = pg.evaluate("[...document.querySelectorAll('.sec')].map(s=>[s.id,s.querySelector('h2').textContent])")
    ok('sections and titles', secs == [[m[0], m[1]] for m in MENU], secs)
    chips = pg.evaluate("[...document.querySelectorAll('.chip')].map(c=>[c.dataset.sec,c.textContent,c.getAttribute('href')])")
    ok('chips', chips == [[m[0], m[2], '#' + m[0]] for m in MENU], chips)
    subs = pg.evaluate("[...document.querySelectorAll('.sec')].map(s=>[...s.querySelectorAll('.sub')].map(h=>h.textContent))")
    ok('sub-headings', subs == [[g[0] for g in m[3] if g[0]] for m in MENU], subs)
    # every image file answers
    def fetch(u):
        # the host sometimes answers 503 to a burst of requests: try again before calling it missing
        for _ in range(3):
            rs = pg.request.get(URL + u)
            if rs.status == 200:
                break
            pg.wait_for_timeout(1500)
        return rs

    missing = []
    for r in rows:
        if r['ph']:
            for u in (r['thumb'], 'img/%d.webp' % r['id']):
                rs = fetch(u)
                if rs.status != 200 or 'image/webp' not in rs.headers.get('content-type', ''):
                    missing.append((u, rs.status))
    ok('every photo and thumbnail file answers as webp', not missing, missing[:5])
    for u in ('emblem.svg', 'fonts/rakkas-arabic.woff2', 'fonts/readex-arabic.woff2', 'fonts/readex-latin.woff2', 'icon-64.png', 'icon-180.png'):
        ok('asset ' + u, pg.request.get(URL + u).status == 200)
    html = pg.request.get(URL).text()
    ok('page has no demo expiry for the lock script', 'Date.parse("' not in html and 'demo-locked' not in html)
    ok('fonts loaded', pg.evaluate("document.fonts.check('20px Rakkas','قهوة ٢٠')&&document.fonts.check('500 17px Readex','شاي')"))
    ok('page language and direction', pg.evaluate("document.documentElement.lang==='ar'&&document.documentElement.dir==='rtl'&&getComputedStyle(document.body).direction==='rtl'"))
    ok('title', pg.title() == 'منيو قهوة بلدي', pg.title())
    cx.close()


def layout_tests(b, errs):
    print('== layout', flush=True)
    for w, h in ((320, 568), (360, 640), (390, 844), (430, 932), (600, 900), (768, 1024), (1024, 768), (1280, 820), (1920, 1080)):
        cx, pg = new_page(b, w, h, errs, touch=w < 700)
        load(pg)
        m = pg.evaluate("""()=>{const d=document.documentElement,out={sw:d.scrollWidth,cw:d.clientWidth,over:[],small:[],clip:[]};
          document.querySelectorAll('.it').forEach(li=>{const n=li.querySelector('.nm').getBoundingClientRect(),p=li.querySelector('.pr').getBoundingClientRect(),t=li.querySelector('.th').getBoundingClientRect(),r=li.querySelector('.row').getBoundingClientRect();
            if(n.left<p.right-0.5||t.left<n.right-0.5)out.over.push(li.dataset.id);
            if(r.height<64||Math.round(t.width)!==56||Math.round(t.height)!==56)out.small.push(li.dataset.id);
            if(r.left<0||r.right>d.clientWidth+0.5||p.width<10)out.clip.push(li.dataset.id)});
          const hp=document.querySelector('.hero p').getBoundingClientRect(),sg=document.querySelector('.sign').getBoundingClientRect(),e=document.querySelector('.hero .emblem').getBoundingClientRect(),h1=document.querySelector('.hero h1').getBoundingClientRect();
          out.hero=hp.left>=sg.left+8&&hp.right<=sg.right-8&&e.width>100&&Math.abs(e.height/e.width-1.0348)<0.01&&h1.top>=e.bottom;
          out.chips=[...document.querySelectorAll('.chip')].every(c=>c.getBoundingClientRect().height>=40);
          out.h2=[...document.querySelectorAll('.sec h2')].every(x=>x.scrollWidth<=x.clientWidth+1);
          return out}""")
        ok('%d: no sideways scroll' % w, m['sw'] <= m['cw'], (m['sw'], m['cw']))
        ok('%d: thumb, name and price never overlap' % w, not m['over'], m['over'][:6])
        ok('%d: rows at least 64px tall with 56px thumbs' % w, not m['small'], m['small'][:6])
        ok('%d: no row clipped' % w, not m['clip'], m['clip'][:6])
        ok('%d: hero fits its frame' % w, m['hero'])
        ok('%d: chips 40px tall' % w, m['chips'])
        ok('%d: section titles fit' % w, m['h2'])
        pg.evaluate("document.getElementById('boba').scrollIntoView({behavior:'instant'})")
        pg.wait_for_timeout(120)
        ok('%d: sections bar sticks to the top' % w, pg.evaluate("Math.abs(document.getElementById('bar').getBoundingClientRect().top)<1"))
        if w in (320, 1920):
            pg.screenshot(path=os.path.join(SHOTS, 'w%d.png' % w))
        cx.close()


def chips_tests(pg, tag):
    barh = pg.evaluate("document.getElementById('bar').offsetHeight")
    for slug, title, chip, _ in MENU:
        pg.locator('.chip[data-sec="%s"]' % slug).click()
        settle(pg)
        pg.wait_for_timeout(350)
        st = pg.evaluate("""(id)=>{const s=document.getElementById(id),c=document.querySelector('.chip[data-sec="'+id+'"]'),st=document.getElementById('chips').getBoundingClientRect(),cr=c.getBoundingClientRect();
          return {top:s.getBoundingClientRect().top,end:innerHeight+scrollY>=document.documentElement.scrollHeight-4,on:c.classList.contains('on'),cur:c.getAttribute('aria-current'),only:document.querySelectorAll('.chip.on').length,
                  seen:cr.left>=st.left-1&&cr.right<=st.right+1,hash:location.hash}}""", slug)
        ok('%s chip %s: section lands under the bar' % (tag, chip), (barh - 2 <= st['top'] <= barh + 16) or st['end'], st)
        ok('%s chip %s: marked current, alone' % (tag, chip), st['on'] and st['cur'] == 'true' and st['only'] == 1, st)
        ok('%s chip %s: visible in the strip' % (tag, chip), st['seen'], st)
        ok('%s chip %s: no hash left in the address' % (tag, chip), st['hash'] == '', st)
    # scroll-spy without clicking
    for slug, title, chip, _ in MENU:
        pg.evaluate("(id)=>{const s=document.getElementById(id);window.scrollTo({top:s.getBoundingClientRect().top+scrollY-document.getElementById('bar').offsetHeight+6,behavior:'instant'})}", slug)
        pg.wait_for_timeout(120)
        cur = pg.evaluate("(document.querySelector('.chip.on')||{dataset:{}}).dataset.sec||''")
        end = pg.evaluate("innerHeight+scrollY>=document.documentElement.scrollHeight-4")
        ok('%s spy follows scrolling to %s' % (tag, chip), cur == slug or end, cur)
    pg.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    pg.wait_for_timeout(150)
    ok('%s no chip marked at the very top' % tag, pg.evaluate("document.querySelectorAll('.chip.on').length") == 0)


def row_tests(pg, tag):
    sample = [1, 27, 33, 49, 61, 63, 45, 147, 199, 224, 221, 218]
    barh = pg.evaluate("document.getElementById('bar').offsetHeight")
    prev = None
    for i in sample:
        sel = '.it[data-id="%d"]' % i
        pg.evaluate("(s)=>document.querySelector(s+' .row').scrollIntoView({block:'center',behavior:'instant'})", sel)
        pg.wait_for_timeout(120)
        y0 = pg.evaluate("(s)=>document.querySelector(s+' .row').getBoundingClientRect().top", sel)
        pg.locator(sel + ' .row').click()
        pg.wait_for_timeout(200)
        y1 = pg.evaluate("(s)=>document.querySelector(s+' .row').getBoundingClientRect().top", sel)
        ok('%s row %d: stays under the finger while opening' % (tag, i), abs(y1 - y0) <= 3, (y0, y1))
        settle(pg)
        pg.wait_for_timeout(500)
        st = pg.evaluate("""(s)=>{const li=document.querySelector(s),row=li.querySelector('.row'),m=li.querySelector('.more'),img=m&&m.querySelector('img.ph');
          const r0=row.getBoundingClientRect(),ob=document.getElementById('obar'),r={top:r0.top,bottom:m?Math.max(r0.bottom,m.getBoundingClientRect().bottom):r0.bottom};
          return {open:li.classList.contains('open'),exp:row.getAttribute('aria-expanded'),ctl:row.getAttribute('aria-controls'),mid:m&&m.id,inert:m&&m.inert,opens:document.querySelectorAll('.it.open').length,
                  img:img?{done:img.complete&&img.naturalWidth>0,src:img.getAttribute('src'),alt:img.alt,w:img.getBoundingClientRect().width,h:img.getBoundingClientRect().height,nw:img.naturalWidth,nh:img.naturalHeight}:null,
                  top:r.top,bottom:r.bottom,room:innerHeight-(ob.hidden?0:ob.offsetHeight+12)}}""", sel)
        ok('%s row %d: opens' % (tag, i), st['open'] and st['exp'] == 'true' and st['ctl'] == st['mid'] and st['inert'] is False and st['opens'] == 1, st)
        if SRC[i] and i not in (216, 217, 218, 219, 220, 221, 222, 223, 224):
            im = st['img']
            ok('%s row %d: photo shown, right file, right shape, with 3 or more file pixels per shown pixel' % (tag, i), im and im['done'] and im['src'] == 'img/%d.webp' % i and im['alt'] == EXP[i][0]
               and abs(im['w'] / im['h'] - im['nw'] / im['nh']) < 0.02 and max(im['w'], im['h']) <= 227
               and im['nw'] >= 3 * im['w'] - 1 and im['nh'] >= 3 * im['h'] - 1, im)
        else:
            ok('%s row %d: no photo block for an item without one' % (tag, i), st['img'] is None, st)
        ok('%s row %d: whole item on screen below the bar' % (tag, i), st['top'] >= barh - 1 and st['bottom'] <= st['room'] + 1, st)
        ok('%s row %d: add button reachable' % (tag, i), hit(pg, sel + ' [data-add]'))
        if pg.viewport_size['width'] < 760:
            al = pg.evaluate("""(s)=>{const li=document.querySelector(s),row=li.querySelector('.row').getBoundingClientRect(),m=li.querySelector('.more').getBoundingClientRect(),img=li.querySelector('img.ph'),add=li.querySelector('[data-add]').getBoundingClientRect();
              return {more:Math.abs(m.left-row.left)<1&&Math.abs(m.right-row.right)<1,img:!img||Math.abs(img.getBoundingClientRect().right-row.right)<4,add:Math.abs(add.right-row.right)<4}}""", sel)
            ok('%s row %d: photo and add button line up with the row, on the right' % (tag, i), al == {'more': True, 'img': True, 'add': True}, al)
        if prev:
            ok('%s row %d: previous row closed' % (tag, i), pg.evaluate("(s)=>{const li=document.querySelector(s);return !li.classList.contains('open')&&li.querySelector('.row').getAttribute('aria-expanded')==='false'&&li.querySelector('.more').inert===true}", prev))
        was_empty = pg.evaluate("document.getElementById('obar').hidden")
        pg.locator(sel + ' [data-add]').click()
        settle(pg)
        pg.wait_for_timeout(450)
        ok('%s row %d: after adding, the count control is reachable above the order bar' % (tag, i), hit(pg, sel + ' [data-inc]') and hit(pg, sel + ' [data-dec]'), was_empty)
        ok('%s row %d: badge shows 1' % (tag, i), pg.evaluate("(s)=>(document.querySelector(s+' .q')||{}).textContent", sel) == '×١')
        bar = pg.evaluate(BAR)
        ok('%s row %d: order bar shows one piece and its price' % (tag, i), not bar['hidden'] and bar['cls'] and bar['oc'] == 'حاجة واحدة' and bar['ot'] == ar(EXP[i][1]) + ' جنيه', bar)
        pg.locator(sel + ' [data-inc]').click()
        pg.wait_for_timeout(120)
        bar = pg.evaluate(BAR)
        ok('%s row %d: plus makes it two' % (tag, i), pg.evaluate("(s)=>document.querySelector(s+' .q').textContent+'|'+document.querySelector(s+' output').textContent", sel) == '×٢|٢'
           and bar['oc'] == 'حاجتين' and bar['ot'] == ar(EXP[i][1] * 2) + ' جنيه', bar)
        pg.locator(sel + ' [data-dec]').click()
        pg.wait_for_timeout(120)
        pg.locator(sel + ' [data-dec]').click()
        pg.wait_for_timeout(200)
        bar = pg.evaluate(BAR)
        ok('%s row %d: minus twice removes it and brings the add button back' % (tag, i), bar['hidden'] and not bar['cls']
           and pg.evaluate("(s)=>!document.querySelector(s+' .q')&&!!document.querySelector(s+' [data-add]')&&!document.querySelector(s+' [data-inc]')", sel), bar)
        prev = sel
    pg.locator('.sec h2').last.scroll_into_view_if_needed()
    pg.locator('.sec h2').last.click(); pg.wait_for_timeout(250)
    ok('%s a tap elsewhere leaves the item open' % tag, pg.evaluate("document.querySelectorAll('.it.open').length") == 1)
    # closing by tapping the open row again
    pg.locator(prev + ' .row').scroll_into_view_if_needed()
    pg.locator(prev + ' .row').click()
    pg.wait_for_timeout(450)
    ok('%s tapping an open row closes it' % tag, pg.evaluate("document.querySelectorAll('.it.open').length") == 0)


def order_tests(pg, tag):
    picks = [(2, 2), (148, 1), (53, 3), (224, 1)]  # (id, quantity)
    for i, n in picks:
        sel = '.it[data-id="%d"]' % i
        pg.evaluate("(s)=>document.querySelector(s+' .row').scrollIntoView({block:'center',behavior:'instant'})", sel)
        pg.locator(sel + ' .row').click()
        settle(pg); pg.wait_for_timeout(450)
        pg.locator(sel + ' [data-add]').click()
        settle(pg); pg.wait_for_timeout(350)
        for _ in range(n - 1):
            pg.locator(sel + ' [data-inc]').click()
            pg.wait_for_timeout(100)
    qty = sum(n for _, n in picks)
    total = sum(EXP[i][1] * n for i, n in picks)
    bar = pg.evaluate(BAR)
    ok('%s order bar totals' % tag, bar['oc'] == pieces(qty) and bar['ot'] == ar(total) + ' جنيه', bar)
    ok('%s order bar reachable' % tag, hit(pg, '#obar'))
    pg.locator('#obar').click()
    pg.wait_for_timeout(350)
    st = pg.evaluate("""()=>{const d=document.getElementById('ord'),r=d.getBoundingClientRect();return {open:d.open,modal:d.matches(':modal'),
        lines:[...document.querySelectorAll('#ol li')].map(li=>[li.querySelector('.ln').firstChild.textContent,li.querySelector('.ln small').textContent,li.querySelector('output').textContent,li.querySelector('.lt').textContent]),
        tot:document.getElementById('tot').textContent,hint:!document.getElementById('ohint').hidden,empty:!document.getElementById('oempty').hidden,foot:!document.getElementById('of').hidden,
        fits:r.left>=-0.5&&r.right<=innerWidth+0.5&&r.top>=-0.5&&r.bottom<=innerHeight+0.5,w:r.width,focusIn:d.contains(document.activeElement)}}""")
    order_in_menu = sorted(picks, key=lambda x: ORDER.index(x[0]))
    want = [[EXP[i][0], ar(EXP[i][1]) + ' جنيه للواحد', ar(n), ar(EXP[i][1] * n)] for i, n in order_in_menu]
    ok('%s order opens as a modal that fits the screen, focus inside' % tag, st['open'] and st['modal'] and st['fits'] and st['focusIn'], st)
    ok('%s order lines: names, unit prices, counts, line totals, in menu order' % tag, st['lines'] == want, st['lines'])
    ok('%s order total' % tag, st['tot'] == ar(total) + ' جنيه' and st['hint'] and st['foot'] and not st['empty'], st)
    pg.screenshot(path=os.path.join(SHOTS, '%s_order.png' % tag))
    # steppers inside the order
    i0, n0 = order_in_menu[0]
    pg.locator('#ol [data-inc="%d"]' % i0).click(); pg.wait_for_timeout(120)
    ok('%s plus inside the order' % tag, pg.evaluate("document.getElementById('tot').textContent") == ar(total + EXP[i0][1]) + ' جنيه'
       and pg.evaluate("(i)=>document.querySelector('.it[data-id=\"'+i+'\"] .q').textContent", i0) == '×' + ar(n0 + 1)
       and pg.evaluate("(i)=>document.activeElement===document.querySelector('#ol [data-inc=\"'+i+'\"]')", i0))
    pg.locator('#ol [data-dec="%d"]' % i0).click(); pg.wait_for_timeout(120)
    ok('%s minus inside the order' % tag, pg.evaluate("document.getElementById('tot').textContent") == ar(total) + ' جنيه')
    last, nl = order_in_menu[-1]
    for _ in range(nl):
        pg.locator('#ol [data-dec="%d"]' % last).click(); pg.wait_for_timeout(120)
    st2 = pg.evaluate("({n:document.querySelectorAll('#ol li').length,tot:document.getElementById('tot').textContent,focus:document.getElementById('ord').contains(document.activeElement)})")
    ok('%s minus to zero removes the line, focus stays in the order' % tag, st2['n'] == len(picks) - 1 and st2['tot'] == ar(total - EXP[last][1] * nl) + ' جنيه' and st2['focus'], st2)
    ok('%s the removed item lost its badge' % tag, pg.evaluate("(i)=>!document.querySelector('.it[data-id=\"'+i+'\"] .q')", last))
    # three ways to close
    pg.locator('#ordx').click(); pg.wait_for_timeout(200)
    ok('%s close button closes the order' % tag, not pg.evaluate("document.getElementById('ord').open"))
    pg.locator('#obar').click(); pg.wait_for_timeout(250)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    ok('%s Escape closes the order' % tag, not pg.evaluate("document.getElementById('ord').open"))
    pg.locator('#obar').click(); pg.wait_for_timeout(250)
    pg.mouse.click(pg.viewport_size['width'] // 2, 6); pg.wait_for_timeout(250)
    ok('%s a tap outside closes the order' % tag, not pg.evaluate("document.getElementById('ord').open"))
    # stays through a reload
    before = pg.evaluate(BAR)
    pg.reload(); pg.wait_for_load_state('networkidle'); pg.wait_for_timeout(200)
    after = pg.evaluate(BAR)
    ok('%s the order survives a reload' % tag, before == after and not after['hidden'], (before, after))
    ok('%s badges come back after a reload' % tag, pg.evaluate("document.querySelectorAll('.q').length") == len(picks) - 1)
    # clear
    pg.locator('#obar').click(); pg.wait_for_timeout(250)
    pg.locator('#clr').click(); pg.wait_for_timeout(200)
    st3 = pg.evaluate("""({n:document.querySelectorAll('#ol li').length,empty:!document.getElementById('oempty').hidden,foot:!document.getElementById('of').hidden,hint:!document.getElementById('ohint').hidden,
        open:document.getElementById('ord').open,q:document.querySelectorAll('.q').length,store:sessionStorage.getItem('qahwa-baladi-order')})""")
    ok('%s clear empties the order and says so' % tag, st3['n'] == 0 and st3['empty'] and not st3['foot'] and not st3['hint'] and st3['open'] and st3['q'] == 0 and st3['store'] == '{}', st3)
    pg.screenshot(path=os.path.join(SHOTS, '%s_empty.png' % tag))
    pg.locator('#ordx').click(); pg.wait_for_timeout(200)
    bar = pg.evaluate(BAR)
    ok('%s order bar gone after clearing' % tag, bar['hidden'] and not bar['cls'], bar)
    pg.evaluate("document.querySelectorAll('.it.open .row').forEach(r=>r.click())")
    pg.wait_for_timeout(400)


def search_tests(pg, tag):
    pg.evaluate("document.getElementById('asir').scrollIntoView({behavior:'instant'})")
    pg.wait_for_timeout(150)
    pg.locator('#sopen').click(); pg.wait_for_timeout(150)
    st = pg.evaluate("({form:!document.getElementById('sform').hidden,chips:document.getElementById('chips').hidden,btn:document.getElementById('sopen').hidden,focus:document.activeElement.id,exp:document.getElementById('sopen').getAttribute('aria-expanded')})")
    ok('%s search opens with the cursor in the box' % tag, st == {'form': True, 'chips': True, 'btn': True, 'focus': 'q', 'exp': 'true'}, st)
    barh = pg.evaluate("document.getElementById('bar').offsetHeight")
    for q in ('مانجا', 'مانجو', 'شاي', 'عصير', 'لاتية', 'ايس كوفي', 'افتر 8', 'افتر ٨', 'أناناس', 'ميكاتو', 'شوكليت', 'فروله', 'بوبا', 'شيشه', 'سخن', 'موكا', 'ماتشا لاتيه', '  كولا  ', 'LATTE', 'م'):
        pg.locator('#q').fill(q); pg.wait_for_timeout(120)
        vis = set(pg.evaluate(VISIBLE)); want = expect(q)
        st = pg.evaluate("""()=>({found:document.getElementById('found').hidden?'':document.getElementById('found').textContent,none:!document.getElementById('none').hidden,
            emptySub:[...document.querySelectorAll('.sub')].filter(h=>!h.hidden&&h.offsetParent&&!h.nextElementSibling.querySelector('.it:not([hidden])')).length,
            emptySec:[...document.querySelectorAll('.sec')].filter(s=>!s.hidden&&!s.querySelector('.it:not([hidden])')).length,
            top:document.getElementById('menu').getBoundingClientRect().top})""")
        ok('%s search "%s": shows exactly the matching items (%d)' % (tag, q, len(want)), vis == want, (sorted(vis ^ want))[:8])
        if want:
            ok('%s search "%s": count line' % (tag, q), st['found'] == 'لقينا ' + kinds(len(want)) and not st['none'], st)
            ok('%s search "%s": no empty heading left' % (tag, q), st['emptySub'] == 0 and st['emptySec'] == 0, st)
            ok('%s search "%s": results start right under the bar' % (tag, q), abs(st['top'] - barh) <= 2 or pg.evaluate("innerHeight+scrollY>=document.documentElement.scrollHeight-4"), st)
        else:
            ok('%s search "%s": says nothing found' % (tag, q), st['found'] == '' and st['none'], st)
    mango = {i for i in ORDER if 'مانجا' in EXP[i][0] or 'مانجو' in EXP[i][0]}
    ok('%s search finds both spellings of mango' % tag, expect('مانجا') == mango and expect('مانجو') == mango and len(mango) == 10, sorted(mango))
    ok('%s searching juice shows the whole juice section' % tag, expect('عصير') == set(SEC_IDS['asir']))
    pg.locator('#q').fill('مانجا'); pg.wait_for_timeout(120)
    pg.screenshot(path=os.path.join(SHOTS, '%s_search.png' % tag))
    # open and add from the results
    pg.locator('.it[data-id="24"] .row').click(); settle(pg); pg.wait_for_timeout(450)
    pg.locator('.it[data-id="24"] [data-add]').click(); pg.wait_for_timeout(300)
    ok('%s adding from search results works' % tag, pg.evaluate(BAR)['ot'] == ar(EXP[24][1]) + ' جنيه')
    pg.locator('.it[data-id="24"] [data-dec]').click(); pg.wait_for_timeout(200)
    # nothing found, then clear
    pg.locator('#q').fill('بيتزا'); pg.wait_for_timeout(150)
    ok('%s nothing-found message with a clear button' % tag, pg.evaluate("!document.getElementById('none').hidden&&document.getElementById('found').hidden") and pg.evaluate(VISIBLE) == [] and hit(pg, '#noneclear'))
    pg.screenshot(path=os.path.join(SHOTS, '%s_none.png' % tag))
    pg.locator('#noneclear').click(); pg.wait_for_timeout(150)
    ok('%s clear search shows everything again and keeps the box ready' % tag, pg.evaluate(VISIBLE) == ORDER and pg.evaluate("document.getElementById('q').value===''&&document.activeElement.id==='q'&&document.getElementById('none').hidden&&document.getElementById('found').hidden"))
    # cancel button
    pg.locator('#q').fill('قهوة'); pg.wait_for_timeout(120)
    pg.locator('#sclose').click(); pg.wait_for_timeout(200)
    st = pg.evaluate("({form:document.getElementById('sform').hidden,chips:!document.getElementById('chips').hidden,btn:!document.getElementById('sopen').hidden,focus:document.activeElement.id,q:document.getElementById('q').value,exp:document.getElementById('sopen').getAttribute('aria-expanded')})")
    ok('%s cancel closes search and restores the sections' % tag, st == {'form': True, 'chips': True, 'btn': True, 'focus': 'sopen', 'q': '', 'exp': 'false'} and pg.evaluate(VISIBLE) == ORDER, st)
    ok('%s all headings back after cancel' % tag, pg.evaluate("[...document.querySelectorAll('.sub,.sec,.items')].every(e=>!e.hidden)"))
    # Escape and Enter
    pg.locator('#sopen').click(); pg.locator('#q').fill('شاي'); pg.wait_for_timeout(120)
    pg.keyboard.press('Enter'); pg.wait_for_timeout(150)
    ok('%s Enter keeps the results and does not reload' % tag, set(pg.evaluate(VISIBLE)) == expect('شاي') and pg.evaluate("document.getElementById('q').value") == 'شاي')
    pg.locator('#q').focus(); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    ok('%s Escape closes search' % tag, pg.evaluate("document.getElementById('sform').hidden") and pg.evaluate(VISIBLE) == ORDER)
    pg.evaluate("document.querySelectorAll('.it.open .row').forEach(r=>r.click())")
    pg.wait_for_timeout(350)


def all_rows_test(pg, tag):
    """Every one of the 211 rows: open it, add it, plus, minus."""
    pg.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    out = pg.evaluate("""async()=>{const sleep=ms=>new Promise(r=>setTimeout(r,ms)),out=[];
      for(const li of document.querySelectorAll('.it')){const row=li.querySelector('.row');row.click();await sleep(15);
        const more=li.querySelector('.more'),img=more&&more.querySelector('img.ph'),add=more&&more.querySelector('[data-add]');
        const o={id:+li.dataset.id,open:li.classList.contains('open')&&row.getAttribute('aria-expanded')==='true',opens:document.querySelectorAll('.it.open').length,img:img?img.getAttribute('src'):'',add:!!add};
        if(add)add.click();await sleep(5);o.b1=(li.querySelector('.q')||{}).textContent||'';
        const inc=li.querySelector('[data-inc]');if(inc)inc.click();await sleep(5);o.b2=(li.querySelector('.q')||{}).textContent||'';
        const dec=li.querySelector('[data-dec]');if(dec)dec.click();await sleep(5);o.b3=(li.querySelector('.q')||{}).textContent||'';o.label=(li.querySelector('.inord span')||{}).textContent||'';
        out.push(o)}
      return out}""")
    bad = [o for o in out if not (o['open'] and o['opens'] == 1 and o['add'] and o['b1'] == '×١' and o['b2'] == '×٢' and o['b3'] == '×١' and o['label'] == 'في طلبك')]
    ok('%s all 211 rows open, add, plus and minus' % tag, len(out) == 211 and not bad, bad[:4])
    bad = [o for o in out if o['img'] != ('img/%d.webp' % o['id'] if o['id'] not in (216, 217, 218, 219, 220, 221, 222, 223, 224) else '')]
    ok('%s all rows point at their own photo' % tag, not bad, bad[:4])
    pg.wait_for_load_state('networkidle'); pg.wait_for_timeout(300)
    imgs = pg.evaluate("[...document.querySelectorAll('img.ph')].map(i=>i.complete&&i.naturalWidth>0)")
    ok('%s all 202 large photos load' % tag, len(imgs) == 202 and all(imgs), (len(imgs), imgs.count(False)))
    wrong = pg.evaluate("[...document.querySelectorAll('img.ph')].filter(i=>i.naturalWidth!==+i.getAttribute('width')||i.naturalHeight!==+i.getAttribute('height')).map(i=>i.getAttribute('src'))")
    ok('%s every photo file has the pixel size the page expects' % tag, not wrong, wrong[:5])
    bar = pg.evaluate(BAR)
    ok('%s whole menu in the order: 211 pieces, total = sum of all prices (%d)' % (tag, TOTAL), bar['oc'] == pieces(211) and bar['ot'] == ar(TOTAL) + ' جنيه', bar)
    pg.locator('#obar').click(); pg.wait_for_timeout(300)
    lines = pg.evaluate("[...document.querySelectorAll('#ol li')].map(li=>[li.querySelector('.ln').firstChild.textContent,li.querySelector('.lt').textContent])")
    ok('%s order lists all 211 in menu order with their prices' % tag, lines == [[EXP[i][0], ar(EXP[i][1])] for i in ORDER], len(lines))
    st = pg.evaluate("""()=>{const d=document.getElementById('ord'),l=document.getElementById('ol'),r=d.getBoundingClientRect(),f=document.getElementById('of').getBoundingClientRect();
        return {fits:r.top>=-0.5&&r.bottom<=innerHeight+0.5,scrolls:l.scrollHeight>l.clientHeight+10,foot:f.bottom<=innerHeight+0.5&&f.top>r.top}}""")
    ok('%s a very long order scrolls inside the sheet, total stays on screen' % tag, st['fits'] and st['scrolls'] and st['foot'], st)
    settle(pg, quiet=400, limit=8000)
    pg.screenshot(path=os.path.join(SHOTS, '%s_long.png' % tag))
    n = pg.evaluate("""async()=>{const sleep=ms=>new Promise(r=>setTimeout(r,ms));let n=0;for(;;){const b=document.querySelector('#ol [data-dec]');if(!b)break;b.click();n++;await sleep(2)}return n}""")
    bar = pg.evaluate(BAR)
    ok('%s minus on every order line empties it' % tag, n == 211 and bar['hidden'] and pg.evaluate("!document.getElementById('oempty').hidden&&document.querySelectorAll('.q').length===0"), (n, bar))
    pg.locator('#ordx').click(); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelectorAll('.it.open .row').forEach(r=>r.click())")
    pg.wait_for_timeout(350)


def keyboard_tests(b, errs):
    print('== keyboard', flush=True)
    cx, pg = new_page(b, 1280, 820, errs)
    load(pg)
    pg.keyboard.press('Tab')
    st = pg.evaluate("({chip:document.activeElement.dataset.sec,style:getComputedStyle(document.activeElement).outlineStyle,width:getComputedStyle(document.activeElement).outlineWidth})")
    ok('Tab lands on the first chip with a visible focus ring', st == {'chip': 'qahwa', 'style': 'solid', 'width': '3px'}, st)
    pg.keyboard.press('Enter'); settle(pg); pg.wait_for_timeout(300)
    ok('Enter on a chip scrolls to its section', pg.evaluate("Math.abs(document.getElementById('qahwa').getBoundingClientRect().top-document.getElementById('bar').offsetHeight)<=16"))
    for _ in range(9):
        pg.keyboard.press('Tab')
    ok('Tab reaches the search button after the chips', pg.evaluate("document.activeElement.id") == 'sopen')
    pg.keyboard.press('Tab')
    ok('next Tab is the first menu row', pg.evaluate("document.activeElement.classList.contains('row')&&document.activeElement.parentNode.dataset.id") == '1')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(450)
    ok('Enter opens the row', pg.evaluate("document.querySelector('.it[data-id=\"1\"]').classList.contains('open')"))
    pg.keyboard.press('Tab')
    ok('Tab goes into the opened row to the add button', pg.evaluate("document.activeElement.dataset.add") == '1')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(250)
    ok('Enter adds and focus moves to plus', pg.evaluate("document.activeElement.dataset.inc") == '1' and pg.evaluate(BAR)['oc'] == 'حاجة واحدة')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(150)
    ok('Enter on plus adds one and keeps focus on plus', pg.evaluate("document.activeElement.dataset.inc") == '1' and pg.evaluate(BAR)['oc'] == 'حاجتين')
    pg.keyboard.press('Shift+Tab')
    ok('Shift+Tab reaches minus', pg.evaluate("document.activeElement.dataset.dec") == '1')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(150)
    ok('focus stays on minus after removing one', pg.evaluate("document.activeElement.dataset.dec") == '1')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(200)
    ok('removing the last one puts focus on the add button', pg.evaluate("document.activeElement.dataset.add") == '1' and pg.evaluate(BAR)['hidden'])
    pg.keyboard.press('Enter'); pg.wait_for_timeout(200)
    pg.focus('#obar'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    ok('Enter on the order bar opens the order with focus inside', pg.evaluate("document.getElementById('ord').open&&document.getElementById('ord').contains(document.activeElement)"))
    for _ in range(12):
        pg.keyboard.press('Tab')
    ok('Tab stays inside the open order', pg.evaluate("document.getElementById('ord').contains(document.activeElement)||document.activeElement===document.body"))
    pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
    ok('Escape closes it and returns focus to the order bar', pg.evaluate("!document.getElementById('ord').open&&document.activeElement.id==='obar'"))
    ok('closed rows cannot be tabbed into', pg.evaluate("[...document.querySelectorAll('.it:not(.open) .more')].every(m=>m.inert)"))
    cx.close()


def edge_tests(b, errs):
    print('== edge cases', flush=True)
    # a fresh visit starts empty
    cx, pg = new_page(b, 390, 844, errs, touch=True); load(pg)
    ok('a fresh visit has no order', pg.evaluate(BAR)['hidden'])
    cx.close()
    # damaged or foreign saved data is ignored
    for label, val, want in (('broken text', '{bad', None), ('wrong shape', '[1,2]', None),
                             ('mixed junk', '{"9":2,"99999":3,"10":-1,"11":1.5,"12":1000,"1":"2","91":1}', ('حاجتين', ar(EXP[9][1] * 2) + ' جنيه'))):
        e2 = []
        cx, pg = new_page(b, 390, 844, e2, touch=True)
        cx.add_init_script("try{sessionStorage.setItem('qahwa-baladi-order',%r)}catch(e){}" % val)
        load(pg)
        bar = pg.evaluate(BAR)
        ok('saved order with %s: page still works' % label, not e2 and ((bar['hidden']) if want is None else (bar['oc'], bar['ot']) == want), (e2, bar))
        cx.close()
    # storage blocked entirely
    e2 = []
    cx, pg = new_page(b, 390, 844, e2, touch=True)
    cx.add_init_script("Object.defineProperty(window,'sessionStorage',{get(){throw new Error('blocked')}})")
    load(pg)
    pg.locator('.it[data-id="1"] .row').click(); pg.wait_for_timeout(450)
    pg.locator('.it[data-id="1"] [data-add]').click(); pg.wait_for_timeout(250)
    ok('with storage blocked the order still works for the visit', not e2 and pg.evaluate(BAR)['oc'] == 'حاجة واحدة', e2)
    cx.close()
    # reduced motion
    cx, pg = new_page(b, 390, 844, errs, touch=True, reduced_motion='reduce'); load(pg)
    pg.locator('.it[data-id="3"] .row').click(); pg.wait_for_timeout(200)
    ok('reduced motion: opens at once, no animation', pg.evaluate("document.querySelector('.it[data-id=\"3\"]').classList.contains('open')&&getComputedStyle(document.querySelector('.it[data-id=\"3\"] .more')).transitionDuration==='0s'&&getComputedStyle(document.documentElement).scrollBehavior==='auto'"))
    cx.close()
    # scripts off: the menu is still a complete, readable menu
    cx, pg = new_page(b, 390, 844, errs, touch=True, java_script_enabled=False)
    pg.goto(URL); pg.wait_for_load_state('networkidle')
    ok('scripts off: all 211 rows with names and prices', pg.locator('.it').count() == 211 and pg.locator('.it .pr').first.inner_text() == ar(EXP[ORDER[0]][1]))
    ok('scripts off: search button hidden, no order bar', not pg.locator('#sopen').is_visible() and not pg.locator('#obar').is_visible())
    pg.locator('.chip[data-sec="shisha"]').click(); pg.wait_for_timeout(2200)
    box = pg.locator('#shisha').bounding_box(); barb = pg.locator('#bar').bounding_box()
    ok('scripts off: chips still jump to sections, below the bar', box and barb and box['y'] >= barb['y'] + barb['height'] - 2 and box['y'] <= barb['y'] + barb['height'] + 16, (box, barb))
    cx.close()
    # desktop: wide layout
    cx, pg = new_page(b, 1280, 820, errs); load(pg)
    cols = pg.evaluate("new Set([...document.querySelectorAll('#qahwa .items')[1].querySelectorAll('.row')].map(r=>Math.round(r.getBoundingClientRect().left))).size")
    ok('desktop: three columns', cols == 3, cols)
    before = pg.evaluate("[...document.querySelectorAll('#qahwa .items')[1].querySelectorAll('.it')].map(li=>{const r=li.querySelector('.row').getBoundingClientRect();return [+li.dataset.id,Math.round(r.left),Math.round(r.top+scrollY),Math.round(r.height)]})")
    for i in (4, 5, 6, 221, 101):   # first, middle and last column, plus the lone item on the last line
        sel = '.it[data-id="%d"]' % i
        pg.evaluate("(s)=>document.querySelector(s+' .row').scrollIntoView({block:'center',behavior:'instant'})", sel)
        pg.locator(sel + ' .row').click(); settle(pg); pg.wait_for_timeout(500)
        st = pg.evaluate("""(s)=>{const li=document.querySelector(s),row=li.querySelector('.row').getBoundingClientRect(),m=li.querySelector('.more').getBoundingClientRect(),g=li.parentNode.getBoundingClientRect(),
            img=li.querySelector('img.ph'),cap=li.querySelector('.cap'),add=li.querySelector('[data-add]').getBoundingClientRect();
            return {full:m.left>=g.left-1&&m.right<=g.right+1&&m.left<=row.left+row.width/2&&m.right>=row.left+row.width/2&&m.width>=150&&m.width<=g.width*0.75,under:m.top>=row.bottom,cap:cap.querySelector('b').textContent+'|'+cap.querySelector('span').textContent,capShown:getComputedStyle(cap).display!=='none',
                    imgIn:!img||(img.getBoundingClientRect().left>=m.left&&img.getBoundingClientRect().right<=m.right&&img.getBoundingClientRect().bottom<=m.bottom+0.5),addIn:add.left>=m.left&&add.right<=m.right&&add.bottom<=m.bottom,
                    rows:[...li.parentNode.querySelectorAll('.it')].map(x=>{const r=x.querySelector('.row').getBoundingClientRect();return [+x.dataset.id,Math.round(r.left),Math.round(r.top+scrollY),Math.round(r.height),r.bottom<=m.top+0.5,r.top>=m.bottom-0.5]})}}""", sel)
        ok('desktop item %d: opens as a card on its own line, inside the grid, under its own column' % i, st['full'] and st['under'] and st['imgIn'] and st['addIn'], st)
        ok('desktop item %d: band names the item and its price' % i, st['capShown'] and st['cap'] == EXP[i][0] + '|' + ar(EXP[i][1]) + ' جنيه', st['cap'])
        mine = [r for r in before if r[0] == i][0]
        same_line = [r[0] for r in before if r[2] == mine[2]]
        moved = [(a, b_) for a, b_ in zip(before, st['rows']) if a[1] != b_[1] or a[3] != b_[3] or (a[0] in same_line or a[2] < mine[2]) and a[2] != b_[2]]
        ok('desktop item %d: no item changes column or size, and its own line stays put' % i, not moved, moved[:3])
        split = all((r[4] if b0[2] <= mine[2] else r[5]) for b0, r in zip(before, st['rows']))
        ok('desktop item %d: nothing is covered - earlier lines above the band, later lines below it' % i, split, st['rows'][:4])
        if i == 4:
            pg.screenshot(path=os.path.join(SHOTS, 'd_open.png'))
    pg.keyboard.press('Tab'); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    after = pg.evaluate("[...document.querySelectorAll('#qahwa .items')[1].querySelectorAll('.it')].map(li=>{const r=li.querySelector('.row').getBoundingClientRect();return [+li.dataset.id,Math.round(r.left),Math.round(r.top+scrollY),Math.round(r.height)]})")
    ok('desktop: Escape closes the band, focus returns to its row, the grid is back as it was', after == before and pg.evaluate("document.querySelectorAll('.it.open').length===0&&document.activeElement===document.querySelector('.it[data-id=\"101\"] .row')"), (after[:2], before[:2]))
    pg.locator('.it[data-id="4"] .row').click(); pg.wait_for_timeout(450)
    pg.locator('.it[data-id="4"] [data-add]').click(); pg.wait_for_timeout(300)
    pg.locator('#obar').click(); pg.wait_for_timeout(300)
    st = pg.evaluate("(()=>{const r=document.getElementById('ord').getBoundingClientRect();return {centered:Math.abs((r.left+r.right)/2-innerWidth/2)<2&&Math.abs((r.top+r.bottom)/2-innerHeight/2)<2,w:r.width}})()")
    ok('desktop: the order opens as a centred card', st['centered'] and st['w'] <= 560, st)
    pg.screenshot(path=os.path.join(SHOTS, 'd_order.png'))
    cx.close()
    # tablet: two columns behave the same way
    cx, pg = new_page(b, 820, 1180, errs, touch=True); load(pg)
    pg.evaluate("document.querySelector('.it[data-id=\"26\"] .row').scrollIntoView({block:'center',behavior:'instant'})")
    pg.locator('.it[data-id="26"] .row').click(); settle(pg); pg.wait_for_timeout(500)
    st = pg.evaluate("""()=>{const li=document.querySelector('.it[data-id="26"]'),m=li.querySelector('.more').getBoundingClientRect(),g=li.parentNode.getBoundingClientRect();
        const row=li.querySelector('.row').getBoundingClientRect();
        return {cols:new Set([...li.parentNode.querySelectorAll('.row')].map(r=>Math.round(r.getBoundingClientRect().left))).size,full:m.left>=g.left-1&&m.right<=g.right+1&&m.left<=row.left+row.width/2&&m.right>=row.left+row.width/2&&m.top>=row.bottom}}""")
    ok('tablet: two columns, the opened card sits under its own column', st == {'cols': 2, 'full': True}, st)
    pg.screenshot(path=os.path.join(SHOTS, 't_open.png'))
    cx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    errs = []
    t0 = time.time()
    data_tests(b, errs)
    layout_tests(b, errs)
    for tag, w, h, touch in (('phone', 390, 844, True), ('small', 320, 568, True), ('desktop', 1280, 820, False)):
        print('== %s' % tag, flush=True)
        cx, pg = new_page(b, w, h, errs, touch=touch)
        load(pg)
        chips_tests(pg, tag)
        row_tests(pg, tag)
        order_tests(pg, tag)
        search_tests(pg, tag)
        all_rows_test(pg, tag)
        ok('%s nothing left over at the end' % tag, pg.evaluate(BAR)['hidden'] and pg.evaluate(VISIBLE) == ORDER and pg.evaluate("document.querySelectorAll('.it.open').length") == 0)
        cx.close()
    keyboard_tests(b, errs)
    edge_tests(b, errs)
    ok('no console errors, failed requests or HTTP errors in any run', not errs, errs[:6])
    b.close()
good = sum(1 for g, _ in R if g)
print('\n%d OK / %d BAD   (%.0fs)   %s' % (good, len(R) - good, time.time() - t0, URL))
for g, n in R:
    if not g:
        print('BAD:', n)
