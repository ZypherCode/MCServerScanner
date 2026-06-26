import sys
import base64
import datetime

from PyQt6 import uic  # Импортируем uic
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QListWidgetItem, QMessageBox, QTableWidgetItem)
from PyQt6.QtCore import QRegularExpression, QThread, QTimer
from PyQt6.QtGui import QRegularExpressionValidator, QPixmap, QCloseEvent
from mcstatus.responses import JavaStatusResponse

from models.server_info import ServerInfo
from services.scanner import Scanner
from services.refresher import Refresher
from ui.widgets.server_li import CustomWidget


port_regex = QRegularExpression(
    r"^(0|[1-9]\d{0,3}|[1-5]\d{4}|6[0-4]\d{3}|65[0-4]\d{2}|655[0-2]\d|6553[0-5])$")
ip_regex = QRegularExpression(
    r"^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$")
port_validator = QRegularExpressionValidator(port_regex)
ip_validator = QRegularExpressionValidator(ip_regex)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi('ui/mainwindow.ui', self)  # Загружаем дизайн

        self.is_scanning = False
        self.is_refreshing = False
        self.ports_range = range(0, 65535)
        self.seconds = 1
        self.req_per_second = 0
        self.servers = dict()
        self.versions = set()

        self.port1_edit.setValidator(port_validator)
        self.port2_edit.setValidator(port_validator)

        self.ip1_edit.setValidator(ip_validator)
        self.ip1_edit.setFocus()
        self.ip2_edit.setValidator(ip_validator)
        self.ip2_edit.setVisible(False)

        self.start_scan_btn.clicked.connect(self.start_scan)
        self.reset_btn.clicked.connect(self.reset_filters)
        self.buttonGroup_2.buttonToggled.connect(self.on_ports_mode_select)
        self.set_ip_range.toggled.connect(self.set_ip_range_toggled)
        self.en_max_ping.toggled.connect(self.set_max_ping)

        self.line_search.textEdited.connect(self.apply_filters)
        self.combo_vers.currentTextChanged.connect(self.apply_filters)
        self.combo_sort.currentTextChanged.connect(self.apply_filters)
        self.combo_core.currentTextChanged.connect(self.apply_filters)
        self.combo_type.currentTextChanged.connect(self.apply_filters)
        self.check_has_players.toggled.connect(self.apply_filters)
        self.check_has_favicon.toggled.connect(self.apply_filters)
        self.check_saved.toggled.connect(self.apply_filters)
        self.check_aviable.toggled.connect(self.apply_filters)
        self.inverse_sort.toggled.connect(self.apply_filters)

        self.refresh_btn.clicked.connect(self.refresh_servers)
        self.clear_btn.clicked.connect(lambda _: self.clear(self.clear_btn))
        self.clear_all_btn.clicked.connect(
            lambda _: self.clear(self.clear_all_btn))

        self.servers_list_widget.currentItemChanged.connect(
            self.server_list_selection)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_timer)

        try:
            to_refresh = []
            with open("favorites.txt", "r") as f:
                for server in f.readlines():
                    to_refresh.append(server.strip())
            self.refresh_servers(None, list(to_refresh), True)
        except FileNotFoundError:
            pass

    def start_scan(self, button):
        if self.is_scanning:
            self.scanner.stop()
            return

        self.found = 0
        self.seconds = 1
        self.timer.start(1000)

        self.is_scanning = True
        self.start_scan_btn.setText("Stop")

        self.set_ip_range.setEnabled(not self.is_scanning)
        self.ip1_edit.setEnabled(not self.is_scanning)
        self.ip2_edit.setEnabled(not self.is_scanning)
        self.port1_edit.setEnabled(not self.is_scanning)
        self.port2_edit.setEnabled(not self.is_scanning)
        self.ports_group_box.setEnabled(not self.is_scanning)

        if self.ports_range_rbt.isChecked():
            self.ports_range = range(
                int(self.port1_edit.text()), int(self.port2_edit.text()))
        else:
            self.ports_range = range(
                int(self.port1_edit.text()), int(self.port1_edit.text()))

        if self.set_ip_range.isChecked():
            self.scanner = Scanner(self.ip1_edit.text(),
                                   self.ip2_edit.text(), self.ports_range)
        else:
            self.scanner = Scanner(self.ip1_edit.text(),
                                   self.ip1_edit.text(), self.ports_range)
        self.thread = QThread()
        self.scanner.moveToThread(self.thread)
        self.thread.started.connect(self.scanner.start_scan)
        self.scanner.progress.connect(self.update_progress)
        self.scanner.found.connect(self.on_found)
        self.scanner.finished.connect(self.scan_finished)

        self.thread.start()

    def scan_finished(self):
        self.thread.quit()
        self.is_scanning = False
        self.timer.stop()

        self.start_scan_btn.setText("Start scanning")
        self.statusbar.showMessage(
            f"Completed in {datetime.timedelta(seconds=self.seconds)}s, found: {self.found}")
        self.progressBar.setValue(100)
        self.set_ip_range.setEnabled(not self.is_scanning)
        self.ip1_edit.setEnabled(not self.is_scanning)
        self.ip2_edit.setEnabled(not self.is_scanning)

        if not self.port_default_rbt.isChecked():
            self.port1_edit.setEnabled(not self.is_scanning)

        if self.ports_range_rbt.isChecked():
            self.port2_edit.setEnabled(not self.is_scanning)

        self.ports_group_box.setEnabled(not self.is_scanning)

    def update_progress(self, percent: float):
        try:
            eta = datetime.timedelta(seconds=int(
                (100 - percent) / (percent / self.seconds)))
        except ZeroDivisionError:
            eta = "??:??:??"

        self.progressBar.setValue(int(percent))
        self.statusbar.showMessage(
            f"Scanned: {percent: .2f}%, found: {self.found}; " +
            f"{self.req_per_second}ports/s, {datetime.timedelta(seconds=self.seconds)}s passed, {eta}s eta")

    def update_timer(self):
        self.seconds += 1
        self.req_per_second = self.scanner.delta_scans()

    def refresh_servers(self, button=None, servers: list[str] | None = None, favorits: bool = False):
        if self.is_refreshing:
            return

        if not servers:
            if self.servers:
                servers = list(self.servers.keys())
            else:
                return

        self.is_refreshing = True
        self.refresher = Refresher(servers, favorits)
        self.refresh_thread = QThread()
        self.refresher.moveToThread(self.refresh_thread)
        self.refresh_thread.started.connect(self.refresher.start_refresh)
        self.refresher.finished.connect(self.refresh_finished)

        self.refresh_thread.start()

    def refresh_finished(self, servers):
        self.refresh_thread.quit()
        self.is_refreshing = False
        for server in servers:
            if server.address in self.servers:
                self.servers[server.address].status = server.status
            else:
                self.servers[server.address] = server

        self.apply_filters()

    def clear(self, button):
        if button is self.clear_btn:
            to_delete = []
            for address, server in self.servers.items():
                if not server.favorite:
                    to_delete.append(address)
            for address in to_delete:
                self.servers.pop(address)
        else:
            self.servers.clear()

        self.apply_filters()

    def reset_filters(self, button):
        self.line_search.clear()
        self.combo_vers.setCurrentIndex(0)
        self.combo_sort.setCurrentIndex(0)
        self.combo_core.setCurrentIndex(0)
        self.combo_type.setCurrentIndex(0)
        self.en_max_ping.setChecked(False)
        self.check_saved.setChecked(False)
        self.inverse_sort.setChecked(False)
        self.check_has_players.setChecked(False)
        self.check_has_favicon.setChecked(False)

        self.apply_filters()

    def apply_filters(self, *args):
        self.servers_list_widget.clear()

        filtered = list()
        for address, server in self.servers.items():
            if self.combo_vers.currentText() != "Any version":
                if server.status.version.name != self.combo_vers.currentText():
                    continue

            if self.combo_core.currentText() != "Any core":
                if self.combo_core.currentText() == "Vanilla" and server.status.forge_data:
                    continue
                elif self.combo_core.currentText() == "Modded" and not server.status.forge_data:
                    continue

            if self.combo_type.currentText() != "Any type":
                is_lan = (
                    server.status.players.max == 8
                    and " - " in server.status.motd.to_plain()
                )

                if self.combo_type.currentText() == "LAN server" and not is_lan:
                    continue

                if self.combo_type.currentText() == "Public server" and is_lan:
                    continue
            if self.check_aviable.isChecked() and server.status.latency < 0:
                continue
            if self.check_has_players.isChecked() and not server.status.players.online:
                continue
            if self.check_has_favicon.isChecked() and not server.status.icon:
                continue
            if self.check_saved.isChecked() and not server.favorite:
                continue
            if self.en_max_ping.isChecked() and server.status.latency > self.max_ping.value():
                continue

            if self.line_search.text().lower() and self.line_search.text() not in server.status.motd.to_plain().lower():
                continue

            filtered.append(server)

        match self.combo_sort.currentText():
            case "Ping":
                def key(x): return x.status.latency
            case "Online":
                def key(x): return x.status.players.online
            case "MOTD":
                def key(x): return x.status.motd.to_plain()
            case "Version":
                def key(x): return x.status.version.protocol

        # I use XOR (^) here because I would like to see servers with
        # more online on the top when `inverse` is unchecked and vice versa
        filtered.sort(key=key, reverse=self.inverse_sort.isChecked()
                      ^ (self.combo_sort.currentText() == "Online"))

        for item in filtered:
            self.add_item_to_servers_list_widget(item)

        self.label_num.setText(
            f"{len(filtered)}/{len(self.servers)} servers displayed")

    def on_found(self, status: JavaStatusResponse, ip: str, port: int):
        self.found += 1
        address = f"{ip}:{port}"
        if address in self.servers:
            return

        self.servers[address] = ServerInfo(address, status)
        if status.version.name not in self.versions:
            self.versions.add(status.version.name)
            self.combo_vers.addItem(status.version.name)

        self.apply_filters()

    def server_list_selection(self, current_item, previous_item):
        if current_item is None:
            return

        li = self.servers_list_widget.itemWidget(current_item)
        if li is None:
            return

        status = self.servers[li.address].status

        try:
            #  Sometimes there are problems with colors
            motd = status.motd.to_html()
        except KeyError:
            motd = status.motd.to_plain()

        if li.favicon:
            self.selected_icon.setPixmap(li.favicon)
        else:
            self.selected_icon.setText("No icon")
        self.textBrowser.setHtml(f"{li.address}"
                                 f"{motd}"
                                 f"Version: {status.version.name} ({status.version.protocol})<br>"
                                 f"Players: {status.players.online}/{status.players.max}<br>"
                                 f"Ping: {int(status.latency)}<br>"
                                 f"{"Most likely Vanilla" if not status.forge_data else "Modded"}")

        self.players_table.clearContents()
        self.players_table.setRowCount(0)
        if status.players.sample:
            for player in status.players.sample:
                current_row_count = self.players_table.rowCount()
                self.players_table.insertRow(current_row_count)

                name_item = QTableWidgetItem(player.name)
                role_item = QTableWidgetItem(player.id)
                head_item = QTableWidgetItem("")

                # 4. Assign items to the specific row and column indices
                self.players_table.setItem(current_row_count, 0, name_item)
                self.players_table.setItem(current_row_count, 1, role_item)
                self.players_table.setItem(current_row_count, 2, head_item)

    def add_item_to_servers_list_widget(self, server: ServerInfo):
        status = server.status
        item = QListWidgetItem()
        self.servers_list_widget.addItem(item)

        pixmap = None
        raw_bytes = server.bytes_icon()
        if raw_bytes:
            pixmap = QPixmap()
            pixmap.loadFromData(raw_bytes)

        custom_widget = CustomWidget(status.motd.to_plain(),
                                     server.address, status.version.name, pixmap, status.players.online,
                                     status.players.max, int(status.latency), server.favorite)
        custom_widget.favorite_clicked.connect(self.on_favorite_clicked)
        item.setSizeHint(custom_widget.sizeHint())
        self.servers_list_widget.setItemWidget(item, custom_widget)

    def on_favorite_clicked(self, address):
        favorite = self.servers[address].favorite
        self.servers[address].favorite = not favorite

    def on_ports_mode_select(self, button, checked):
        if checked:
            if button is self.ports_range_rbt:
                self.port1_edit.setEnabled(True)
                self.port2_edit.setEnabled(True)
                self.port2_edit.setVisible(True)
            elif button is self.port_default_rbt:
                self.port1_edit.setText('25565')
                self.port1_edit.setEnabled(False)
                self.port2_edit.setVisible(False)
                self.port2_edit.setEnabled(False)
            elif button is self.port_manual_rbt:
                self.port1_edit.setEnabled(True)
                self.port2_edit.setVisible(False)
                self.port2_edit.setEnabled(False)
            self.ports_range = range(
                int(self.port1_edit.text()), int(self.port2_edit.text()))

    def set_ip_range_toggled(self, checked):
        self.ip2_edit.setEnabled(checked)
        self.ip2_edit.setVisible(checked)

    def set_max_ping(self, checked):
        self.max_ping.setEnabled(checked)

    def closeEvent(self, event: QCloseEvent):
        reply = QMessageBox.question(
            self,
            "Exit",
            "Are you sure you want to quit?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.thread.quit()
            except AttributeError:
                pass

            try:
                self.refresh_thread.quit()
            except AttributeError:
                pass

            with open("favorites.txt", "w") as f:
                lines = []
                for address, server in self.servers.items():
                    if server.favorite:
                        lines.append(address + '\n')

                f.writelines(lines)

            event.accept()
        else:
            event.ignore()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = MainWindow()
    ex.show()
    sys.exit(app.exec())
