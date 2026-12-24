"""Stdio lifecycle for separately launched HMI writers, not the default server."""
import json
import sys

from . import __version__
from .server import PROTOCOL


class WriterSession:
    def __init__(self, name, tools):
        self.name = name
        self.tools = tools
        self.initialized = self.ready = self.spent = False

    def handle(self, msg):
        if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0' or not isinstance(msg.get('method'), str):
            return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid request'}}
        method, params = msg['method'], msg.get('params', {})
        if 'id' not in msg:
            if method == 'notifications/initialized' and self.initialized and isinstance(params, dict):
                self.ready = True
            return None
        reply = {'jsonrpc': '2.0', 'id': msg['id']}

        def error(code, message):
            return {**reply, 'error': {'code': code, 'message': message}}

        if type(msg['id']) not in (int, str) or not isinstance(params, dict):
            return error(-32600, 'Invalid request')
        if method == 'initialize' and not self.initialized:
            self.initialized = True
            result = {'protocolVersion': PROTOCOL, 'capabilities': {'tools': {}},
                      'serverInfo': {'name': self.name, 'version': __version__}}
        elif method == 'ping':
            result = {}
        elif not self.ready:
            return error(-32600, 'Initialize the session first')
        elif method == 'tools/list':
            result = {'tools': self.tools}
        elif method == 'tools/call':
            if params.get('name') not in [t['name'] for t in self.tools] or params.keys() - {'name', 'arguments', '_meta'}:
                return error(-32602, 'Unknown tool or parameters')
            result = self.call(params['name'], params.get('arguments', {}))
        else:
            return error(-32601, 'Unknown method')
        return {**reply, 'result': result}

    def serve(self):
        for line in sys.stdin:
            try:
                reply = self.handle(json.loads(line))
            except (json.JSONDecodeError, RecursionError):
                reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
            if reply is not None:
                print(json.dumps(reply), flush=True)
