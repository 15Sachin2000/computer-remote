"""Optional LAN discovery. Advertises public identity/address only, never credentials."""
import socket,threading

SERVICE='_computerremote._tcp.local.'

class Publisher:
    def __init__(self,fingerprint,port,addresses):
        self.fingerprint=fingerprint;self.port=port;self.addresses=addresses
        self.hostname='computer-'+fingerprint[:12].lower()+'.local.'
        self.stop=threading.Event();self.error=None
        self.thread=threading.Thread(target=self._run,daemon=True);self.thread.start()
    def _run(self):
        zc=None;info=None;previous=None
        try:
            from zeroconf import Zeroconf,ServiceInfo,IPVersion
            zc=Zeroconf(ip_version=IPVersion.V4Only)
            while not self.stop.is_set():
                addresses=tuple(sorted(set(a for a in self.addresses() if not a.startswith(('127.','169.254.')))))
                if addresses and addresses!=previous:
                    updated=ServiceInfo(SERVICE,'Computer Remote '+self.fingerprint[:12].lower()+'.'+SERVICE,
                        port=self.port,addresses=[socket.inet_aton(a) for a in addresses],server=self.hostname,
                        properties={'fp':self.fingerprint,'path':'/web/'})
                    if info:zc.update_service(updated)
                    else:zc.register_service(updated,allow_name_change=True)
                    info=updated;previous=addresses
                self.stop.wait(15)
        except Exception as exc:self.error=type(exc).__name__
        finally:
            if zc:
                if info:
                    try:zc.unregister_service(info)
                    except Exception:pass
                zc.close()
    def close(self):
        self.stop.set();self.thread.join(timeout=2)
