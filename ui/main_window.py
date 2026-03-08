import sys, os, logging
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTabWidget, QFrame,
    QStatusBar, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QObject, QRectF
from PyQt6.QtGui  import QPainter, QColor, QLinearGradient, QBrush, QPainterPath, QPen, QFont

from data.price_fetcher import get_prices, get_change
from database.db        import save_prices, get_all_alerts
from signals.strategy   import get_signal, check_alerts, get_display_signal_from_alerts
from utils.notifier     import notifier
from ui.alerts_widget   import AlertsWidget
from ui.metal_card      import MetalCard
from ui.history_widget  import HistoryWidget
from ui.settings_widget import SettingsWidget

logger = logging.getLogger(__name__)
METALS = ["Gold", "Silver", "Platinum", "Palladium"]
ACCENT = {"Gold": "#e8c547", "Silver": "#7eb8e0", "Platinum": "#3dd4d4", "Palladium": "#b87ee8"}


class PriceFetchWorker(QObject):
    prices_fetched  = pyqtSignal(dict)
    changes_fetched = pyqtSignal(dict)
    error_occurred  = pyqtSignal(str)
    finished        = pyqtSignal()

    def run(self):
        try:
            prices  = get_prices()
            changes = {m: get_change(m) for m in prices}
            self.prices_fetched.emit(prices)
            self.changes_fetched.emit(changes)
        except Exception as e:
            self.error_occurred.emit(str(e))
        finally:
            self.finished.emit()


class LogoWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(275, 40)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy, s = 14, 20, 8
        d = QPainterPath()
        d.moveTo(cx, cy - s); d.lineTo(cx + s, cy)
        d.lineTo(cx, cy + s); d.lineTo(cx - s, cy); d.closeSubpath()
        g = QLinearGradient(cx - s, cy - s, cx + s, cy + s)
        g.setColorAt(0, QColor("#f0d060")); g.setColorAt(1, QColor("#b8860b"))
        p.fillPath(d, QBrush(g))
        p.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        tg = QLinearGradient(34, 0, 275, 0)
        tg.setColorAt(0, QColor("#ffe070")); tg.setColorAt(1, QColor("#e8b84a"))
        p.setPen(QPen(QBrush(tg), 1))
        p.drawText(34, 0, 245, 40,
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   "PRECIOUS METAL TRACKER")
        p.end()


