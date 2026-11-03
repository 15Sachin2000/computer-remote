"""Compare legacy/fixed Mac permission gates through real local TLS routing.
Mouse controller is mocked: no actual pointer movement or capture occurs.
"""
import http.client,json,ssl,statistics,tempfile,threading,time,sys
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import RemoteServer,certificate,make_handler

desktop=Desktop();desktop.mouse=Mock()
input_gate=desktop.input_allowed
with tempfile.TemporaryDirectory(prefix='computer-remote-pointer-bench-') as directory:
    cert,key,_=certificate(Path(directory))
    server_context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);server_context.load_cert_chain(cert,key)
    auth=Pairing(code='314159')
    server=RemoteServer(('127.0.0.1',0),make_handler(auth,desktop),server_context)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    client_context=ssl.create_default_context(cafile=str(cert));client_context.check_hostname=False
    client=http.client.HTTPSConnection('127.0.0.1',server.server_port,context=client_context,timeout=5)
    headers={'Content-Type':'application/json'}
    def request(path,body):
        client.request('POST',path,json.dumps(body),headers)
        response=client.getresponse();data=json.loads(response.read())
        if response.status!=200:raise RuntimeError(data)
        return data
    try:
        headers['Authorization']='Bearer '+request('/pair',{'code':'314159'})['token']
        results={}
        def legacy_gate():
            value=input_gate();desktop.screen_allowed();return value
        for label,gate in [('legacy_full_permission_probe',legacy_gate),('fixed_input_only_probe',input_gate)]:
            desktop.input_allowed=gate;samples=[]
            for n in range(110):
                start=time.perf_counter();request('/command',{'type':'move','dx':1,'dy':.25})
                if n>=10:samples.append((time.perf_counter()-start)*1000)
            results[label]={'median_ms':round(statistics.median(samples),3),'p95_ms':round(sorted(samples)[95],3)}
        print(json.dumps(results,indent=2))
    finally:
        client.close();server.shutdown();server.server_close()
