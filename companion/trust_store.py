"""Persistent per-phone trust. Only random credential hashes reach disk."""
import hashlib,json,os,secrets,tempfile,threading,time
from pathlib import Path

class TrustStore:
    def __init__(self,path=None):
        self.path=Path(path) if path is not None else None
        self.lock=threading.RLock();self.entries={}
        if self.path and self.path.exists():
            data=json.loads(self.path.read_text())
            if not isinstance(data,dict):raise RuntimeError('Trusted-device data is invalid')
            self.entries=data

    def _save(self):
        if not self.path:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        descriptor,name=tempfile.mkstemp(prefix='.trust-',dir=self.path.parent)
        try:
            os.chmod(name,0o600)
            with os.fdopen(descriptor,'w') as stream:
                json.dump(self.entries,stream);stream.flush();os.fsync(stream.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):os.unlink(name)

    def create(self,name):
        with self.lock:
            if len(self.entries)>=32:raise ValueError('Too many remembered phones. Revoke an old phone on the computer.')
            identity=secrets.token_hex(16);secret=secrets.token_urlsafe(32)
            self.entries[identity]={'name':str(name).replace('\n',' ')[:80],
                'hash':hashlib.sha256(secret.encode()).hexdigest(),'created':int(time.time())}
            self._save();return {'id':identity,'secret':secret}

    def authorized(self,identity,secret):
        with self.lock:
            item=self.entries.get(identity) if isinstance(identity,str) else None
            if not item or not isinstance(secret,str) or not 20<=len(secret)<=128:return False
            return secrets.compare_digest(item['hash'],hashlib.sha256(secret.encode()).hexdigest())

    def revoke(self,identity):
        with self.lock:
            if identity in self.entries:del self.entries[identity];self._save()

    def list_devices(self):
        with self.lock:return [{'id':identity,'name':row['name']} for identity,row in self.entries.items()]
