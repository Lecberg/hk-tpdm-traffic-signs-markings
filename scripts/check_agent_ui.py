"""Offline Playwright check of the full-page Docker Assistant tab.

Uses a deterministic tool-calling model, the real catalog/map data and a
disposable local server. Does not read API keys or make model requests.
"""

import json
import re
import threading
from pathlib import Path

from flask import jsonify, send_from_directory
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import WSGIRequestHandler, make_server

from svg2dxf.server import create_app


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(WSGIRequestHandler):
    def log_request(self, code='-', size='-'):
        pass


class OfflineModel:
    """Calls the agent's tools the way a model would, one step at a time,
    reading each result before choosing the next call."""

    PLACES = ('tuen mun', 'mong kok', 'tsim sha tsui')

    def complete(self, messages, tools, timeout, final=False):
        last_user = max(i for i, m in enumerate(messages) if m['role'] == 'user')
        text = messages[last_user]['content'].lower()
        done = [json.loads(m['content']) for m in messages[last_user:] if m['role'] == 'tool']

        def call(*calls):
            return {"content": "", "tool_calls": [
                {"id": f"c{len(done)}_{i}", "name": name, "arguments": json.dumps(args)}
                for i, (name, args) in enumerate(calls)]}

        def say(reply):
            return {"content": reply, "tool_calls": []}

        if 'rm1001' in text:
            return call(('search_signs', {"query": "RM1001", "category": "RM"})) if not done else \
                say('RM_1001 is a road-marking drawing.')
        if 'kilometre' in text:
            current = re.search(r'place_id "current" = .*?, radius ([\d.]+) km, (?:sign (TS_\d+[A-Z]?))?',
                                messages[0]['content'])
            radius = 1
            if not done:
                return call(('find_nearby_signs', {"place_id": "current", "radius_km": radius,
                                                   "code": current.group(2) or ""}))
            return say(f"Found {done[-1]['matched_total']} surveyed records within {radius:g} km.")
        names = sorted((n for n in self.PLACES if n in text), key=text.index)
        steps = ([('search_signs', {"query": "Stop", "category": "TS"})] if 'stop' in text else []) + \
            [('resolve_place', {"query": n.title()}) for n in names]
        if len(done) < len(steps):
            return call(steps[len(done)])
        counts = [r for r in done if 'matched_total' in r and 'place_id' in r and 'radius_km' in r]
        if not counts:
            ids = [r['place_id'] for r in done if 'place_id' in r]
            radius = 0.5
            return call(*[('find_nearby_signs', {"place_id": pid, "radius_km": radius,
                                                 "code": "TS101" if 'stop' in text else ""}) for pid in ids])
        return say(' '.join(f"{r['place']} has {r['matched_total']} surveyed records." for r in counts))


def route_outside(route):
    url = route.request.url
    if url.startswith('http://localhost') or url.startswith('http://127.0.0.1'):
        route.continue_()
    else:
        route.abort()   # tiles and place search: keep the check offline


