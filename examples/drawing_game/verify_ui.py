"""Drive a real browser canvas; --live authorizes exactly two Jev requests."""
import argparse
import base64
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--browser', default='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    responses = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.browser)
        page = browser.new_page(viewport={'width': 1280, 'height': 960}, device_scale_factor=1)
        page_errors = []
        calls = []
        page.on('pageerror', lambda e: page_errors.append(str(e)))
        def record(request):
            assert 'authorization' not in request.headers, 'Browser must never hold API authorization.'
            if request.url.endswith('/api/decide'):
                calls.append(request.url)
        page.on('request', record)
        page.goto(args.url)
        page.locator('#target').wait_for(state='visible')
        expect(page.locator("#target")).to_be_enabled()
        assert page.locator('#submit').is_disabled()
        page.select_option('#target', 'house')
        bounds = page.locator('#drawing').bounding_box()
        def line(points):
            def xy(point):
                return bounds['x']+point[0]*bounds['width']/640, bounds['y']+point[1]*bounds['height']/480
            page.mouse.move(*xy(points[0]))
            page.mouse.down()
            for point in points[1:]:
                page.mouse.move(*xy(point), steps=10)
            page.mouse.up()
        for points in [
            [(170,220),(320,100),(470,220),(170,220)],
            [(200,220),(200,390),(440,390),(440,220)],
            [(290,390),(290,295),(345,295),(345,390)],
            [(225,255),(265,255),(265,300),(225,300),(225,255)],
            [(370,255),(415,255),(415,300),(370,300),(370,255)],
        ]:
            line(points)
        assert page.locator('#submit').is_enabled()
        data = page.locator('#drawing').evaluate("c => c.toDataURL('image/png').split(',')[1]")
        (args.out/'browser-house.png').write_bytes(base64.b64decode(data))
        page.screenshot(path=str(args.out/'drawn.png'), full_page=True)
        if args.live:
            for target in ['house', 'cat']:
                page.select_option('#target', target)
                assert page.locator('#results .empty').count() == 1
                assert page.locator('#overlay').evaluate("c => !c.getContext('2d').getImageData(0,0,640,480).data.some(v=>v)")
                with page.expect_response(lambda r:r.url.endswith('/api/decide'), timeout=60000) as event:
                    page.locator('#submit').click()
                response = event.value
                assert response.status == 200, 'Real decision request failed.'
                body = response.json()
                responses.append({'target': target, 'response': body})
                (args.out/'live-responses.json').write_text(json.dumps(responses, indent=2)+'\n')
                expect(page.locator("#submit")).to_be_enabled()
                page.screenshot(path=str(args.out/(target+'.png')), full_page=True)
                shown = page.locator('#overlay').evaluate("c => c.getContext('2d').getImageData(0,0,640,480).data.some(v=>v)")
                assert shown == (body['capabilities']['box'] and body['answers']['present']['noul'] >= .5)
            assert len(calls) == 2
            assert responses[0]['response']['answers']['guess']['choice'] == 'house'
            assert responses[0]['response']['answers']['present']['noul'] >= .5
            assert responses[1]['response']['answers']['present']['noul'] < .5
        else:
            assert not calls
        page.locator('#clear').click()
        assert page.locator('#submit').is_disabled()
        page.locator('#upload').set_input_files(str(args.out/'browser-house.png'))
        expect(page.locator("#status")).to_contain_text("图片已在本机转正")
        assert page.locator('#submit').is_enabled()
        assert len(calls) == (2 if args.live else 0), 'Uploading must not invoke inference.'
        page.screenshot(path=str(args.out/'uploaded.png'), full_page=True)
        page.locator('#clear').click()
        page.set_viewport_size({'width':390, 'height':844})
        page.screenshot(path=str(args.out/'mobile.png'), full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile page overflows.'
        assert not page_errors, page_errors
        browser.close()
    summary = {'browser': args.browser, 'live_requests': len(calls), 'responses': responses,
               'checks': ['real pointer drawing', 'no automatic inference', 'browser has no authorization header',
                          *( ['changed target clears stale result and overlay', 'presence gates box display'] if args.live else []),
                          'clear disables submit', 'upload preview has no inference call', 'mobile has no horizontal overflow', 'no browser JS errors']}
    (args.out/'browser-results.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps({'live_requests': len(calls), 'out':str(args.out)}))


if __name__ == '__main__':
    main()
