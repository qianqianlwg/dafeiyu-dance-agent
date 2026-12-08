"""Start a project-owned formal capture window without using any existing browser tab.

Run in the existing Playwright environment; close the window to release capture.
Does not start Douyin, change capture sources, or post messages.
"""
import argparse
import os
from pathlib import Path
import time

from playwright.sync_api import sync_playwright

from local_paths import DATA

ORIGIN = 'http://127.0.0.1:' + str(int(os.environ.get('LIVE_PORT','18792')))


def wait_state(read, until, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        state = read()
        if until(state):
            return state
        time.sleep(.25)
    raise RuntimeError('正式采集页未确认完成操作')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--avatar', choices=('101',), help='verify the requested initial role on the real output')
    parser.add_argument('--screenshot', type=Path)
    args = parser.parse_args()
    chrome = next((p for p in (
        Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe',
        Path(os.environ['LOCALAPPDATA'])/'Google/Chrome/Application/chrome.exe',
    ) if p.is_file()), None)
    if not chrome:
        raise RuntimeError('未找到 Chrome')

    with sync_playwright() as automation:
        client = automation.request.new_context(base_url=ORIGIN, timeout=4000)

        def read():
            return client.get('/api/state').json()

        def idle(state):
            return not (state['current'] or state['swap'] or state['busy'] or state['pending'] or state['hold']
                        or any(not row.get('planned') for row in state['queue']))

        if not idle(read()):
            raise RuntimeError('舞台有节目、换模或调度正在进行，未接管')
        key = client.get('/api/session').json()['token']

        def post(path, data):
            response = client.post(path, data=data, headers={'Origin': ORIGIN, 'X-Live-Key': key})
            body = response.json()
            if not response.ok:
                raise RuntimeError(body.get('message', '本机导演台未接受请求'))
            return body

        # The dedicated profile belongs to this program; never attach to a personal tab or profile.
        with automation.chromium.launch_persistent_context(
            str(DATA/'managed-capture-chrome'), executable_path=str(chrome),
            headless=False, viewport={'width': 540, 'height': 960},
            args=['--window-size=570,1050', '--no-first-run'],
        ) as capture:
            stage = capture.pages[0]
            stage.goto(ORIGIN + '/audience', timeout=18000)
            stage.bring_to_front()
            before = read()
            if not idle(before):
                raise RuntimeError('舞台状态改变，未接管')
            previous_sequence = max((row['seq'] for row in before['logs']), default=0)
            stage.locator('#enable').click(timeout=15000)
            if before['output']:
                stage.get_by_role('button', name='接管闲置输出', exact=True).click(timeout=8000)
            wait_state(read, lambda s: s.get('rendered_avatar') == s['avatar'] and (
                not before['output'] or any(row['seq'] > previous_sequence and row['label'] == '观众输出已接管'
                                            for row in s['logs'])), 12)
            if args.avatar and read()['avatar'] != args.avatar:
                result = post('/api/tool', {'name':'request_avatar', 'input':{'avatar_no':args.avatar}})
                if result['status'] != 'pending_preload':
                    raise RuntimeError('正式导演台未受理换模')
                stage.wait_for_function('(role) => document.body.dataset.avatar === role', arg=args.avatar,
                                        timeout=35000, polling=250)
                wait_state(read, lambda s: s['avatar'] == args.avatar and s.get('rendered_avatar') == args.avatar, 12)
            stage.locator('#scene canvas').wait_for(state='visible', timeout=5000)
            if args.screenshot:
                stage.screenshot(path=str(args.screenshot), timeout=8000)
            print(f'Formal output ready and drawn: {read()["rendered_avatar"]} at {ORIGIN}/audience', flush=True)
            while not stage.is_closed():
                stage.wait_for_timeout(1000)


if __name__ == '__main__':
    main()