def main():
    errors = []
    output = ROOT / 'tmp'
    output.mkdir(exist_ok=True)
    app = create_app(provider=OfflineModel())

    @app.get('/runtime-config.json')
    def runtime():
        return jsonify(api_enabled=True, api_version=1)

    @app.get('/')
    def index():
        return send_from_directory(ROOT / 'site', 'index.html')

    @app.get('/<path:path>')
    def assets(path):
        return send_from_directory(ROOT / 'site', path)

    server = make_server('127.0.0.1', 0, app, threaded=True, request_handler=QuietHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://localhost:{server.server_port}'
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            context.route('**/*', route_outside)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))

            # Map page shows the Assistant nav tab, no assistant side panel by default,
            # and offers an "Ask in Assistant tab" suggestion in its search box.
            page.goto(base + '/map.html')
            page.wait_for_load_state('networkidle')
            expect(page.locator('.section-nav a[href="assistant.html"]')).to_be_visible()
            expect(page.locator('#map-panel')).to_be_hidden()
            box = page.locator('#filter')
            box.fill('stop signs near mong kok')
            expect(page.locator('.suggest-option.kind-ask').first).to_be_visible()
            box.press('Escape')
            box.fill('')

            # Open the dedicated Assistant tab directly.
            page.goto(base + '/assistant.html')
            page.wait_for_load_state('networkidle')
            request = page.locator('#assistant-agent-input')
            expect(request).to_be_enabled()
            expect(page.locator('.assistant-welcome')).to_be_visible()

            # Ambiguous place pauses with numbered choices AND an inline choice-pin map.
            request.fill('Stop signs near Tuen Mun within 500 metres')
            page.get_by_role('button', name='Send', exact=True).click()
            expect(page.get_by_role('button', name='Select: Tuen Mun', exact=True)).to_be_visible()
            expect(request).to_be_hidden()
            expect(page.locator('.inline-map-choice-mount .choice-pin')).to_have_count(2)
            page.screenshot(path=str(output / 'agent-waiting-desktop.png'))

            # Reload while waiting: choice list and inline pins survive; clicking a pin resumes.
            page.reload()
            page.wait_for_load_state('networkidle')
            expect(page.locator('.inline-map-choice-mount .choice-pin')).to_have_count(2)
            page.locator('.inline-map-choice-mount .choice-pin').first.click()
            expect(request).to_be_enabled()
            first_turn = page.locator('.assistant-chat-turn').last
            expect(first_turn.locator('.assistant-agent-count')).to_contain_text('surveyed records')
            card_count = first_turn.locator('.assistant-agent-count strong').inner_text()
            expect(first_turn.locator('.assistant-agent-answer')).to_contain_text(f'Tuen Mun has {card_count}')

            # Clicking "Show on map" opens an inline Leaflet map inside the card without leaving assistant.html.
            first_turn.get_by_role('button', name='Show on map', exact=True).click()
            assert 'assistant.html' in page.url
            expect(first_turn.locator('.inline-map-shell .leaflet-container')).to_be_visible()
            expect(first_turn.get_by_role('button', name='Hide map', exact=True)).to_be_visible()

            # Follow-up refinement stays chronological and preserves the earlier open inline map.
            request.fill('Make it 1 kilometre')
            page.get_by_role('button', name='Send', exact=True).click()
            expect(page.locator('.assistant-chat-turn')).to_have_count(2)
            expect(page.locator('.assistant-chat-turn').nth(0).locator('.inline-map-shell')).to_be_visible()
            second_turn = page.locator('.assistant-chat-turn').nth(1)
            expect(second_turn.locator('.assistant-agent-scope')).to_contain_text('1 km')
            expect(second_turn.locator('.assistant-agent-scope')).to_contain_text('TS_101')
            page.screenshot(path=str(output / 'agent-results-desktop.png'))

            # Toggling "Hide map" closes the inline mini-map cleanly.
            first_turn.get_by_role('button', name='Hide map', exact=True).click()
            expect(first_turn.locator('.inline-map-shell')).to_have_count(0)

            # Session history sidebar shows the saved conversation, supports + New chat,
            # inline rename, and switching back to an earlier conversation.
            expect(page.locator('.assistant-session-item')).to_have_count(1)
            page.get_by_role('button', name='+ New chat', exact=True).click()
            expect(page.locator('.assistant-welcome')).to_be_visible()
            expect(page.locator('.assistant-session-item')).to_have_count(1)

            # Drawings are downloadable from a brand-new second conversation.
            request.fill('Show drawing RM1001')
            page.get_by_role('button', name='Send', exact=True).click()
            rm_turn = page.locator('.assistant-chat-turn').last
            expect(rm_turn).to_contain_text('RM_1001')
            expect(page.locator('.assistant-session-item')).to_have_count(2)
            with page.expect_download() as download:
                rm_turn.get_by_role('link', name='DXF', exact=True).click()
            assert download.value.suggested_filename.endswith('.dxf')

            # Switch back to the first saved conversation from the sidebar.
            page.locator('.assistant-session-item').nth(1).locator('.assistant-session-btn').click()
            expect(page.locator('.assistant-chat-turn')).to_have_count(2)

            # Narrow screens have no sideways overflow.
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.screenshot(path=str(output / 'agent-results-mobile.png'))

            # Comparison shows two map rows that can each open an independent inline map.
            compare = browser.new_context(viewport={"width": 1440, "height": 900})
            compare.route('**/*', route_outside)
            c = compare.new_page()
            c.on('pageerror', lambda error: errors.append(str(error)))
            c.goto(base + '/assistant.html')
            c.wait_for_load_state('networkidle')
            c.locator('#assistant-agent-input').fill('Compare Stop signs near Mong Kok and Tsim Sha Tsui')
            c.get_by_role('button', name='Send', exact=True).click()
            rows = c.locator('.assistant-chat-turn .assistant-agent-map-result')
            expect(rows).to_have_count(2)
            rows.nth(0).get_by_role('button', name='Show on map', exact=True).click()
            rows.nth(1).get_by_role('button', name='Show on map', exact=True).click()
            expect(c.locator('.inline-map-shell .leaflet-container')).to_have_count(2)
            assert 'assistant.html' in c.url
            c.screenshot(path=str(output / 'agent-compare-desktop.png'))

            # Gallery hand-off routes directly to assistant.html?ask=... and sends once.
            gallery = browser.new_context(viewport={"width": 1280, "height": 800})
            gallery.route('**/*', route_outside)
            g = gallery.new_page()
            g.on('pageerror', lambda error: errors.append(str(error)))
            g.goto(base + '/index.html')
            g.wait_for_load_state('networkidle')
            expect(g.locator('.section-nav a[href="assistant.html"]')).to_be_visible()
            g.locator('#search').fill('stop signs near mong kok')
            g.get_by_role('button', name='Ask assistant →').click()
            g.wait_for_url('**/assistant.html*')
            g.wait_for_function('document.querySelectorAll(".assistant-chat-turn").length === 1')
            assert 'ask=' not in g.url
            expect(g.locator('.assistant-chat-turn .assistant-agent-count')).to_be_visible()
            g.reload()
            g.wait_for_load_state('networkidle')
            expect(g.locator('.assistant-chat-turn')).to_have_count(1)

            assert not errors, errors
            browser.close()
            print(json.dumps({"pass": True, "javascript_errors": errors}, indent=1))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
