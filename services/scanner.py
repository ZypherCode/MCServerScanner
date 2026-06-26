import re
import ipaddress
from typing import NamedTuple
from threading import Lock

from PyQt6.QtCore import QObject, pyqtSignal
from concurrent.futures import (
    ThreadPoolExecutor,
    wait,
    FIRST_COMPLETED
)
from mcstatus import JavaServer
from mcstatus.responses import JavaStatusResponse


IP_PATTERN = r"^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$"


# class Server(NamedTuple):
#     ip: str
#     title: str
#     version: str
#     players_online: int
#     players_max: int
#     ping: float


class Scanner(QObject):
    progress = pyqtSignal(float)
    found = pyqtSignal(JavaStatusResponse, str, int)
    finished = pyqtSignal()

    def __init__(self, ip1: str, ip2: str, ports: range):
        super().__init__()
        if ports.start < 0 or ports.stop > 65535:
            raise ValueError("Ports must be in range from 0 to 65535.")

        if not bool(re.match(IP_PATTERN, ip1)) or not bool(re.match(IP_PATTERN, ip2)):
            raise ValueError("IP addres is invalid!")

        self.stop_required = False
        self.ip1 = ipaddress.ip_address(ip1)
        self.ip2 = ipaddress.ip_address(ip2) + 1
        self.ports = range(ports.start, ports.stop + 1)

        self.lock = Lock()
        self.errors = 0
        self.result = []
        self.delta_scans_counter = 0
        self.num_of_requests = (self.ports.stop - self.ports.start) * \
            abs(int(self.ip2) - int(self.ip1) + 1)

    def stop(self):
        self.stop_required = True

    def delta_scans(self):
        tmp = self.delta_scans_counter
        self.delta_scans_counter = 0
        return tmp

    def start_scan(self, max_workers=1000):
        completed = 0
        targets = self._iter_targets()
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            pending = set()

            try:
                for _ in range(max_workers):
                    ip, port = next(targets)

                    pending.add(
                        executor.submit(
                            self._scan_port,
                            ip,
                            port
                        )
                    )

            except StopIteration:
                pass

            while pending:
                done, pending = wait(
                    pending,
                    return_when=FIRST_COMPLETED
                )

                for future in done:
                    completed += 1
                    self.delta_scans_counter += 1
                    if completed % 1000 == 0:
                        self.progress.emit(
                            round(
                                completed /
                                self.num_of_requests *
                                100,
                                2
                            )
                        )

                    if self.stop_required:
                        executor.shutdown(
                            wait=False,
                            cancel_futures=True
                        )

                        self.finished.emit()
                        return

                    try:
                        ip, port = next(targets)

                        pending.add(
                            executor.submit(
                                self._scan_port,
                                ip,
                                port
                            )
                        )

                    except StopIteration:
                        pass

        self.finished.emit()

    def _iter_targets(self):
        for ip_int in range(int(self.ip1), int(self.ip2) + 1):
            ip = str(ipaddress.ip_address(ip_int))
            for port in self.ports:
                yield ip, port

    def _scan_port(self, ip, port):
        try:
            server = JavaServer.lookup(f"{ip}:{port}", timeout=0.5)
            status = server.status()
            with self.lock:
                self.result.append(status)
                self.found.emit(status, ip, port)

        except Exception as e:
            with self.lock:
                self.errors += 1


if __name__ == "__main__":
    scanner = Scanner('147.185.221.22', range(64600, 64660))
    result = scanner.start_scan()
    print(result)
