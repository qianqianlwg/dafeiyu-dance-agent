"""Browser smoke for tests/serve_activity.py --port 18833. Never point at the live service."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ORIGIN = 'http://127.0.0.1:18833'


def run(screenshot=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True, args=['--mute-audio'])
        page = browser.new_page(viewport={'width':1470,'height':1000})
        # This test concerns the director UI, not WebGL or the real capture stage.
        page.route('**/audience?*', lambda route: route.fulfill(status=200, body='Silent preview omitted in this test'))
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('dialog', lambda d: d.accept())
        page.goto(ORIGIN)
        token = page.request.get(ORIGIN+'/api/session').json()['token']
        headers = {'Origin':ORIGIN, 'X-Live-Key':token}
        request = page.request
        assert request.get(ORIGIN+'/api/agent-sessions').status == 403
        assert request.get(ORIGIN+'/api/agent-sessions?before=oops',headers=headers).status == 400
        index = request.get(ORIGIN+'/api/agent-sessions',headers=headers).json()
        sid = index['active']
        # An unmistakable marker seeded only by our isolated fixture.
        legacy = request.get(ORIGIN+'/api/agent-sessions/legacy',headers=headers).json()
        assert any(i['dispatch']['label']=='旧版手动记录' for i in legacy['items'])
        chat = page.locator('#activity')
        expect(chat.get_by_role('heading',name='LLM 对话')).to_be_visible(timeout=12000)
        expect(chat.get_by_role('button',name='当前会话')).to_be_visible()

        def send(text):
            r = request.post(ORIGIN+'/api/event',headers=headers,data={'kind':'comment','nick':'小鱼','text':text})
            assert r.ok and r.json()['status']=='accepted',r.text()

        send('想看演员 <测试文字>')
        expect(chat.get_by_text('上下文已压缩 · 查看摘要')).to_be_visible(timeout=10000)
        send('这首什么时候跳？')
        expect(chat.locator('.llm-outgoing .llm-balloon')).to_have_count(2,timeout=10000)
        expect(chat.locator('.llm-incoming .llm-balloon')).to_have_count(2,timeout=10000)
        assert len(chat.locator('.llm-turn').all()) == 2
        bounds = lambda selector: chat.locator(selector).first.bounding_box()
        assert bounds('.llm-outgoing .llm-balloon')['x'] > bounds('.llm-incoming .llm-balloon')['x']
        assert not chat.locator('.llm-outgoing script').count()
        chat.get_by_role('button',name='模型调用 2').click()
        expect(chat.get_by_text('完整请求（脱敏 JSON）')).to_be_visible()
        chat.get_by_text('完整请求（脱敏 JSON）').click()
        expect(chat.locator('.llm-inspector pre')).to_contain_text('tool_result')
        expect(chat.get_by_role('button',name='模型输入',exact=True)).to_have_attribute('aria-pressed','true')
        chat.get_by_role('button',name='模型输出',exact=True).click()
        expect(chat.get_by_text('原始正文',exact=True)).to_be_visible()
        chat.get_by_text('原始正文',exact=True).click()
        expect(chat.locator('.llm-inspector').get_by_text('测试回复：已读取本轮消息。',exact=True)).to_be_visible()
        expect(chat.get_by_text('系统提示词',exact=True)).to_have_count(0)
        chat.get_by_role('button',name='模型调用 1').last.click()
        expect(chat.get_by_text('实际历史 / 摘要 · 1 条')).to_be_visible()
        if screenshot:
            chat.screenshot(path=str(screenshot), animations='disabled')
        page.set_viewport_size({'width':412,'height':890})
        assert page.evaluate('document.querySelector(".llm-grid").scrollWidth <= document.querySelector(".llm-grid").clientWidth')
        page.set_viewport_size({'width':1470,'height':1000})
        page.get_by_role('button',name='编舞调度',exact=True).click()
        expect(chat.get_by_role('button',name='+ 新开会话',exact=True)).to_have_count(0)
        page.get_by_role('button',name='Agent 流程',exact=True).click()
        expect(chat.get_by_role('button',name='+ 新开会话',exact=True)).to_be_visible()
        chat.get_by_role('button',name='+ 新开会话',exact=True).click()
        expect(chat.get_by_text('这段会话还没有消息。',exact=False)).to_be_visible()
        send('新会话第一句')
        expect(chat.locator('.llm-outgoing .llm-balloon')).to_have_text('新会话第一句',timeout=10000)
        assert not chat.get_by_text('想看演员 <测试文字>',exact=True).count()
        now = request.get(ORIGIN+'/api/agent-sessions',headers=headers).json()['active']
        assert now != sid
        old = request.get(ORIGIN+'/api/agent-sessions/'+sid,headers=headers).json()
        assert len(old['items'])==2
        new = request.get(ORIGIN+'/api/agent-sessions/'+now,headers=headers).json()
        turn = new['items'][0]['dispatch']['id']
        detail = request.get(ORIGIN+'/api/agent-sessions/calls/'+turn+'/1',headers=headers).json()
        assert len(detail['input']['messages'])==1
        assert '新会话第一句' in json.loads(detail['input']['messages'][0]['content'])['events'][0]['text']
        chat.get_by_role('button',name='旧版记录',exact=True).click()
        expect(chat.get_by_text('旧版手动记录',exact=False)).to_be_visible()
        assert not errors,errors
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--screenshot',type=Path)
    run(parser.parse_args().screenshot)
    print('PASS: WeChat alignment, model input vs output, callbacks, compaction, reset, legacy, mobile, protected API')
