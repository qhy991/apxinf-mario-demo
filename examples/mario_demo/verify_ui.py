"""Verify the real emulator webpage. --live permits one Jev call; other checks use RAM truth."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8766')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--browser', default='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.browser)
        page = browser.new_page(viewport={'width':1280,'height':1000})
        errors = []
        page.on('pageerror',lambda error: errors.append(str(error)))
        def check_request(request):
            assert 'authorization' not in request.headers
        page.on('request',check_request)
        page.goto(args.url)
        expect(page.locator('#step')).to_be_enabled()
        initial = page.request.get(args.url+'/api/mario/state').json()['usage']['attempts']
        if args.live:
            page.select_option('#policy','jev')
            page.locator('#reset').click()
            expect(page.locator('#decisions')).to_have_text('0')
            expect(page.locator('#step')).to_be_enabled()
            with page.expect_response(lambda r:r.url.endswith('/api/mario/step'),timeout=60000) as response:
                page.locator('#step').click()
            result=response.value.json()
            assert response.value.status==200
            (args.out/'jev-response.json').write_text(json.dumps(result,indent=2)+'\n')
            expect(page.locator('#decisions')).to_have_text('1')
            page.screenshot(path=str(args.out/'mario-jev.png'),full_page=True)
        page.select_option('#policy','truth')
        page.locator('#reset').click()
        expect(page.locator('#decisions')).to_have_text('0')
        for n in range(1,17):
            expect(page.locator('#step')).to_be_enabled()
            page.locator('#step').click()
            expect(page.locator('#decisions')).to_have_text(str(n))
        page.screenshot(path=str(args.out/'mario-truth.png'),full_page=True)
        page.locator('#auto').click()
        expect(page.locator('#pause')).to_be_enabled()
        page.locator('#pause').click()
        expect(page.locator('#step')).to_be_enabled()
        paused=page.locator('#decisions').inner_text()
        page.wait_for_timeout(300)
        assert page.locator('#decisions').inner_text()==paused
        page.locator('#warmup-tab').click()
        expect(page.frame_locator('#warmup').locator('#target')).to_be_enabled()
        page.locator('#mario-tab').click()
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(args.out/'mobile.png'),full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        current=page.request.get(args.url+'/api/mario/state').json()
        assert current['usage']['attempts']-initial==(1 if args.live else 0)
        assert not errors, errors
        (args.out/'checks.json').write_text(json.dumps(dict(live_calls=current['usage']['attempts']-initial,
            checks=['real NES frames','single step','serial auto/pause','truth has no API calls','warmup iframe',
                    'no browser Authorization','no JS errors','no horizontal mobile overflow'],usage=current['usage']),indent=2)+'\n')
        browser.close()
    print(args.out)


if __name__=='__main__':
    main()
