import hashlib
import http.server
import socketserver
import webbrowser
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
import requests

FUNCTION_URL = "https://yzdnjxse7om7kon52tsuu3lctq0uoxjp.lambda-url.us-east-1.on.aws/"
REGION = "us-east-1"

session = boto3.Session()
credentials = session.get_credentials().get_frozen_credentials()


class SigV4Proxy(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        self.forward_request("GET")

    def do_POST(self):
        self.forward_request("POST")

    def forward_request(self, method):
        print(f"[{method}] Reading request from browser...", flush=True)
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else b""

        payload_hash = hashlib.sha256(body).hexdigest()
        headers = {
            "x-amz-content-sha256": payload_hash,
            "Content-Type": self.headers.get(
                "Content-Type", "application/x-www-form-urlencoded"
            ),
        }

        print(f"[{method}] Signing and sending to AWS Lambda...", flush=True)
        aws_req = AWSRequest(
            method=method, url=FUNCTION_URL, data=body, headers=headers
        )
        SigV4Auth(credentials, "lambda", REGION).add_auth(aws_req)

        prepared = requests.Request(
            method=method,
            url=FUNCTION_URL,
            headers=dict(aws_req.headers),
            data=body,
        ).prepare()

        try:
            with requests.Session() as s:
                resp = s.send(prepared, timeout=15)
            print(
                f"[{method}] Lambda responded with HTTP {resp.status_code}",
                flush=True,
            )
            content = resp.content
            status = resp.status_code
        except Exception as e:
            print(f"[{method}] Error: {e}", flush=True)
            content = f"<h3>Proxy Error:</h3><pre>{e}</pre>".encode("utf-8")
            status = 502

        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)
        if method == "POST" and status == 200:
            import os, threading

            threading.Timer(2.0, lambda: os._exit(0)).start()


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


with ThreadingTCPServer(("127.0.0.1", 8080), SigV4Proxy) as httpd:
    print("Editor running at http://127.0.0.1:8080 (Press Ctrl+C to stop)")
    webbrowser.open("http://127.0.0.1:8080")
    httpd.serve_forever()
