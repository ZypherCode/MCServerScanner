from datetime import datetime, timedelta

from PyQt6.QtCore import QThread, QTimer, QObject, pyqtSignal

from services import ServerStorage, Scanner, Refresher
from models import ServerInfo


class Controller(QObject):
    update_progress = pyqtSignal(float, object, object, int)
    servers_updated = pyqtSignal(object)
    on_found = pyqtSignal(object)
    scan_finished = pyqtSignal(object, int)
    refresh_finished = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.server_storage = ServerStorage()
        self.scanner = None

        self.is_scanning = False
        self.is_refreshing = False
        self.req_per_second = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_timer)

        try:
            to_refresh = []
            with open("favorites.txt", "r") as f:
                for server in f.readlines():
                    to_refresh.append(server.strip())
            self.refresh_servers(list(to_refresh), True)
        except FileNotFoundError:
            pass

    def refresh_servers(self, servers: list[str] | None = None, favorits: bool = False):
        if self.is_refreshing:
            return

        if not servers:
            if self.server_storage.is_not_empty():
                servers = self.server_storage.all().addresses()
            else:
                return

        self.is_refreshing = True
        self.refresher = Refresher(servers, favorits)
        self.refresh_thread = QThread()
        self.refresher.moveToThread(self.refresh_thread)
        self.refresh_thread.started.connect(self.refresher.start_refresh)
        self.refresher.finished.connect(self._refresh_finished)

        self.refresh_thread.start()

    def start_scan(self, ip1: str, ip2: str, ports: range):
        if self.is_scanning:
            self.scanner.stop()
            return

        self.found = 0
        self.scan_time = timedelta()
        self.timer.start(1000)
        self.is_scanning = True

        self.thread = QThread()
        self.scanner = Scanner(ip1, ip2, ports)
        self.scanner.moveToThread(self.thread)
        self.scanner.progress.connect(self._update_progress)
        self.scanner.found.connect(self._on_found)
        self.scanner.finished.connect(self._scan_finished)

        self.thread.started.connect(self.scanner.start_scan)
        self.thread.start()

    def stop_scan(self):
        self.scanner.stop()

    def _on_found(self, status, ip, port):
        self.found += 1
        address = f"{ip}:{port}"
        server = ServerInfo(address, status)
        self.server_storage.add(server)
        self.on_found.emit(server)

    def _update_timer(self):
        self.scan_time += timedelta(seconds=1)
        self.req_per_second = self.scanner.delta_scans()

    def _update_progress(self, percent: float):
        try:
            eta = timedelta(seconds=int(
                (100 - percent) / (percent / self.scan_time.total_seconds())))
        except ZeroDivisionError:
            eta = timedelta()

        self.update_progress.emit(percent, self.scan_time, eta, self.found)

    def _scan_finished(self):
        self.thread.quit()
        self.is_scanning = False
        self.timer.stop()

        self.scan_finished.emit(self.scan_time, self.found)

    def _refresh_finished(self, servers):
        self.refresh_thread.quit()
        self.is_refreshing = False
        self.server_storage.add_servers(servers)

        self.refresh_finished.emit()
