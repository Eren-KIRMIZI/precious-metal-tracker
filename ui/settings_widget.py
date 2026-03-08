from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QLabel, QLineEdit, QSpinBox, QCheckBox,
    QPushButton, QHBoxLayout, QMessageBox
)
from PyQt6.QtCore import pyqtSignal
import json
import os

SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "assets",
    "settings.json"
)

DEFAULT_SETTINGS = {
    "refresh_interval": 30,
    "desktop_notifications": True,
    "telegram_enabled": False,
    "telegram_token": "",
    "telegram_chat_id": "",
    "show_signals": True,
    "auto_save_prices": True,
}


def load_settings() -> dict:
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r") as f:
                return {**DEFAULT_SETTINGS, **json.load(f)}
        except Exception:
            pass
    return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH, "w") as f:
        json.dump(settings, f, indent=2)


class SettingsWidget(QWidget):
    """Application settings panel."""

    settings_changed = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = load_settings()
        self._setup_ui()
        self._load_values()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(20)

        # ── General ──
        general_group = QGroupBox("GENERAL")
        general_form  = QFormLayout(general_group)
        general_form.setSpacing(12)

        self.refresh_spin = QSpinBox()
        self.refresh_spin.setRange(5, 3600)
        self.refresh_spin.setSuffix(" sec")
        self.refresh_spin.setFixedWidth(120)
        general_form.addRow("Refresh Interval:", self.refresh_spin)

        self.desktop_notif = QCheckBox("Enable desktop notifications")
        general_form.addRow("Notifications:", self.desktop_notif)

        self.auto_save = QCheckBox("Auto-save prices to database")
        general_form.addRow("Data:", self.auto_save)

        self.show_signals = QCheckBox("Show trading signals")
        general_form.addRow("Signals:", self.show_signals)

        layout.addWidget(general_group)

        # ── Telegram ──
        tg_group = QGroupBox("TELEGRAM NOTIFICATIONS")
        tg_form  = QFormLayout(tg_group)
        tg_form.setSpacing(12)

        self.tg_enabled = QCheckBox("Enable Telegram notifications")
        tg_form.addRow("Enable:", self.tg_enabled)

        self.tg_token = QLineEdit()
        self.tg_token.setPlaceholderText("Bot token from @BotFather")
        self.tg_token.setEchoMode(QLineEdit.EchoMode.Password)
        tg_form.addRow("Bot Token:", self.tg_token)

        self.tg_chat_id = QLineEdit()
        self.tg_chat_id.setPlaceholderText("Your chat ID")
        tg_form.addRow("Chat ID:", self.tg_chat_id)

        tg_test_btn = QPushButton("Send Test Message")
        tg_test_btn.clicked.connect(self._test_telegram)
        tg_form.addRow("", tg_test_btn)

        help_label = QLabel(
            "How to get your chat ID: message @userinfobot on Telegram"
        )
        help_label.setObjectName("statusLabel")
        help_label.setWordWrap(True)
        tg_form.addRow("", help_label)

        layout.addWidget(tg_group)

        layout.addStretch()

        # ── Save Button ──
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("primaryBtn")
        save_btn.setFixedWidth(150)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _load_values(self):
        s = self.settings
        self.refresh_spin.setValue(s.get("refresh_interval", 30))
        self.desktop_notif.setChecked(s.get("desktop_notifications", True))
        self.auto_save.setChecked(s.get("auto_save_prices", True))
        self.show_signals.setChecked(s.get("show_signals", True))
        self.tg_enabled.setChecked(s.get("telegram_enabled", False))
        self.tg_token.setText(s.get("telegram_token", ""))
        self.tg_chat_id.setText(s.get("telegram_chat_id", ""))

    def _save(self):
        self.settings.update({
            "refresh_interval":      self.refresh_spin.value(),
            "desktop_notifications": self.desktop_notif.isChecked(),
            "auto_save_prices":      self.auto_save.isChecked(),
            "show_signals":          self.show_signals.isChecked(),
            "telegram_enabled":      self.tg_enabled.isChecked(),
            "telegram_token":        self.tg_token.text().strip(),
            "telegram_chat_id":      self.tg_chat_id.text().strip(),
        })
        save_settings(self.settings)
        self.settings_changed.emit(self.settings)
        QMessageBox.information(self, "Saved", "Settings saved successfully.")

    def _test_telegram(self):
        from utils.notifier import send_telegram_notification
        token   = self.tg_token.text().strip()
        chat_id = self.tg_chat_id.text().strip()

        if not token or not chat_id:
            QMessageBox.warning(self, "Missing", "Enter both token and chat ID.")
            return

        send_telegram_notification(token, chat_id, "Precious Metal Tracker connected!")
        QMessageBox.information(self, "Test Sent", "Test message sent to Telegram.")

    def get_settings(self) -> dict:
        return self.settings.copy()
