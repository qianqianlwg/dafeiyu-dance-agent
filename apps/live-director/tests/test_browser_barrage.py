from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from browser_barrage import FIELD, SEND, BrowserBarrage, SendUnavailable, room_page_matches


class BrowserBarrageTests(TestCase):
    def setUp(self):
        self.field, self.button = Mock(), Mock()
        self.field.count.return_value=self.button.count.return_value=1
        self.button.get_attribute.return_value=None
        self.field.inner_text.side_effect=['','测试内容','测试内容','测试内容']
        def locator(selector):
            if selector == FIELD:
                return self.field
            if selector == SEND:
                return self.button
            return SimpleNamespace(all_text_contents=lambda: [r'{\"roomIdStr\":\"100\"}'])
        self.page=SimpleNamespace(url='https://live.douyin.com/11',locator=locator)
        self.browser=BrowserBarrage()
        self.browser.prepare=Mock(return_value=self.page)

    def test_exact_room_and_host_required(self):
        self.assertTrue(room_page_matches(self.page,'11','100'))
        self.assertFalse(room_page_matches(self.page,'11','101'))
        self.page.url='https://live.douyin.com.other/11'
        self.assertFalse(room_page_matches(self.page,'11','100'))

    def test_official_composer_clicked_once_and_never_claims_delivery(self):
        self.assertEqual(self.browser.send(object(),'100','测试内容',web_rid='11',allowed=lambda:True),{})
        self.field.fill.assert_called_once_with('测试内容',timeout=1500)
        self.button.click.assert_called_once()

    def test_stop_after_draft_never_clicks_and_clears_own_input(self):
        with self.assertRaises(SendUnavailable):
            self.browser.send(object(),'100','测试内容',web_rid='11',allowed=Mock(side_effect=[True,False]))
        self.button.click.assert_not_called()
        self.field.fill.assert_called_with('',timeout=500)

    def test_existing_draft_is_not_overwritten(self):
        self.field.inner_text.side_effect=['主播写到一半']
        with self.assertRaises(SendUnavailable):
            self.browser.send(object(),'100','测试内容',web_rid='11',allowed=lambda:True)
        self.field.fill.assert_not_called()
        self.button.click.assert_not_called()
