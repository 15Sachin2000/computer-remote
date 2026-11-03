"""Ordered input over the existing TLS socket; tokens never appear in URLs."""
import json
from wsproto import WSConnection, ConnectionType
from wsproto.events import AcceptConnection, CloseConnection, Ping, Request, TextMessage
from companion.core import validate_command


def serve_input(handler, auth, desktop):
    wire = WSConnection(ConnectionType.SERVER)
    request = 'GET /input HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k,v in handler.headers.items()) + '\r\n'
    wire.receive_data(request.encode('latin1'))
    for event in wire.events():
        if isinstance(event, Request):
            handler.connection.sendall(wire.send(AcceptConnection()))
    handler.close_connection = True
    text = ''
    token = None
    try:
        while True:
            data = handler.connection.recv(8192)
            if not data:
                return
            wire.receive_data(data)
            for event in wire.events():
                if isinstance(event, CloseConnection):
                    handler.connection.sendall(wire.send(event.response()))
                    return
                if isinstance(event, Ping):
                    handler.connection.sendall(wire.send(event.response()))
                if not isinstance(event, TextMessage):
                    continue
                text += event.data
                if len(text) > 65536:
                    return
                if not event.message_finished:
                    continue
                message = json.loads(text);text = ''
                if not isinstance(message, dict):
                    return
                if token is None:
                    token = message.get('token')
                    if not auth.authorized(token):
                        return
                    result = {'ready': True}
                else:
                    if not auth.authorized(token):
                        handler.connection.sendall(wire.send(TextMessage(data=json.dumps({'error':'Session ended','status':403}))))
                        return
                    try:
                        command = validate_command(message['command'])
                        # Status runs on its own HTTP connection. Heartbeat remains
                        # ordered with button events and never probes screen access.
                        result = desktop.command(command, fast_heartbeat=True) if command['type']=='heartbeat' else desktop.command(command)
                        result = {'id':message.get('id'), 'result':result}
                    except (ValueError, KeyError, TypeError):
                        result = {'id':message.get('id'),'error':'Invalid command','status':400}
                    except Exception:
                        result = {'id':message.get('id'),'error':'Command failed. Check companion permissions.','status':503}
                handler.connection.sendall(wire.send(TextMessage(data=json.dumps(result))))
    except (OSError, ValueError):
        return
    finally:
        # The watchdog handles abandoned drags. A stale socket must not release
        # buttons belonging to a newer controlling session.
        if token and auth.authorized(token):
            desktop.release()
