"""Installed, launchable apps. Phone receives opaque IDs, never launch commands."""
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import threading
import time


class AppCatalog:
    def __init__(self, system, demo=False, roots=None):
        self.system, self.demo = system, demo
        self.roots = roots if roots is not None else [Path.home()/'Applications', Path('/Applications'), Path('/System/Applications'), Path('/System/Library/CoreServices/Applications')]
        self.lock = threading.RLock()
        self.scan_lock = threading.Lock()
        self.entries = {}
        self.scanned = False
        self.updated = 0

    def _discover(self):
        if self.demo:
            return [('Browser','demo:browser'),('Calculator','demo:calculator'),('Notes','demo:notes')]
        if self.system == 'Windows':
            script = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new();Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
            try:
                result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,encoding='utf-8',timeout=4,check=True)
                data = json.loads(result.stdout.strip() or '[]')
            except (subprocess.SubprocessError,ValueError) as exc:
                raise RuntimeError('Could not read installed apps. Try Refresh on your computer connection.') from exc
            if isinstance(data,dict):data=[data]
            return [(str(a['Name']),str(a['AppID'])) for a in data if a.get('Name') and a.get('AppID')]
        found=[];seen=set();walked=set();stack=[(Path(root),0) for root in reversed(self.roots)]
        while stack:
            folder,depth=stack.pop()
            try:
                canonical=folder.resolve()
                if canonical in walked:continue
                walked.add(canonical)
                children=list(folder.iterdir())
            except OSError:continue
            for path in children:
                if path.name.startswith('.') or not path.is_dir():continue
                if path.suffix.lower()=='.app':
                    try:
                        info=plistlib.loads((path/'Contents/Info.plist').read_bytes())
                        if info.get('LSBackgroundOnly'):continue
                        target=str(path.resolve())
                        identity=info.get('CFBundleIdentifier') or target
                        if identity in seen:continue
                        seen.add(identity)
                        name=str(info.get('CFBundleDisplayName') or info.get('CFBundleName') or path.stem)
                        found.append((name,target))
                    except (OSError,ValueError,plistlib.InvalidFileException):continue
                    # Never enumerate helper apps inside an application bundle.
                elif depth<5 and not path.is_symlink():
                    stack.append((path,depth+1))
        return found

    def list_apps(self, refresh=False):
        with self.lock:
            needed=refresh or not self.scanned or time.monotonic()-self.updated>30
        if needed:
            with self.scan_lock:
                with self.lock:
                    needed=refresh or not self.scanned or time.monotonic()-self.updated>30
                if needed:
                    # Filesystem/PowerShell discovery never holds the snapshot
                    # lock used by launch, or the desktop's pointer lock.
                    entries={}
                    for name,target in self._discover():
                        identity=hashlib.sha256((self.system+'\0'+target).encode()).hexdigest()[:32]
                        entries[identity]={'id':identity,'name':name,'target':target}
                    with self.lock:
                        self.entries=entries;self.scanned=True;self.updated=time.monotonic()
        with self.lock:
            return sorted(({'id':a['id'],'name':a['name']} for a in self.entries.values()),key=lambda a:a['name'].casefold())

    def launch(self, identity):
        # Launch is intentionally snapshot-only; the phone has already obtained
        # this ID from /apps. Never trigger slow discovery on the input sender.
        with self.lock:
            app=self.entries.get(identity)
            if app is None:raise ValueError('App not in the current computer list. Refresh Apps and try again.')
            target,name=app['target'],app['name']
        if not self.demo:
            if self.system=='Darwin':
                if not Path(target).is_dir():raise ValueError('This app has been removed. Refresh the list.')
                subprocess.Popen(['/usr/bin/open','-a',target])
            else:
                subprocess.Popen(['explorer.exe','shell:AppsFolder\\'+target])
        return {'message':'Opening '+name}
