"""Print server clients: Moonraker (Mainsail, Fluidd) and OctoPrint."""
from .moonraker import Moonraker, MoonrakerError, connect as connect_moonraker  # noqa: F401
from .octoprint import OctoPrint, OctoPrintError  # noqa: F401

KINDS = {
    "moonraker": {"label": "Moonraker (Mainsail, Fluidd)", "needs_key": False, "can_write": True},
    "octoprint": {"label": "OctoPrint", "needs_key": True, "can_write": False},
}

ERRORS = (MoonrakerError, OctoPrintError)


def client(server):
    """server: {"type", "url", "api_key"} from the printer profile."""
    if not server or not server.get("url"):
        return None
    if server.get("type") == "octoprint":
        return OctoPrint(server["url"], server.get("api_key"))
    return Moonraker(server["url"], server.get("api_key"))


def test(server):
    """Probe an address. Returns (client, info). Moonraker also tries port 7125."""
    if server.get("type") == "octoprint":
        c = OctoPrint(server["url"], server.get("api_key"))
        return c, c.probe()
    return connect_moonraker(server["url"], server.get("api_key"))
