from threading import Lock
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QObject, pyqtSignal
from mcstatus import JavaServer
from mcstatus.responses import JavaStatusResponse, JavaStatusPlayers, JavaStatusVersion
from mcstatus.motd import Motd

from models.server_info import ServerInfo


def make_empty_server(e):
    return JavaStatusResponse(
        players=JavaStatusPlayers(
            online=0,
            max=0,
            sample=[]
        ),
        version=JavaStatusVersion(
            name="Unknown",
            protocol=0
        ),
        motd=Motd.parse(f"§cSERVER UNAVAILABLE - {e}"),
        raw={
            "version": {
                "name": "Unknown",
                "protocol": 0
            },
            "players": {
                "max": 0,
                "online": 0,
                "sample": []
            },
            "description": {
                "text": "!SERVER UNAVAILABLE!"
            },
            "favicon": None,
            "enforcesSecureChat": False,
            "previewsChat": False
        },
        latency=-1,
        enforces_secure_chat=False,
        icon=None,
        forge_data=None
    )


class Refresher(QObject):
    finished = pyqtSignal(object)

    def __init__(self, servers: list[str], favorits: bool = False):
        super().__init__()
        self.servers = [(server.split(':')[0], int(server.split(':')[1]))
                        for server in servers]
        self.favorits = favorits
        self.lock = Lock()

    def start_refresh(self, max_workers=100):
        self.result = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(self._scan_port, ip, port)
                       for ip, port in self.servers]

            for future in as_completed(futures):
                pass

        self.is_refreshing = False
        self.finished.emit(self.result)

    def _scan_port(self, ip, port):
        address = f"{ip}:{port}"
        try:
            server = JavaServer.lookup(address, timeout=0.5)
            status = server.status()

        except Exception as e:
            status = make_empty_server(e)

        finally:
            with self.lock:
                self.result.append(ServerInfo(address, status, self.favorits))
