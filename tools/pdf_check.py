"""Checks that every PDF the app makes is really created and can be kept — on an iPhone and on a computer.

    python3 tools/pdf_check.py [--old <git-ref>]   → prints PASS

* Uses the demo data (tools/make_demo.py, fake backend) and the REAL html2canvas 1.4.1 + jsPDF 2.5.1 — the exact versions
  the app loads from cdnjs. When cdnjs cannot be reached (cloud sessions), the same files are taken from the npm registry.
* iPhone rule (Safari, and apps added to the Home Screen): the Share sheet opens only while the tap is being handled —
  not after the PDF has been worked out (WebKit does not carry the tap over to promises / image loading), and a Home
  Screen app cannot download at all. The check records, for every share, how long after the tap it was asked for; it
  must be inside the tap (< 100 ms; the app asks at 0 ms).
* Every PDF is opened with pypdf: one page, an image inside, sensible size.
* --old <ref> runs the same iPhone check on an older version (e.g. HEAD) to show the problem it had.
"""
import asyncio, base64, io, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB_FILES = {
    'html2canvas.min.js': ('html2canvas', '1.4.1', 'package/dist/html2canvas.min.js'),
    'jspdf.umd.min.js': ('jspdf', '2.5.1', 'package/dist/jspdf.umd.min.js'),
}


def get_libs(tmp):
    """the two libraries, from the npm registry (same files as cdnjs)"""
    out = {}
    for fname, (pkg, ver, inner) in LIB_FILES.items():
        d = pathlib.Path(tmp) / pkg
        d.mkdir(exist_ok=True)
        subprocess.run(['npm', 'pack', f'{pkg}@{ver}', '--silent'], cwd=d, check=True, capture_output=True)
        tgz = next(d.glob('*.tgz'))
        subprocess.run(['tar', '-xzf', tgz.name], cwd=d, check=True)
        out[fname] = (d / inner).read_bytes()
    return out


def build_demo(src_root, out):
    subprocess.run([sys.executable, str(pathlib.Path(src_root) / 'tools/make_demo.py'), str(out)], check=True, capture_output=True)


INIT = """
window.__shares = []; window.__lastTap = 0;
document.addEventListener('click', () => { window.__lastTap = performance.now(); }, true);
navigator.canShare = d => !!(d && d.files && d.files.length);
navigator.share = d => {
  const after = Math.round(performance.now() - window.__lastTap);
  const active = navigator.userActivation ? navigator.userActivation.isActive : null;
  const f = d.files[0];
  return f.arrayBuffer().then(b => {
    let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    window.__shares.push({after, active, name: f.name, type: f.type, size: f.size, text: d.text || '', b64: btoa(s)});
  });
};
"""


def check_pdf(data, label):
    from pypdf import PdfReader
    assert data[:5] == b'%PDF-', (label, data[:20])
    r = PdfReader(io.BytesIO(data))
    assert len(r.pages) == 1, (label, 'pages', len(r.pages))
    imgs = list(r.pages[0].images)
    assert imgs, (label, 'no image')
    w, h = r.pages[0].mediabox.width, r.pages[0].mediabox.height
    assert abs(float(w) - 419.53) < 1 and float(h) >= 595, (label, w, h)
    assert len(data) > 30000, (label, 'too small', len(data))
    return f'{len(data) // 1024} KB, 1 page {float(w):.0f}×{float(h):.0f} pt, image {imgs[0].image.size[0]}×{imgs[0].image.size[1]}'


