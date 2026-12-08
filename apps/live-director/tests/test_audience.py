import tempfile
import unittest
from pathlib import Path

from audience_layout import DEFAULT, load, save
from integrations import Failure
from music_artwork import cover_url, match_cover


class AudienceCustomizationTest(unittest.TestCase):
    def test_layout_checked_and_persisted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'audience-layout.json'
            self.assertEqual(load(path), DEFAULT)
            changed = {**DEFAULT, 'title':'弹幕玩法', 'font':125, 'top':27}
            self.assertEqual(save(path,changed), changed)
            self.assertEqual(load(path), changed)
            with self.assertRaises(Failure):
                save(path,{**changed,'font':'url(http://example.com)'})
            with self.assertRaises(Failure):
                save(path,{**changed,'width':53})
            self.assertEqual(load(path), changed)

    def test_canvas_layout_can_restore_legacy_and_reject_bad_cards(self):
        def card(name, **params):
            return dict(id=name,x=5,y=25,w=38,font=110,opacity=80,theme='pearl',visible=True,**params)
        cards = [card(n) for n in ('player','queue','rules','caption')]
        cards.append(card('text-cafebabe',title='今晚预告',text='欢迎来看大肥鱼'))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'audience-layout.json'
            save(path,DEFAULT)
            self.assertNotIn('cards', load(path))
            saved = save(path,{**DEFAULT,'cards':cards})
            self.assertEqual(load(path),saved)
            for invalid in (cards[1:],cards+[cards[-1]],[{**cards[0],'x':90},*cards[1:]]):
                with self.assertRaises(Failure):
                    save(path,{**DEFAULT,'cards':invalid})
            self.assertEqual(load(path),saved)

    def test_only_unambiguous_original_song_cover(self):
        original = dict(name='연애의 조건',artist='BESTie',album='연애의 조건 (Love Options)',
                        cover='http://imge.kugou.com/stdmusic/240/20211121/20211121172105763377.jpg')
        remix = {**original,'name':'Love Options (Remix)','artist':'Somebody Else'}
        other_album = {**original,'album':'Hot Baby'}
        self.assertEqual(match_cover([remix,other_album,original],'연애의 조건(LOVE OPTIONS)','BESTie',original['album']),
                         original['cover'].replace('http:','https:'))
        self.assertIsNone(match_cover([remix,other_album],'연애의 조건(LOVE OPTIONS)','BESTie',original['album']))
        self.assertIsNone(match_cover([original,{**original,'cover':original['cover'].replace('63377','63379')}],
                         '연애의 조건(LOVE OPTIONS)','BESTie',original['album']))
        for address in ('http://127.0.0.1/cover.png','https://imge.kugou.com@localhost/cover.png',
                        'https://imge.kugou.com/stdmusic/240/20211121/11.jpg?url=localhost'):
            self.assertIsNone(cover_url(address))


if __name__ == '__main__':
    unittest.main()
