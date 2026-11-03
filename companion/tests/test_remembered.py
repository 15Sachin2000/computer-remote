import tempfile,unittest
from pathlib import Path
from companion.core import Pairing

class RememberedTests(unittest.TestCase):
    def test_resume_survives_restart_and_pairing_code_expiry(self):
        from companion.trust_store import TrustStore
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'trusted.json';now=[10.]
            auth=Pairing(code='123456',clock=lambda:now[0],trust=TrustStore(path))
            old=auth.pair('123456','Phone');saved=auth.remember(old,'Phone')
            self.assertNotIn(saved['secret'],path.read_text())
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            now[0]+=1000
            restarted=Pairing(clock=lambda:now[0],trust=TrustStore(path))
            token=restarted.resume(saved['id'],saved['secret'])
            self.assertTrue(restarted.authorized(token))
            self.assertFalse(restarted.authorized(old))

    def test_revoke_removes_trust_and_active_session(self):
        from companion.trust_store import TrustStore
        auth=Pairing(code='123456',trust=TrustStore())
        saved=auth.remember(auth.pair('123456','Phone'),'Phone')
        with self.assertRaises(PermissionError):auth.resume(saved['id'],'wrong')
        token=auth.resume(saved['id'],saved['secret'])
        self.assertTrue(auth.revoke_device(saved['id']))
        self.assertFalse(auth.authorized(token))
        with self.assertRaises(PermissionError):auth.resume(saved['id'],saved['secret'])

    def test_disconnect_keeps_trust_but_forget_requires_matching_secret(self):
        from companion.trust_store import TrustStore
        auth=Pairing(code='123456',trust=TrustStore())
        saved=auth.remember(auth.pair('123456','Phone'),'Phone')
        token=auth.resume(saved['id'],saved['secret']);auth.revoke(token)
        self.assertTrue(auth.authorized(auth.resume(saved['id'],saved['secret'])))
        with self.assertRaises(PermissionError):auth.forget_device(saved['id'],'bad')
        auth.forget_device(saved['id'],saved['secret'])
        with self.assertRaises(PermissionError):auth.resume(saved['id'],saved['secret'])

    def test_forgetting_an_old_phone_does_not_revoke_another_phone(self):
        from companion.trust_store import TrustStore
        auth=Pairing(code='123456',trust=TrustStore())
        old=auth.remember(auth.pair('123456','Old'),'Old')
        current=auth.remember(auth.pair('123456','Current'),'Current')
        token=auth.resume(current['id'],current['secret'])
        self.assertFalse(auth.forget_device(old['id'],old['secret']))
        self.assertTrue(auth.authorized(token))
