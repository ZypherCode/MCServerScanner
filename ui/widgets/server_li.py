from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QToolButton,
    QHBoxLayout,
    QVBoxLayout,
    QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal


class CustomWidget(QWidget):
    favorite_clicked = pyqtSignal(str)

    def __init__(
        self,
        name="Unknown Server",
        address="127.0.0.1:25565",
        version="1.0",
        favicon=None,
        players_online=0,
        players_max=20,
        ping=0,
        in_favourites=False,
        parent=None
    ):
        super().__init__(parent)
        self.address = address
        self.favicon = favicon

        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)

        # favicon
        self.icon_label = QLabel("?")
        if favicon:
            self.icon_label.setPixmap(favicon)
        self.icon_label.setFixedSize(48, 48)
        self.icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        # левая часть
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        self.name_label = QLabel(name)
        self.name_label.setStyleSheet(
            "font-weight: bold;"
        )

        self.details_label = QLabel(
            f"{address} • "
            f"{version} • "
            f"{players_online}/{players_max} • "
            f"{ping:.0f} ms"
        )

        info_layout.addWidget(self.name_label)
        info_layout.addWidget(self.details_label)

        spacer = QWidget()
        spacer.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred
        )

        # избранное
        self.favorite_btn = QToolButton()
        self.favorite_btn.setCheckable(True)
        self.favorite_btn.setText("★" if in_favourites else "☆")
        self.favorite_btn.clicked.connect(
            lambda: self.favorite_clicked.emit(self.address)
        )

        self.favorite_btn.toggled.connect(
            lambda checked:
            self.favorite_btn.setText(
                "★" if self.favorite_btn.text() == "☆" else "☆"
            )
        )

        root.addWidget(self.icon_label)
        root.addLayout(info_layout)
        root.addWidget(spacer)
        root.addWidget(
            self.favorite_btn,
            alignment=Qt.AlignmentFlag.AlignTop
        )
