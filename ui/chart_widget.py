import logging
import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSizePolicy, QStackedWidget
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QColor

logger = logging.getLogger(__name__)

# Qt embedding için PyQt6 önce yüklü olsun (matplotlib backend uyumu)
os.environ.setdefault("QT_API", "PyQt6")

# Canli tema renkleri (mor/indigo + yesil/pembe vurgu)
BG = "#160c24"
CARD = "#1e1235"
GOLD = "#e8b84a"
GREEN = "#2ecc71"
RED = "#e74c3c"
PURPLE = "#9b59b6"
GRID = "#2d1f4a"
MUTED = "#6a5a8a"

# Matplotlib entegrasyonu – Qt'ye gömülü çizim için
HAS_MPL = False
try:
    import matplotlib
    # Gömülü widget için Qt backend (bazı sistemlerde Agg boş kalabiliyor)
    try:
        matplotlib.use("QtAgg")
    except Exception:
        matplotlib.use("Agg")
    import matplotlib.ticker as mticker
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.collections import LineCollection
    import numpy as np
    HAS_MPL = True
except Exception as e:
    logger.error(f"Matplotlib hatası: {e}", exc_info=True)


class ChartWidget(QWidget):
    """Gradientli canlı çizgili fiyat grafiği"""
    period_changed = pyqtSignal(str)
    refresh_requested = pyqtSignal()
    PERIODS = [("1W", "5d"), ("1M", "1mo"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drawing = False
        self._period = "1M"
        self._last_metal = ""
        self._last_data = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(10)

        # Periyot butonları
        row = QHBoxLayout()
        row.setSpacing(6)
        self._btns = {}
        for label, _ in self.PERIODS:
            btn = QPushButton(label)
            btn.setObjectName("periodBtnActive" if label == "1M" else "periodBtn")
            btn.setFixedSize(50, 28)
            btn.clicked.connect(lambda _, l=label: self._set_period(l))
            self._btns[label] = btn
            row.addWidget(btn)
        row.addStretch()
        layout.addLayout(row)

        # Grafik alanı – minimum yükseklik grafiğin görünmesi için
        self._chart_stack = QStackedWidget()
        self._chart_stack.setMinimumHeight(380)
        self._chart_stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        if not HAS_MPL:
            no_mpl = QLabel("Grafik için matplotlib gerekli.\n\nTerminalde çalıştırın:\n  pip install matplotlib numpy")
            no_mpl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            no_mpl.setStyleSheet("color:#5a5e80;font-size:13px;padding:40px;")
            self._chart_stack.addWidget(no_mpl)
            layout.addWidget(self._chart_stack)
            return

        # Sayfa 0: Veri yok / yükleniyor + Yenile butonu
        no_data_page = QWidget()
        no_data_layout = QVBoxLayout(no_data_page)
        no_data_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_data_lbl = QLabel("Veri yükleniyor…")
        self._no_data_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_data_lbl.setStyleSheet("color:#8a7aaa;font-size:14px;padding:20px;")
        no_data_layout.addWidget(self._no_data_lbl)
        self._retry_btn = QPushButton("Yenile")
        self._retry_btn.setObjectName("goldBtn")
        self._retry_btn.setFixedSize(120, 36)
        self._retry_btn.clicked.connect(self.refresh_requested.emit)
        no_data_layout.addWidget(self._retry_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self._chart_stack.addWidget(no_data_page)

        # Sayfa 1: Matplotlib canvas
        self._fig = Figure(facecolor=BG, figsize=(10, 5), dpi=100)
        self._ax = self._fig.add_subplot(111)
        self._fig.subplots_adjust(left=0.05, right=0.95, top=0.92, bottom=0.12)
        self._style_ax()

        self._canvas = FigureCanvas(self._fig)
        self._canvas.setStyleSheet("background-color: transparent; border: none;")
        self._canvas.setMinimumHeight(320)
        self._canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._chart_stack.addWidget(self._canvas)
        layout.addWidget(self._chart_stack)

    def _style_ax(self):
        ax = self._ax
        ax.set_facecolor(CARD)
        ax.tick_params(colors=MUTED, labelsize=9, length=0, pad=6)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.yaxis.tick_right()
        ax.yaxis.set_label_position("right")
        ax.grid(axis="y", color=GRID, linewidth=0.7)
        ax.grid(axis="x", visible=False)

    def _set_period(self, label: str):
        self._period = label
        for l, b in self._btns.items():
            b.setObjectName("periodBtnActive" if l == label else "periodBtn")
            b.style().unpolish(b)
            b.style().polish(b)
        period_str = next(p for ll, p in self.PERIODS if ll == label)
        self.period_changed.emit(period_str)

    def plot(self, metal: str, data: list):
        """Gradientli ana çizim"""
        if not HAS_MPL:
            return
        self._last_metal = metal
        self._last_data = data or []
        if hasattr(self, "_no_data_lbl"):
            self._no_data_lbl.setVisible(not data)
        if not data:
            if hasattr(self, "_no_data_lbl"):
                self._no_data_lbl.setText("Bu metal için veri bulunamadı.\nYenile'ye basarak tekrar deneyin.")
                self._chart_stack.setCurrentIndex(0)
            if hasattr(self, "_ax"):
                self._ax.cla()
                self._style_ax()
                if hasattr(self, "_canvas"):
                    self._canvas.draw_idle()
            return

        if self._drawing:
            return
        if len(data) < 2:
            if hasattr(self, "_no_data_lbl") and hasattr(self, "_chart_stack"):
                self._no_data_lbl.setText("Grafik için yeterli veri yok.")
                self._chart_stack.setCurrentIndex(0)
            return

        self._drawing = True
        try:
            self._ax.cla()
            self._style_ax()

            closes = [float(d["close"]) for d in data]
            timestamps = [d["timestamp"] for d in data]
            n = len(closes)
            if n < 2:
                if hasattr(self, "_canvas"):
                    self._canvas.draw_idle()
                return

            xs = list(range(n))
            is_up = closes[-1] >= closes[0]
            base_color = GREEN if is_up else RED

            # Gradient çizgi
            points = np.array([xs, closes]).T.reshape(-1, 1, 2)
            segs = np.concatenate([points[:-1], points[1:]], axis=1)
            rgb = np.array(QColor(base_color).getRgbF()[:3])
            alphas = np.linspace(0.3, 1.0, len(segs))
            colors = [(*rgb, a) for a in alphas]
            lc = LineCollection(segs, colors=colors, linewidth=2.4, capstyle="round")
            self._ax.add_collection(lc)

            # Dolgu (mor gradient - canli gorunum)
            self._ax.fill_between(xs, closes, alpha=0.25, color=base_color)
            self._ax.fill_between(xs, min(closes), closes, alpha=0.12, color=PURPLE)

            # SMA20 çizgisi
            if n >= 20:
                smas = [np.mean(closes[i - 19 : i + 1]) for i in range(19, n)]
                self._ax.plot(
                    range(19, n),
                    smas,
                    linestyle="--",
                    linewidth=1,
                    color=GOLD,
                    alpha=0.6,
                    label="SMA 20",
                )
                self._ax.legend(
                    fontsize=8,
                    facecolor=CARD,
                    labelcolor=MUTED,
                    framealpha=0.7,
                    edgecolor=GRID,
                    loc="upper left",
                )

            # Güncel çizgi ve fiyat etiketi
            self._ax.axhline(closes[-1], color=base_color, linestyle=":", alpha=0.5)
            self._ax.annotate(
                f"${closes[-1]:,.2f}",
                xy=(n - 1, closes[-1]),
                xytext=(8, 0),
                textcoords="offset points",
                color=base_color,
                fontsize=10,
                fontweight="bold",
                va="center",
                annotation_clip=False,
            )

            # Ölçek
            mn, mx = min(closes), max(closes)
            pad = max((mx - mn) * 0.06, 0.5)
            self._ax.set_ylim(mn - pad, mx + pad * 2)
            self._ax.set_xlim(-1, n + 1)

            # X ekseni etiketleri
            tick_pos = np.linspace(0, n - 1, min(6, n), dtype=int)
            tick_labels = []
            for i in tick_pos:
                if i < len(timestamps):
                    ts = timestamps[i]
                    if hasattr(ts, "strftime"):
                        tick_labels.append(ts.strftime("%d %b" if n < 70 else "%b '%y"))
                    else:
                        tick_labels.append("")
                else:
                    tick_labels.append("")
            self._ax.set_xticks(tick_pos)
            self._ax.set_xticklabels(tick_labels, color=MUTED, fontsize=9)

            # Y ekseni dolar formatı
            self._ax.yaxis.set_major_formatter(
                mticker.FuncFormatter(lambda x, _: f"${x:,.0f}")
            )

            pct = ((closes[-1] - closes[0]) / closes[0] * 100) if closes[0] else 0
            sign = "+" if pct >= 0 else ""
            self._ax.set_title(
                f"{metal}  {sign}{pct:.2f}%",
                color=base_color,
                fontsize=11,
                fontweight="600",
                loc="left",
                pad=8,
            )

            self._canvas.draw_idle()
            if hasattr(self, "_chart_stack") and hasattr(self, "_canvas"):
                self._chart_stack.setCurrentWidget(self._canvas)

        except Exception as e:
            logger.error(f"Chart error: {e}", exc_info=True)
            if hasattr(self, "_no_data_lbl") and hasattr(self, "_chart_stack"):
                self._no_data_lbl.setText("Grafik çizilirken hata oluştu.\nYenile'ye basın.")
                self._chart_stack.setCurrentIndex(0)
        finally:
            self._drawing = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if HAS_MPL and hasattr(self, "_canvas"):
            self._canvas.draw_idle()

    def showEvent(self, event):
        super().showEvent(event)
        if HAS_MPL and hasattr(self, "_last_data") and self._last_data and hasattr(self, "_canvas"):
            self._canvas.draw_idle()
