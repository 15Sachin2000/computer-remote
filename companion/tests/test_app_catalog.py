import plistlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from companion.core import validate_command

class AppCatalogTests(unittest.TestCase):
    def bundle(self,root,name,bundle):
        path=root/(name+'.app');(path/'Contents').mkdir(parents=True)
        (path/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleName':name,'CFBundleIdentifier':bundle}))
        return path

    def test_mac_catalog_finds_apps_and_utilities_without_bundle_helpers(self):
        from companion.app_catalog import AppCatalog
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);main=self.bundle(root,'Editor','dev.editor')
            self.bundle(main/'Contents','Hidden helper','dev.helper')
            self.bundle(root/'Utilities','Calculator','dev.calculator')
            catalog=AppCatalog('Darwin',roots=[root])
            apps=catalog.list_apps()
            self.assertEqual([a['name'] for a in apps],['Calculator','Editor'])
            self.assertTrue(all(len(a['id'])==32 and 'path' not in a for a in apps))
            with patch('companion.app_catalog.subprocess.Popen') as launch:
                catalog.launch(next(a['id'] for a in apps if a['name']=='Editor'))
                launch.assert_called_once_with(['/usr/bin/open','-a',str(main.resolve())])
                with self.assertRaises(ValueError):catalog.launch('/bin/sh')
                self.assertEqual(launch.call_count,1)

    def test_launch_id_is_bounded_and_cannot_be_a_command(self):
        self.assertEqual(validate_command({'type':'launch_app','id':'a'*32})['id'],'a'*32)
        for value in ('/bin/sh','a'*33,';open Safari','G'*32,None):
            with self.assertRaises(ValueError):validate_command({'type':'launch_app','id':value})

    def test_launch_uses_discovered_snapshot_without_slow_rescan(self):
        from companion.app_catalog import AppCatalog
        catalog=AppCatalog('Darwin',demo=True)
        identity=catalog.list_apps()[0]['id'];catalog.updated=0
        with patch.object(catalog,'_discover',side_effect=AssertionError('Discovery on launch path')):
            self.assertIn('Opening',catalog.launch(identity)['message'])

    def test_background_refresh_does_not_block_existing_app_launch(self):
        from companion.app_catalog import AppCatalog
        import threading
        catalog=AppCatalog('Darwin',demo=True);identity=catalog.list_apps()[0]['id']
        entered=threading.Event();finish=threading.Event();launched=threading.Event()
        def scan():entered.set();finish.wait(2);return [('Calculator','demo:calculator')]
        with patch.object(catalog,'_discover',side_effect=scan):
            refresh=threading.Thread(target=lambda:catalog.list_apps(True));refresh.start()
            launch=None
            try:
                self.assertTrue(entered.wait(1))
                launch=threading.Thread(target=lambda:(catalog.launch(identity),launched.set()));launch.start()
                self.assertTrue(launched.wait(.2),'App refresh blocked the launch/command path')
            finally:
                finish.set();refresh.join()
                if launch:launch.join()
