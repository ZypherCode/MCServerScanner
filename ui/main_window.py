import sys
from datetime import timedelta

from PyQt6 import uic
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QListWidgetItem, QMessageBox, QTableWidgetItem)
from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QRegularExpressionValidator, QPixmap, QCloseEvent

from models import ServerInfo, Filters
from controller import Controller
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
        uic.loadUi('ui/mainwindow.ui', self)

        self.req_per_second = 0
        self.versions = set()

        self.controller = Controller()
        self.controller.update_progress.connect(self.update_progress)
        self.controller.on_found.connect(self.on_found)
        self.controller.scan_finished.connect(self.scan_finished)
        self.controller.refresh_finished.connect(self.refresh_finished)

        self.port1_edit.setValidator(port_validator)
        self.port2_edit.setValidator(port_validator)

        self.ip1_edit.setValidator(ip_validator)
        self.ip1_edit.setFocus()
        self.ip2_edit.setValidator(ip_validator)
        self.ip2_edit.setVisible(False)

        self.start_scan_btn.clicked.connect(self.start_scan_pressed)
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

        # TODO Group clear buttons
        self.clear_btn.clicked.connect(lambda _: self.clear(self.clear_btn))
        self.clear_all_btn.clicked.connect(
            lambda _: self.clear(self.clear_all_btn))

        self.servers_list_widget.currentItemChanged.connect(
            self.server_list_selection)

    def start_scan_pressed(self, _):
        if self.controller.is_scanning:
            self.controller.stop_scan()
            return

        self.start_scan_btn.setText("Stop")
        self.set_ip_range.setEnabled(not self.controller.is_scanning)
        self.ip1_edit.setEnabled(not self.controller.is_scanning)
        self.ip2_edit.setEnabled(not self.controller.is_scanning)
        self.port1_edit.setEnabled(not self.controller.is_scanning)
        self.port2_edit.setEnabled(not self.controller.is_scanning)
        self.ports_group_box.setEnabled(not self.controller.is_scanning)

        if self.ports_range_rbt.isChecked():
            ports_range = range(
                int(self.port1_edit.text()), int(self.port2_edit.text()))
        else:
            ports_range = range(
                int(self.port1_edit.text()), int(self.port1_edit.text()))

        ip1 = self.ip1_edit.text()
        if self.set_ip_range.isChecked():
            ip2 = self.ip2_edit.text()
        else:
            ip2 = self.ip1_edit.text()

        self.controller.start_scan(ip1, ip2, ports_range)

    def scan_finished(self, time: timedelta, found: int):
        self.start_scan_btn.setText("Start scanning")
        self.statusbar.showMessage(
            f"Completed in {time}s, found: {found}")
        self.progressBar.setValue(100)
        self.set_ip_range.setEnabled(not self.controller.is_scanning)
        self.ip1_edit.setEnabled(not self.controller.is_scanning)
        self.ip2_edit.setEnabled(not self.controller.is_scanning)

        if not self.port_default_rbt.isChecked():
            self.port1_edit.setEnabled(not self.controller.is_scanning)

        if self.ports_range_rbt.isChecked():
            self.port2_edit.setEnabled(not self.controller.is_scanning)

        self.ports_group_box.setEnabled(not self.controller.is_scanning)

    def update_progress(self, percent: float, passed: timedelta, eta: timedelta, found: int):
        self.progressBar.setValue(int(percent))
        self.statusbar.showMessage(
            f"Scanned: {percent: .2f}%, found: {found}; " +
            f"{self.controller.req_per_second}ports/s, {passed}s passed, {eta}s eta")

    def refresh_servers(self, button=None, servers: list[str] | None = None, favorits: bool = False):
        self.controller.refresh_servers(servers, favorits)

    def refresh_finished(self):
        self.apply_filters()

    # TODO Remove clearing to the controller
    def clear(self, button):
        if button is self.clear_btn:
            to_delete = []
            for server in self.controller.server_storage.all():
                if not server.favorite:
                    to_delete.append(server.address)
            for address in to_delete:
                self.controller.server_storage.remove(address)
        else:
            self.controller.server_storage.clear()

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
        search_line = self.line_search.text().lower()
        max_ping = self.max_ping.value() if self.en_max_ping.isChecked() else 0

        aviable_only = self.check_aviable.isChecked()
        has_players_only = self.check_has_players.isChecked()
        has_icon_only = self.check_has_favicon.isChecked()
        favorites_only = self.check_saved.isChecked()

        combo_vers_text = self.combo_vers.currentText()
        version = combo_vers_text if combo_vers_text != "Any version" else None

        combo_core_text = self.combo_core.currentText()
        modded = combo_core_text == "Modded" if combo_core_text != "Any core" else None

        combo_type_text = self.combo_type.currentText()
        public = combo_type_text == "Public server" if combo_type_text != "Any type" else None

        sort_type = self.combo_sort.currentText()
        reverse_sort = self.inverse_sort.isChecked()

        filters = Filters(
            version, modded, public, aviable_only, has_players_only, has_icon_only,
            favorites_only, max_ping, search_line, sort_type, reverse_sort
        )

        filtered = self.controller.server_storage.filtered(filters)

        self.servers_list_widget.clear()
        for item in filtered:
            self.add_item_to_servers_list_widget(item)

        self.label_num.setText(
            f"{len(filtered)}/{len(self.controller.server_storage)} servers displayed")

    def on_found(self, server: ServerInfo):
        if server.status.version.name not in self.versions:
            self.versions.add(server.status.version.name)
            self.combo_vers.addItem(server.status.version.name)

        self.apply_filters()

    def server_list_selection(self, current_item, previous_item):
        if current_item is None:
            return

        li = self.servers_list_widget.itemWidget(current_item)
        if li is None:
            return

        status = self.controller.server_storage.get(li.address).status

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

    def set_ip_range_toggled(self, checked):
        self.ip2_edit.setEnabled(checked)
        self.ip2_edit.setVisible(checked)

    def set_max_ping(self, checked):
        self.max_ping.setEnabled(checked)

    def closeEvent(self, event: QCloseEvent):
        event.accept()
        return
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