async def run(demo, libs, iphone=True, expect_tap=True):
    from playwright.async_api import async_playwright
    results = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(**p.devices['iPhone 13']) if iphone else await b.new_context(viewport={'width': 1200, 'height': 900}, accept_downloads=True)
        if iphone:
            await ctx.add_init_script(INIT)

        async def lib_route(route):
            name = route.request.url.rsplit('/', 1)[-1]
            await route.fulfill(status=200, content_type='application/javascript', body=libs[name])
        await ctx.route('**/cdnjs.cloudflare.com/**', lib_route)
        pg = await ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + str(demo))
        await pg.wait_for_selector('#tabs:not([hidden])')
        await pg.evaluate('window.__demoPdfPreview = false')

        async def as_user(lid):
            await pg.click(f'[data-demo="{lid}"]')
            await pg.wait_for_timeout(600)
            await pg.evaluate('window.__demoPdfPreview = false')

        async def close_sheets():
            for _ in range(3):
                btn = await pg.query_selector('#sheet [data-act="sheet-close"]')
                if not btn: break
                await btn.click(); await pg.wait_for_timeout(150)

        async def take(label, click_sel, prefix):
            """tap the PDF button, then keep the PDF (iPhone: the ready sheet's Share button; computer: download)"""
            if iphone:
                n0 = await pg.evaluate('window.__shares.length')
                await pg.click(click_sel)
                if expect_tap:
                    await pg.wait_for_selector('#sheet [data-act="pdf-share"]', timeout=30000)
                    href = await pg.get_attribute('#sheet a[data-act="pdf-dl"]', 'href')
                    assert href and href.startswith('blob:'), href
                    await pg.wait_for_timeout(300)
                    await pg.click('#sheet [data-act="pdf-share"]')
                await pg.wait_for_function(f'window.__shares.length > {n0}', timeout=30000)
                sh = (await pg.evaluate('window.__shares'))[-1]
                data = base64.b64decode(sh['b64'])
                ok_tap = sh['after'] < 100 and sh['active'] is not False   # inside the tap itself: Safari does not carry a tap over to work that finishes later
                info = check_pdf(data, label)
                assert sh['type'] == 'application/pdf' and (sh['name'].startswith(prefix) or not expect_tap), sh['name']
                results.append((label, sh['name'], info, sh['after'], ok_tap))
                await close_sheets()
            else:
                async with pg.expect_download(timeout=30000) as dl:
                    await pg.click(click_sel)
                d = await dl.value
                path = await d.path()
                data = pathlib.Path(path).read_bytes()
                info = check_pdf(data, label)
                assert d.suggested_filename.startswith(prefix), d.suggested_filename
                results.append((label, d.suggested_filename, info, None, True))
                await close_sheets()
            await pg.wait_for_timeout(300)

        # factory (iPhone users): dispatch slip + bill of a dispatched order of its own factory
        await as_user('factory-x3@demo')
        oid = await pg.evaluate("""Object.keys(__fake.store).filter(k => /^orders\\/[^/]+\\/factory\\/bill$/.test(k)).map(k => k.split('/')[1])
          .find(id => __fake.store['orders/' + id].factoryId === 'f_kk')""")
        assert oid, 'no dispatched KK order with a factory bill in the demo'
        await pg.evaluate("id => location.hash = '#/o/' + id", oid)
        await pg.wait_for_selector('[data-act="fpdf"]')
        await take('Factory · dispatch slip & bill', '[data-act="fpdf"]', 'Dispatch-Slip-Bill-')
        if iphone and expect_tap:   # a photo of the order: the same "ready" sheet, Share inside the tap → Save Image
            mid = await pg.evaluate("""Object.keys(__fake.store).filter(k => /^orders\\/[^/]+$/.test(k)).map(k => [k.split('/')[1], __fake.store[k]])
              .filter(([i, o]) => o.factoryVisible && o.factoryId === 'f_kk' && Object.keys(o.media || {}).length).map(x => x[0])[0]""")
            assert mid, 'no KK order with photos in the demo'
            await pg.evaluate("id => location.hash = '#/o/' + id", mid)
            await pg.wait_for_selector('.gal [data-act="media-dl"]')
            n0 = await pg.evaluate('window.__shares.length')
            await pg.click('.gal [data-act="media-dl"] >> nth=0')
            await pg.wait_for_selector('#sheet [data-act="pdf-share"]', timeout=15000)
            await pg.wait_for_timeout(300)
            await pg.click('#sheet [data-act="pdf-share"]')
            await pg.wait_for_function(f'window.__shares.length > {n0}', timeout=15000)
            sh = (await pg.evaluate('window.__shares'))[-1]
            assert sh['type'].startswith('image/') and sh['after'] < 100 and sh['size'] > 100, {k: sh[k] for k in ('name', 'type', 'size', 'after')}
            print(f"  ok  Factory · photo download on iPhone: {sh['name']} ({sh['type']}, {sh['size']} bytes) · Share asked {sh['after']} ms after the tap")
            await close_sheets()
        # store manager: client receipt (save, and for WhatsApp)
        await as_user('nishant-x2@demo')
        rid = await pg.evaluate("""Object.keys(__fake.store).filter(k => /^orders\\/[^/]+$/.test(k) && __fake.store[k].storeId === 's_rpr' && ['dispatched','received','delivered'].includes(__fake.store[k].status)).map(k => k.split('/')[1])[0]""")
        await pg.evaluate("id => location.hash = '#/o/' + id", rid)
        await pg.wait_for_selector('[data-act="pdf"]')
        await take('Store · client receipt (save)', '[data-act="pdf"]', 'Deeva-')
        await take('Store · client receipt (WhatsApp)', '[data-act="pdf-wa"]', 'Deeva-')
        # Shine Plan: enrolment form, payment receipt, statement
        await pg.evaluate("location.hash = '#/crm/m/sp1'")
        await pg.wait_for_selector('#sp-ledger')
        await take('Shine · enrolment form', '[data-act="sp-pdf"][data-kind="enrol"][data-wa="0"]', 'Deeva-Shine-Enrolment-')
        await take('Shine · payment receipt', '#sp-ledger [data-act="sp-pdf"][data-kind="receipt"][data-wa="0"]', 'Deeva-Shine-Receipt-')
        await take('Shine · statement', '[data-act="sp-pdf"][data-kind="stmt"][data-wa="0"]', 'Deeva-Shine-Statement-')
        await take('Shine · receipt to WhatsApp', '#sp-ledger [data-act="sp-pdf"][data-kind="receipt"][data-wa="1"]', 'Deeva-Shine-Receipt-')
        # admin: the same factory bill from the office
        await as_user('mayuresh@demo')
        await pg.evaluate("id => location.hash = '#/o/' + id", oid)
        await pg.wait_for_selector('[data-act="fpdf"]')
        await take('Admin · dispatch slip & bill', '[data-act="fpdf"]', 'Dispatch-Slip-Bill-')
        assert not errs, errs
        await b.close()
    return results


