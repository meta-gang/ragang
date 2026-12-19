import asyncio
import os
import json
import secrets
import queue
import signal
import threading
import webbrowser
from argparse import Namespace
from http.server import SimpleHTTPRequestHandler, HTTPServer
from pathlib import Path

from ragang.core.utils.ansi_styler import ANSIStyler
import ragang.core.network.socket_server as ws
from ragang.exceptions.frameworks.cli import HTMLNotFoundException
from ragang.evaluator import safe_failure
from ragang.metrics.profiles import profile_catalog_json

stop_event = threading.Event()


def dashboard_handler(web_path: Path, host: str, port: int, session_token: str | None = None, *, history_only=False):
    """Create the HTTP handler class of the dashboard.

    Args:
        web_path: Directory with the built dashboard.
        host: Address the server is bound to.
        port: Port the server is bound to.
        session_token: Token handed to the page for its WebSocket connection.
        history_only: Whether the page only follows saved results.

    Returns:
        A handler class that accepts local same-origin requests only.
    """
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web_path), **kwargs)

        def end_headers(self):
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()

        def do_GET(self):
            allowed_hosts = {f'{host}:{port}', f'localhost:{port}'}
            if self.headers.get('Host') not in allowed_hosts:
                self.send_error(403, 'Local dashboard host required')
                return
            if self.headers.get('Sec-Fetch-Site') in {'cross-site', 'same-site'}:
                self.send_error(403, 'Same-origin dashboard request required')
                return
            request_path = self.path.split('?', 1)[0]
            if request_path == '/ragang-profiles.json':
                try:
                    payload = profile_catalog_json(Path.cwd()).encode("utf-8")
                except (OSError, ValueError):
                    self.send_error(422, "Check evaluation_profiles.json")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if request_path == '/ragang-session.js':
                value = json.dumps(session_token)
                payload = (f'window.__RAGANG_SESSION_TOKEN__ = {value};'
                           f'window.__RAGANG_WS_PORT__ = {port + 1};'
                           f'window.__RAGANG_HISTORY_ONLY__ = {json.dumps(history_only)};').encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/javascript; charset=utf-8')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if request_path in {'/', '/index.html'}:
                content = (web_path / 'index.html').read_text(encoding='utf-8')
                # A build without an inline favicon gets an empty icon, so the browser does not request
                # /favicon.ico and log a 404.
                icon = '' if 'rel="icon"' in content else '<link rel="icon" href="data:,">'
                content = content.replace('</head>', icon + '<script src="./ragang-session.js"></script></head>')
                payload = content.encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            super().do_GET()

        # disable log
        def log_message(self, format, *args):
            pass

    return Handler


def run_web_cli(host: str, port: int, session_token: str | None = None, on_ready=None, *, history_only=False):
    """Serve the dashboard files until the server is shut down.

    Args:
        host: Address to bind.
        port: Port to bind.
        session_token: Token handed to the page for its WebSocket connection.
        on_ready: Called once the server is bound.
        history_only: Whether the page only follows saved results.

    Raises:
        HTMLNotFoundException: If the built dashboard is missing.
    """
    web_path: Path = Path(__file__).parent.parent.parent / 'web'
    if not web_path.exists():
        raise HTMLNotFoundException()

    # bind to the advertised host only; the dashboard serves local evaluation results
    # and must not be reachable from the rest of the network
    server = HTTPServer((host, port), dashboard_handler(web_path, host, port, session_token, history_only=history_only))
    if on_ready is not None:
        on_ready()
    try:
        server.serve_forever()
    finally:
        if hasattr(server, 'server_close'):
            server.server_close()


def run(args: Namespace):
    """Run ``ragang show``: start the dashboard and its WebSocket server until interrupted.

    Raises:
        ValueError: If the port is out of range.
        RuntimeError: If a server does not start.
    """
    host: str = "127.0.0.1"
    web_port = getattr(args, 'port', 8080)
    if not 1 <= web_port <= 65534:
        raise ValueError('Dashboard port must be between 1 and 65534')
    ws_port = web_port + 1
    flow_id: str = args.flow_id
    view_options = {'history_only': True} if getattr(args, 'history_only', False) else {}
    socket_options = dict(view_options)
    if web_port != 8080:
        socket_options['allowed_origins'] = [f'http://127.0.0.1:{web_port}', f'http://localhost:{web_port}', None]
    user_root: Path = Path(os.getcwd())
    session_token = secrets.token_urlsafe(32)
    stop_event.clear()
    startup = queue.Queue()

    def launch(name, operation):
        try:
            operation(lambda: startup.put((name, None)))
        except Exception as error:
            startup.put((name, safe_failure(error)))
            stop_event.set()

    # run ws server
    ws_thread = threading.Thread(target=launch, args=('WebSocket', lambda ready: asyncio.run(
        ws.main(user_root, flow_id, host, ws_port, session_token=session_token, on_ready=ready,
                **socket_options))), daemon=True)
    ws_thread.start()

    # run front
    web_thread = threading.Thread(target=launch, args=('HTTP', lambda ready:
        run_web_cli(host, web_port, session_token, on_ready=ready, **view_options)), daemon=True)
    web_thread.start()

    services = set()
    while len(services) < 2:
        try:
            name, failure = startup.get(timeout=30)
        except queue.Empty:
            raise RuntimeError(f'Dashboard startup timed out; check the local model and ports {web_port}/{ws_port}') from None
        if failure:
            raise RuntimeError(f"{name} startup failed ({failure['type']}): {failure['message']}")
        services.add(name)

    webbrowser.open(f"http://{host}:{web_port}")  # open web browser

    print(ANSIStyler.style(f"[Visualize] Dashboard running at 'http://{host}:{web_port}'",
                           fore_color='light-yellow',
                           font_style='bold'))
    print(ANSIStyler.style("Press Ctrl+C to stop...",
                           fore_color='yellow'))

    try:
        signal.signal(signal.SIGINT, lambda *_: stop_event.set())
        signal.signal(signal.SIGTERM, lambda *_: stop_event.set())

        stop_event.wait()  # main thread will wait keyboard interrupt without spinning
    finally:
        print(ANSIStyler.style("\nBye!",
                               fore_color='yellow'))
