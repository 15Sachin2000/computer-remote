"""Run the complete publisher against deterministic service doubles, without secrets."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('publish_preview.sh').resolve()
STUB = r'''#!/usr/bin/env python3
import hashlib,json,os,sys
from pathlib import Path
name=Path(sys.argv[0]).name
a=sys.argv[1:]
root=Path(os.environ['FIXTURE_ROOT']).resolve()
with (root/'calls').open('a') as f: f.write(name+' '+ ' '.join(a)+'\n')
mode=os.environ.get('FAIL_MODE','')
if name=='gh':
 if a[0]=='api': print('old' if mode=='stale' else 'fixture-sha')
 elif a[1]=='view':
  if not (root/'release').exists(): sys.exit(1)
  assets=[dict(name=p.name,digest='sha256:'+hashlib.sha256(p.read_bytes()).hexdigest()) for p in (root/'packages').iterdir()]
  if mode=='digest': assets[0]['digest']='wrong'
  print(json.dumps(dict(isDraft=True,assets=assets)))
 elif a[1]=='create': (root/'release').touch()
 sys.exit(0)
if name=='vercel':
 if a[0]=='deploy': print('https://fixture.vercel.app'); sys.exit(0)
 if a[0]=='promote': sys.exit(0)
 assert a[0]=='curl',a
 assert Path.cwd()==root/'deployment'
 assert '--cwd' not in a and '--token' not in a,a
 path=a[1]
else:
 if '--head' in a: sys.exit(0)
 path=next(x for x in a if x.startswith('https://')).removeprefix('https://computer-remote.vercel.app')
p=root/'deployment/.vercel/output/static'/('index.html' if path=='/' else path.lstrip('/'))
data=p.read_bytes()
if mode=='body': data=b'wrong'
Path(a[a.index('--output')+1]).write_bytes(data)
if '--dump-header' in a:
 Path(a[a.index('--dump-header')+1]).write_text('content-type: application/vnd.android.package-archive\n'+('' if mode=='headers' else 'content-disposition: attachment\n'))
'''

class PublishTests(unittest.TestCase):
    def test_publish_and_failure_gates(self):
        for mode in ['', 'body', 'headers', 'digest', 'stale']:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                root=Path(d)
                static=root/'deployment/.vercel/output/static'
                download=static/'downloads/fixture'
                download.mkdir(parents=True)
                (static/'index.html').write_text('portal')
                (static/'downloads/checksums.txt').write_text('fixture checksums')
                packages=root/'packages'; packages.mkdir()
                for name in ['ComputerRemote-Android-preview.apk','ComputerRemote-Mac-AppleSilicon-preview.zip','ComputerRemote-Mac-Intel-preview.zip','ComputerRemote-Windows-preview.zip']:
                    (packages/name).write_bytes(name.encode())
                (download/'ComputerRemote-Android-preview.apk').write_bytes((packages/'ComputerRemote-Android-preview.apk').read_bytes())
                bin_dir=root/'bin'; bin_dir.mkdir()
                for name in ['vercel','gh','curl']:
                    p=bin_dir/name; p.write_text(STUB); p.chmod(0o755)
                env=dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ['PATH'],FIXTURE_ROOT=d,FAIL_MODE=mode,
                         SOURCE_TOKEN='fixture',RELEASE_TOKEN='fixture',VERCEL_TOKEN='fixture',VERCEL_ORG_ID='fixture',
                         VERCEL_PROJECT_ID='fixture',RELEASE_TAG='fixture',GITHUB_SHA='fixture-sha',GITHUB_REPOSITORY='fixture/source')
                result=subprocess.run(['bash',str(SCRIPT)],cwd=d,env=env,capture_output=True,text=True,timeout=30)
                calls=(root/'calls').read_text()
                self.assertEqual(result.returncode==0,not mode,result.stderr)
                self.assertEqual('vercel promote' in calls,not mode,calls)
                if mode in ['body','headers','stale']:
                    self.assertNotIn('gh release create',calls)
                if not mode:
                    self.assertIn('Published fixture',result.stdout)
                    self.assertIn('gh release edit',calls)

if __name__=='__main__': unittest.main()