def show(title, res):
    print(title)
    for label, name, info, after, ok in res:
        tap = '' if after is None else (f' · Share asked {after} ms after the tap' + ('' if ok else '  ✗ after the tap had ended — iPhone Safari blocks this'))
        print(f"  {'ok ' if ok else 'BAD'} {label}: {name} — {info}{tap}")


async def main():
    tmp = tempfile.mkdtemp(prefix='pdfcheck-')
    libs = get_libs(tmp)
    if '--old' in sys.argv:
        ref = sys.argv[sys.argv.index('--old') + 1]
        old = pathlib.Path(tmp) / 'old'
        subprocess.run(['git', 'worktree', 'add', '--detach', str(old), ref], cwd=ROOT, check=True, capture_output=True)
        try:
            build_demo(old, pathlib.Path(tmp) / 'old.html')
            res = await run(pathlib.Path(tmp) / 'old.html', libs, iphone=True, expect_tap=False)
            show(f'iPhone, version {ref} (before):', res)
        finally:
            subprocess.run(['git', 'worktree', 'remove', '--force', str(old)], cwd=ROOT, capture_output=True)
    demo = pathlib.Path(tmp) / 'demo.html'
    build_demo(ROOT, demo)
    res = await run(demo, libs, iphone=True)
    show('iPhone (now):', res)
    assert all(r[4] for r in res), 'a share was asked for too late'
    res2 = await run(demo, libs, iphone=False)
    show('Computer browser (download):', res2)
    print('PASS')


if __name__ == '__main__':
    asyncio.run(main())
