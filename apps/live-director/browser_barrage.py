"""Send via the authorized Chrome room UI, never by reconstructing signing keys."""
import re
from contextlib import suppress
from hmac import compare_digest
from urllib.parse import urlsplit

from barrage import TEXT_LIMIT
from douyin import ROOM_ID
from douyin_credentials import VAULT

HOST = 'live.douyin.com'
SITE = 'https://www.douyin.com/'
FIELD = '.webcast-chatroom___input-container [contenteditable=true]'
SEND = '.webcast-chatroom___input-container .webcast-chatroom___send-btn'
ROOM_MARKER = re.compile(r'["\\]+roomIdStr["\\]+\s*:\s*["\\]+([1-9][0-9]{0,29})["\\]+')


class SendUnavailable(RuntimeError):
    """The send button was not clicked. No public request was initiated."""


def room_page_matches(page, short, room):
    url = urlsplit(page.url)
    if (url.scheme,url.netloc,url.path.rstrip('/')) != ('https',HOST,'/'+short):
        return False
    markers = page.locator('script:not([src])').all_text_contents()
    return room in {m.group(1) for marker in markers for m in ROOM_MARKER.finditer(marker)}


class BrowserBarrage:
    def __init__(self, profile=VAULT.parent/'host-login-chrome'):
        self.profile=profile
        self.driver=self.context=self.page=self.room=None

    def close(self):
        if self.context:
            with suppress(Exception):
                self.context.close()
        if self.driver:
            with suppress(Exception):
                self.driver.stop()
        self.driver=self.context=self.page=self.room=None

    def prepare(self, auth, room, *, web_rid):
        if not all(isinstance(x,str) and ROOM_ID.fullmatch(x) for x in (room,web_rid)):
            raise SendUnavailable('room')
        if self.room != (web_rid,room) or not self.page or self.page.is_closed():
            self.close()
            if not self.profile.is_dir():
                raise SendUnavailable('profile')
            from playwright.sync_api import sync_playwright
            self.driver=sync_playwright().start()
            self.context=self.driver.chromium.launch_persistent_context(
                str(self.profile),channel='chrome',headless=False,timeout=9_000,
                args=['--no-first-run','--disable-sync','--mute-audio'],
            )
            self.page=self.context.pages[0] if self.context.pages else self.context.new_page()
            self.page.goto(f'https://{HOST}/{web_rid}',wait_until='domcontentloaded',timeout=8_000)
            login_prompt=self.page.get_by_text('需先登录，才能开始聊天',exact=False)
            self.page.locator(FIELD).or_(login_prompt).first.wait_for(timeout=11_000)
            if login_prompt.first.is_visible() and not self.page.locator(FIELD).first.is_visible():
                raise SendUnavailable('browser_login_required')
            self.room=(web_rid,room)
        expected=(getattr(auth,'cookie',None) or {}).get('sessionid')
        actual={c['value'] for c in self.context.cookies([SITE]) if c['name']=='sessionid'
                and c['domain'] in {'douyin.com','.douyin.com','www.douyin.com','.www.douyin.com'}}
        if not expected or len(actual)!=1 or not compare_digest(next(iter(actual)),expected):
            raise SendUnavailable('login')
        if not room_page_matches(self.page,web_rid,room):
            raise SendUnavailable('room')
        return self.page

    def send(self, auth, room, text, *, web_rid, allowed):
        if not isinstance(text,str) or not 0<len(text)<=TEXT_LIMIT or any(ord(c)<32 or ord(c)==127 for c in text):
            raise SendUnavailable('text')
        field=None
        own_draft=False
        clicked=False
        try:
            page=self.prepare(auth,room,web_rid=web_rid)
            field=page.locator(FIELD)
            button=page.locator(SEND)
            if field.count()!=1 or button.count()!=1 or not field.is_visible() or not field.is_editable() or field.inner_text(timeout=800).strip():
                raise SendUnavailable('composer')
            if not allowed():
                raise SendUnavailable('stale')
            field.fill(text,timeout=1_500)
            own_draft=field.inner_text(timeout=800).strip()==text
            if (not own_draft or not button.is_visible() or not button.is_enabled()
                    or 'disable' in (button.get_attribute('class',timeout=800) or '').split()
                    or button.get_attribute('aria-disabled',timeout=800)=='true'
                    or not room_page_matches(page,web_rid,room)
                    or not allowed() or field.inner_text(timeout=800).strip()!=text):
                raise SendUnavailable('state')
            # From here a timeout is ambiguous; never retry or fall back to an API.
            clicked=True
            button.click(timeout=1_500)
            return {}  # only the Spider echo can mark it visible
        except SendUnavailable:
            raise
        except Exception as exc:
            if clicked:
                raise RuntimeError('web send outcome unknown') from None
            raise SendUnavailable(type(exc).__name__) from None
        finally:
            if own_draft and not clicked:
                with suppress(Exception):
                    if field.inner_text(timeout=500).strip()==text:
                        field.fill('',timeout=500)
