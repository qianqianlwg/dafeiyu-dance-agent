import unittest
from spider_host import install_params_guard


class SpiderParamsTest(unittest.TestCase):
    def setUp(self):
        class LegacyParams:
            def __init__(self, params={}):
                self.params = params

            def with_a_bogus(self, data=None, host='www.douyin.com'):
                self.signed_keys = tuple(self.params)
                self.params['a_bogus'] = 'new-signature'
                return self
        self.cls = LegacyParams
        install_params_guard(self.cls)

    def test_requests_do_not_share_parameters(self):
        first, second = self.cls(), self.cls()
        first.params.update(first_endpoint_only='value', a_bogus='old-signature')
        self.assertEqual(second.params, {})
        self.assertIsNot(first.params, second.params)

    def test_explicit_mapping_is_not_mutated(self):
        source = {'room_id': '123'}
        params = self.cls(source)
        params.with_a_bogus(host='live.douyin.com')
        self.assertEqual(source, {'room_id': '123'})

    def test_resigning_never_signs_previous_signature(self):
        params = self.cls({'room_id': '123', 'a_bogus': 'old-signature'})
        self.assertIs(params.with_a_bogus(), params)
        self.assertNotIn('a_bogus', params.signed_keys)
        params.with_a_bogus()
        self.assertNotIn('a_bogus', params.signed_keys)
        self.assertEqual(params.params['room_id'], '123')

    def test_guard_is_idempotent(self):
        init, sign = self.cls.__init__, self.cls.with_a_bogus
        install_params_guard(self.cls)
        self.assertIs(init, self.cls.__init__)
        self.assertIs(sign, self.cls.with_a_bogus)


if __name__ == '__main__':
    unittest.main()
