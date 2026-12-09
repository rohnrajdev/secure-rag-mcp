"""Open the chat UI and ask every answer-key question there.

The terminal only starts the server. Questions, keys, and answers stay in the browser.
"""

import os
import socket
import sys
import threading
import time
import webbrowser

from secure_rag_mcp.auth import install_team_keys, make_team_keys


def main() -> None:
    preferred = int(os.environ.get("RAG_PORT", "8000"))
    port = preferred if not _port_open(preferred) else _free_port()
    if port != preferred:
        print(f"Port {preferred} is in use. The chat UI is on {port}.", flush=True)

    install_team_keys(make_team_keys())
    os.environ["RAG_DEMO"] = "1"
    os.environ["RAG_HOST"] = "127.0.0.1"

    import uvicorn

    from secure_rag_mcp.api import app, demo_finished

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    if not _wait_for_port(port):
        raise SystemExit("The chat UI did not start.")

    limit = os.environ.get("DEMO_LIMIT", "")
    url = f"http://127.0.0.1:{port}/?demo=1" + (f"&limit={limit}" if limit else "")
    print(f"Chat UI: {url}", flush=True)
    count = limit or "44"
    print(f"Asking {count} questions in the browser. Keys switch between hr, finance, and all.", flush=True)
    webbrowser.open(url)
    demo_finished.wait()
    server.should_exit = True
    print("The browser finished. Scores are in eval/results/.", flush=True)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), 0.3):
            return True
    except OSError:
        return False


def _wait_for_port(port: int) -> bool:
    for _ in range(50):
        if _port_open(port):
            return True
        time.sleep(0.1)
    return False


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
