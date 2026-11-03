"""Ordered input over the existing TLS socket; tokens never appear in URLs."""
import json
import socket
import time
import threading
from contextlib import ExitStack
from companion.input_activity import input_activity
from wsproto import WSConnection, ConnectionType
from wsproto.events import AcceptConnection, CloseConnection, Ping, Request, TextMessage
from wsproto.utilities import ProtocolError
from companion.core import validate_command


def watch_authorization(connection, auth, token, stopped):
    # Idle, valid sessions remain connected. Revoked/expired sessions must release
    # their macOS activity even when a backgrounded phone sends no more frames.
    while not stopped.wait(1):
        if not auth.authorized(token):
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return


def serve_input(handler, auth, desktop):
    wire = WSConnection(ConnectionType.SERVER)
    token = None
    activity = ExitStack()
    stopped = threading.Event()
    handler.close_connection = True
    try:
        request = 'GET /input HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k,v in handler.headers.items()) + '\r\n'
        wire.receive_data(request.encode('latin1'))
        for event in wire.events():
            if isinstance(event, Request):
                handler.connection.sendall(wire.send(AcceptConnection()))
        text = ''
        while True:
            try:
                # Use the HTTP parser's buffered reader: an eager client may
                # have sent its first frame with the upgrade request.
                data = handler.rfile.read1(8192)
            except socket.timeout:
                return  # Only unauthenticated sockets retain the HTTP timeout.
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
                    # Browser tabs may be backgrounded without sending heartbeats.
                    # Application ACK watchdogs detect stalls during active input.
                    handler.connection.settimeout(None)
                    activity.enter_context(input_activity(enabled=not desktop.demo))
                    threading.Thread(target=watch_authorization,
                                     args=(handler.connection, auth, token, stopped),
                                     name='input-session-watch', daemon=True).start()
                    result = {'ready': True}
                else:
                    if not auth.authorized(token):
                        handler.connection.sendall(wire.send(TextMessage(data=json.dumps({'error':'Session ended','status':403}))))
                        return
                    try:
                        command = validate_command(message['command'])
                        began = time.monotonic()
                        result = desktop.command(command, fast_heartbeat=True) if command['type']=='heartbeat' else desktop.command(command)
                        elapsed = time.monotonic() - began
                        if elapsed > .1 and hasattr(handler.server, 'connection_event'):
                            handler.server.connection_event('slow_input', handler.client_address, f'kind={command["type"]} duration_ms={elapsed*1000:.0f}')
                        result = {'id':message.get('id'), 'result':result}
                    except (ValueError, KeyError, TypeError):
                        result = {'id':message.get('id'),'error':'Invalid command','status':400}
                    except RuntimeError as exc:
                        # Same deliberate guidance contract as HTTP /command.
                        result = {'id':message.get('id'),'error':str(exc)[:500],'status':503}
                    except Exception:
                        result = {'id':message.get('id'),'error':'Command failed. Check the companion window.','status':503}
                handler.connection.sendall(wire.send(TextMessage(data=json.dumps(result))))
    except (OSError, ValueError, ProtocolError):
        # An upgraded socket must never receive an HTTP error response.
        return
    finally:
        stopped.set()
        activity.close()
        if token and auth.authorized(token):
            try:
                desktop.release()
            except Exception:
                pass  # Never emit HTTP error bytes after a WebSocket upgrade.
