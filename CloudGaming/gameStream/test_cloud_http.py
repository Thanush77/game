#!/usr/bin/env python3
"""Real Foundation HTTPS requests to an explicit loopback-only TLS fixture."""
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[2]

def run(binary,folder):
    sys.path.insert(0,str(ROOT/'CloudGaming/server'))
    from hallow_cloud.__main__ import generate_certificate
    cert,key=folder/'fixture-cert.pem',folder/'fixture-key.pem'
    generate_certificate(cert,key,'localhost')
    der=ssl.PEM_cert_to_DER_cert(cert.read_text())
    (folder/'fixture-cert.der').write_bytes(der)
    (folder/'wrong-cert.der').write_bytes(b'wrong certificate fixture')
    pin=hashlib.sha256(der).hexdigest()
    behavior={'mode':'good','paths':[]}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def handle(self):
            try:super().handle()
            except (ConnectionResetError,ssl.SSLError):pass
        def do_GET(self):
            behavior['paths'].append(self.path)
            game_stream=self.path.startswith('/serverinfo?')
            if not game_stream:assert self.headers.get('Authorization')=='Bearer '+'x'*43
            mode=behavior['mode']
            if mode=='slow':
                (folder/'request-started').write_text('local fixture request received')
                time.sleep(.5)
            payload=json.dumps({'user':42,'configured_workers':0,'games':[]}).encode()
            if game_stream:payload=b'<root status_code="200"><PairStatus>1</PairStatus></root>'
            code=200
            if mode=='redirect':code=302
            elif mode=='large':payload=b'x'*1_048_577
            elif mode=='unauthorized':code=401
            try:
                self.send_response(code)
                if code==302:self.send_header('Location','/v1/capture')
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(payload)))
                self.end_headers();self.wfile.write(payload)
            except (BrokenPipeError,ConnectionResetError,ssl.SSLError):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
    server.socket=context.wrap_socket(server.socket,server_side=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    results=[]
    try:
        url='https://localhost:'+str(server.server_port)
        for label,mode,address,fingerprint,expected,expected_requests in [
            ('pinned-valid','good',url,pin,'allow',1),
            ('wrong-pin','good',url,'00'*32,'deny',0),
            ('wrong-hostname','good','https://127.0.0.1:'+str(server.server_port),pin,'deny',0),
            ('untrusted-without-pin','good',url,'-','deny',0),
            ('redirect','redirect',url,pin,'deny',1),
            ('oversized','large',url,pin,'deny',1),
            ('unauthorized','unauthorized',url,pin,'unauthorized',1),
            ('cancel','slow',url,pin,'cancel',1)]:
            behavior['mode']=mode;before=len(behavior['paths'])
            with (folder/(label+'.stderr.log')).open('w') as log:
                command=[str(binary),'--http',address,fingerprint,expected]
                if expected=='cancel':command.append(str(folder/'request-started'))
                completed=subprocess.run(command,stdout=subprocess.PIPE,stderr=log,text=True,check=True,timeout=20)
            result=json.loads(completed.stdout)
            if len(behavior['paths'])-before != expected_requests:raise RuntimeError('Unexpected HTTP request for '+label)
            if '/v1/capture' in behavior['paths']:raise RuntimeError('Redirect followed')
            result['case']=label;results.append(result)
        for label,mode,certificate,expected,expected_requests in [
            ('gamestream-pinned-valid','good','fixture-cert.der','allow',1),
            ('gamestream-wrong-pin','good','wrong-cert.der','deny',0),
            ('gamestream-redirect','redirect','fixture-cert.der','deny',1)]:
            behavior['mode']=mode;before=len(behavior['paths'])
            with (folder/(label+'.stderr.log')).open('w') as log:
                completed=subprocess.run([str(binary),'--gamestream-http',url,str(folder/certificate),expected],
                    stdout=subprocess.PIPE,stderr=log,text=True,check=True,timeout=20)
            result=json.loads(completed.stdout)
            if len(behavior['paths'])-before != expected_requests:raise RuntimeError('Unexpected HTTP request for '+label)
            if '/v1/capture' in behavior['paths']:raise RuntimeError('Redirect followed')
            result['case']=label;results.append(result)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)
    return {'fixture':'loopback HTTPS only, generated temporary identity; no Telegram/Sunshine/game host',
            'cases':results,'redirectsFollowed':0}
