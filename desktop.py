import socket, subprocess, sys, time
import urllib.request
from pathlib import Path
import webview

def wait_until_ready(server: subprocess.Popen, port: int, timeout: int = 60) -> None:
    """Streamlit needs a while to start, so opening a window early shows an error. This function repeats checks 
    on Streamlit's readiness status."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.poll() is not None: # i.e. an exit code exists and poll() returns it
            raise RuntimeError('Streamlit stopped while starting')
        try:
            url = f'http://127.0.0.1:{port}/_stcore/health'
            with urllib.request.urlopen(url, timeout = 2) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.3)
    raise RuntimeError('Streamlit took too long to start')

def main():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]

    folder = Path(__file__).resolve().parent
    server = subprocess.Popen(
        [sys.executable, '-m', 'streamlit', 'run', 'app.py', # Command lines = python -m streamlit run app.py + additionals
        '--server.headless', 'true',
        '--server.address', '127.0.0.1',
        '--server.port', str(port)],
        cwd = folder,
    )
    try:
        webview.settings['ALLOW_DOWNLOADS'] = True
        webview.create_window('LazySatelliteAssistant', f'http://127.0.0.1:{port}',
                            width = 1400, height = 900, confirm_close = True)

        wait_until_ready(server, port)
        path = Path(__file__).resolve().parent / 'LazySatelliteAssistant_Icon.ico'
        webview.start(icon = str(path))
    finally:
        server.terminate()
        try:
            server.wait(timeout = 5)
        except subprocess.TimeoutExpired:
            server.kill()

if __name__ == '__main__':
    main()