class SignalPanel(QFrame):
    SIG = {"BUY": "#2ecc71", "SELL": "#e74c3c", "NEUTRAL": "#4a3d6a"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame{background:#1e1235;border:1px solid #2d1f4a;border-radius:14px;}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(10)

        hdr = QLabel("TECHNICAL SIGNALS")
        hdr.setStyleSheet("font-size:10px;font-weight:700;color:#6a5a8a;"
                          "letter-spacing:2px;background:transparent;border:none;")
        layout.addWidget(hdr)

        cols = QHBoxLayout(); cols.setSpacing(0)
        self._rows = {}
        for i, metal in enumerate(METALS):
            ac  = ACCENT[metal]
            col = QVBoxLayout(); col.setSpacing(4)
            nm = QLabel(metal.upper())
            nm.setStyleSheet(f"font-size:10px;font-weight:700;color:{ac}55;"
                             "letter-spacing:1px;background:transparent;border:none;")
            sg = QLabel("--")
            sg.setStyleSheet("font-size:12px;font-weight:700;color:#4a3d6a;"
                             "background:transparent;border:none;")
            ri = QLabel("RSI  --")
            ri.setStyleSheet("font-size:10px;color:#2d1f4a;background:transparent;border:none;")
            sm = QLabel("SMA  --")
            sm.setStyleSheet("font-size:10px;color:#2d1f4a;background:transparent;border:none;")
            col.addWidget(nm); col.addWidget(sg); col.addWidget(ri); col.addWidget(sm)
            w = QWidget(); w.setStyleSheet("background:transparent;"); w.setLayout(col)
            cols.addWidget(w)
            if i < len(METALS) - 1:
                sep = QFrame(); sep.setFrameShape(QFrame.Shape.VLine)
                sep.setFixedWidth(1)
                sep.setStyleSheet("background:#2d1f4a;border:none;")
                cols.addWidget(sep)
            self._rows[metal] = {"sig": sg, "rsi": ri, "sma": sm}
        layout.addLayout(cols)

    def update_signal(self, metal: str, data: dict):
        row = self._rows.get(metal)
        if not row:
            return
        signal = data.get("signal", "NEUTRAL")
        color  = self.SIG.get(signal, "#222640")
        row["sig"].setText(signal)
        row["sig"].setStyleSheet(
            f"font-size:12px;font-weight:700;color:{color};"
            "background:transparent;border:none;"
        )
        rsi = data.get("rsi"); sma = data.get("sma_20")
        tc  = "#8a7aaa" if rsi else "#2d1f4a"
        row["rsi"].setText(f"RSI  {rsi:.1f}" if rsi else "RSI  --")
        row["rsi"].setStyleSheet(f"font-size:10px;color:{tc};background:transparent;border:none;")
        tc  = "#8a7aaa" if sma else "#2d1f4a"
        row["sma"].setText(f"SMA  ${sma:,.0f}" if sma else "SMA  --")
        row["sma"].setStyleSheet(f"font-size:10px;color:{tc};background:transparent;border:none;")


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self._prices      = {}
        self._changes     = {}
        self._fetch_th    = None
        self._sel_metal   = "Gold"
        self._fetching    = False
        self._build_window()
        self._build_ui()
        self._setup_timer()
        QTimer.singleShot(400, self._fetch)

    def _build_window(self):
        self.setWindowTitle("Precious Metal Tracker")
        self.setMinimumSize(960, 620)
        self.resize(1280, 800)

    def _build_ui(self):
        rw = QWidget(); self.setCentralWidget(rw)
        root = QVBoxLayout(rw); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        root.addWidget(self._build_topbar())

        self._tabs = QTabWidget(); self._tabs.setDocumentMode(True)
        self._alerts_widget   = AlertsWidget(self)
        self._history_widget  = HistoryWidget(self)
        self._settings_widget = SettingsWidget(self)
        self._settings_widget.settings_changed.connect(self._on_settings_changed)
        self._alerts_widget.alert_added.connect(self._on_alert_added)

        self._tabs.addTab(self._build_dashboard(),  "Dashboard")
        self._tabs.addTab(self._history_widget,     "History")
        self._tabs.addTab(self._alerts_widget,      "Alerts")
        self._tabs.addTab(self._settings_widget,    "Settings")
        root.addWidget(self._tabs)

        sb = QStatusBar(); sb.setFixedHeight(26)
        self._status_lbl = QLabel("Ready")
        self._update_lbl = QLabel("")
        for l in (self._status_lbl, self._update_lbl):
            l.setStyleSheet("color:#6a5a8a;font-size:11px;")
        sb.addWidget(self._status_lbl); sb.addPermanentWidget(self._update_lbl)
        self.setStatusBar(sb)

    def _build_topbar(self):
        bar = QWidget(); bar.setFixedHeight(56)
        bar.setStyleSheet("background:#0f0818;border-bottom:1px solid #2d1f4a;")
        layout = QHBoxLayout(bar); layout.setContentsMargins(20, 0, 20, 0)
        logo = LogoWidget()
        self._live_dot = QLabel("● LIVE")
        self._live_dot.setStyleSheet(
            "color:#2ecc71;font-size:10px;font-weight:700;letter-spacing:1px;background:transparent;")
        self._loading_lbl = QLabel("")
        self._loading_lbl.setStyleSheet("color:#e8b84a;font-size:11px;background:transparent;")

        self._tg_btn = QPushButton("Send to Telegram")
        self._tg_btn.setFixedHeight(32)
        self._tg_btn.setObjectName("goldBtn")
        self._tg_btn.clicked.connect(self._send_prices_telegram)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.setFixedSize(90, 32)
        self._refresh_btn.clicked.connect(self._fetch)

        layout.addWidget(logo)
        layout.addSpacing(14)
        layout.addWidget(self._live_dot)
        layout.addStretch()
        layout.addWidget(self._loading_lbl)
        layout.addSpacing(12)
        layout.addWidget(self._tg_btn)
        layout.addSpacing(8)
        layout.addWidget(self._refresh_btn)
        return bar

    def _build_dashboard(self):
        page = QWidget(); layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(14)
        cards = QHBoxLayout(); cards.setSpacing(12)
        self._cards: dict[str, MetalCard] = {}
        for metal in METALS:
            card = MetalCard(metal)
            card.clicked.connect(self._on_card_click)
            self._cards[metal] = card; cards.addWidget(card)
        layout.addLayout(cards)
        self._sig_panel = SignalPanel()
        layout.addWidget(self._sig_panel); layout.addStretch()
        return page

    def _setup_timer(self):
        self._timer = QTimer(self); self._timer.timeout.connect(self._fetch)
        self._timer.start(30_000)

    def _on_settings_changed(self, settings: dict):
        notifier.apply_settings(settings)
        interval = settings.get("refresh_interval", 30) * 1000
        self._timer.setInterval(interval)

    def _send_prices_telegram(self):
        if not self._prices:
            self._status_lbl.setText("Veri yok, once Refresh yapin.")
            return
        notifier.notify_prices(self._prices, self._changes)
        self._status_lbl.setText("Telegram'a gonderildi.")

    def _fetch(self):
        if self._fetching:
            return
        self._fetching = True
        self._refresh_btn.setEnabled(False)
        self._loading_lbl.setText("Fetching...")
        self._live_dot.setStyleSheet(
            "color:#e8b84a;font-size:10px;font-weight:700;letter-spacing:1px;background:transparent;")
        self._fetch_th = QThread()
        self._worker   = PriceFetchWorker()
        self._worker.moveToThread(self._fetch_th)
        self._fetch_th.started.connect(self._worker.run)
        self._worker.prices_fetched.connect(self._on_prices)
        self._worker.changes_fetched.connect(self._on_changes)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.finished.connect(self._fetch_th.quit)
        self._worker.finished.connect(self._on_fetch_done)
        self._worker.finished.connect(self._worker.deleteLater)
        self._fetch_th.start()

    def _on_alert_added(self):
        if not self._prices:
            return
        alerts = get_all_alerts()
        for m, pr in self._prices.items():
            for alert in check_alerts(m, pr, alerts):
                notifier.notify_alert(alert)
            sig = get_signal(m, pr)
            display_signal = get_display_signal_from_alerts(m, pr, alerts) or sig.get("signal", "NEUTRAL")
            self._sig_panel.update_signal(m, {**sig, "signal": display_signal})
            if m in self._cards:
                self._cards[m].set_signal(display_signal)

    def _on_prices(self, prices: dict):
        self._prices = prices
        for m, pr in prices.items():
            if m in self._cards:
                self._cards[m].set_price(pr)
        save_prices(prices)
        alerts  = get_all_alerts()
        for m, pr in prices.items():
            for alert in check_alerts(m, pr, alerts):
                notifier.notify_alert(alert)
            sig = get_signal(m, pr)
            display_signal = get_display_signal_from_alerts(m, pr, alerts) or sig.get("signal", "NEUTRAL")
            self._sig_panel.update_signal(m, {**sig, "signal": display_signal})
            if m in self._cards:
                self._cards[m].set_signal(display_signal)
            if display_signal != "NEUTRAL":
                notifier.notify_signal(m, display_signal, sig.get("reason", ""))

        # Her fiyat güncellemesinde Telegram'a gönder
        notifier.notify_prices(prices, self._changes)

    def _on_changes(self, changes: dict):
        self._changes = changes
        for m, ch in changes.items():
            if m in self._cards and ch:
                self._cards[m].set_change(ch.get("change", 0), ch.get("change_pct", 0))

    def _on_error(self, err: str):
        self._status_lbl.setText(f"Error: {err[:60]}")

    def _on_fetch_done(self):
        self._fetching = False
        self._refresh_btn.setEnabled(True)
        self._loading_lbl.setText("")
        self._live_dot.setStyleSheet(
            "color:#2ecc71;font-size:10px;font-weight:700;letter-spacing:1px;background:transparent;")
        now = datetime.now().strftime("%H:%M:%S")
        self._update_lbl.setText(f"Updated {now}")
        self._status_lbl.setText("Live")

    def _on_card_click(self, metal: str):
        for m, c in self._cards.items():
            c.set_selected(m == metal)
        self._sel_metal = metal
        self._tabs.setCurrentIndex(1)
        try:
            self._history_widget.set_metal(metal)
        except Exception:
            pass

    def closeEvent(self, event):
        self._timer.stop()
        if self._fetch_th and self._fetch_th.isRunning():
            self._fetch_th.quit()
            self._fetch_th.wait(2000)
        event.accept()