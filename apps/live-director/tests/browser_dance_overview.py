"""Browser test with a local 18790 archive, never submits choreography or messages."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def run(port, screenshot):
    assert port in (18792,18834), 'Only use the designated origin'
    origin=f'http://127.0.0.1:{port}'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        page=browser.new_page(viewport={'width':1580,'height':1250})
        page.route('**/audience?*',lambda r:r.fulfill(status=200,body='Read-only test, stage intentionally omitted'))
        errors=[]; methods=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda q:methods.append(q.method))
        page.goto(origin+'/#operations')
        page.get_by_role('button',name='编舞调度',exact=True).click()
        board=page.locator('.dance-overview')
        expect(board.get_by_role('heading',name='近期可用性')).to_be_visible()
        expect(board.locator('.ov-marks .ov-mark').first).to_be_visible(timeout=15000)
        expect(board.get_by_text('API 响应率',exact=True).first).to_be_visible()
        expect(board.get_by_role('heading',name='成功趋势')).to_be_visible()
        expect(board.get_by_role('heading',name='响应与请求延迟')).to_be_visible()
        expect(board.get_by_role('heading',name='异常与修正分布')).to_be_visible()
        expect(board.get_by_text('当前路由',exact=True)).to_have_count(1)
        if screenshot:
            board.screenshot(path=str(screenshot),animations='disabled')
        page.set_viewport_size({'width':430,'height':850})
        assert board.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
        page.set_viewport_size({'width':1580,'height':1250})
        board.get_by_role('button',name='24 小时',exact=True).click()
        expect(board.get_by_role('button',name='24 小时',exact=True)).to_have_attribute('aria-pressed','true')
        board.get_by_role('button',name='7 天',exact=True).click()
        expect(board.locator('.ov-svg .ov-hit').first).to_be_attached()
        board.locator('.ov-svg .ov-hit').first.click()
        expect(board.get_by_role('button',name='清除图表筛选 ×')).to_be_visible()
        board.get_by_role('button',name='清除图表筛选 ×').click()
        board.get_by_role('button',name='只看异常',exact=True).click()
        expect(board.get_by_role('button',name='只看异常',exact=True)).to_have_attribute('aria-pressed','true')
        board.get_by_role('button',name='只看异常',exact=True).click()
        board.get_by_label('筛选任务结果').select_option('ready')
        expect(page.locator('.flow-row .flow-row-status').first).to_contain_text('已完成')
        board.get_by_label('筛选任务结果').select_option('')
        board.locator('.ov-mark').first.click()
        expect(page.locator('.flow-api-request.ov-target').first).to_be_visible(timeout=12000)
        board.get_by_role('button',name='全部历史',exact=True).click()
        expect(board.get_by_text('下方：全部历史（不应用图表筛选）')).to_be_visible()
        board.get_by_role('button',name='回到当前窗口',exact=True).click()
        assert page.request.get(origin+'/api/dance-flow/overview').status == 403
        assert not errors,errors
        assert all(m=='GET' for m in methods),methods
        browser.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=18834)
    p.add_argument('--screenshot',type=Path)
    args=p.parse_args();run(args.port,args.screenshot)
    print('PASS: charts, status cards, drill-down, task filter, device width, existing history, no write requests')
