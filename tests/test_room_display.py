"""Exercise the room view over a real local HTTP request, without a bridge."""
import sys
import threading
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
import hoval_status as dashboard


def test_room_is_read_only(monkeypatch):
    def unexpected(*args):
        raise AssertionError("Rendering the HTML must not access the panel")
    monkeypatch.setattr(dashboard, "display_api", unexpected)
    monkeypatch.setattr(dashboard, "display_set_api", unexpected)
    with dashboard.Server(("127.0.0.1", 0), dashboard.H) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_address[1]}/wohnraum", timeout=5) as response:
                assert response.headers["Cache-Control"] == "no-store"
                assert response.headers.get_content_type() == "text/html"
                body = response.read().decode()
                assert body == dashboard.ROOM_PAGE
                assert "fetch('/api/display'," in body
                assert "/api/display/set" not in body
                assert "POST" not in body
        finally:
            server.shutdown()
            worker.join(timeout=5)
