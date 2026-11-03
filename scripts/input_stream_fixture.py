import sys,ssl,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.server import RemoteServer,certificate,make_handler
from companion.core import Pairing
from companion.desktop import Desktop
with tempfile.TemporaryDirectory() as folder:
 cert,key,_=certificate(Path(folder));tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
 server=RemoteServer(('127.0.0.1',18766),make_handler(Pairing(code='314159'),Desktop(demo=True)),tls)
 print('Demo fixture ready',flush=True);server.serve_forever()
