import sys, os, csv, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem, QFileDialog,
    QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.db import get_recent_prices


class HistoryWidget(QWidget):
    """DB'deki kaydedilmiş fiyat geçmişi tablosu + CSV export."""

    metal_selected = pyqtSignal(str)  # main window can sync selection

    METALS = ["All", "Gold", "Silver", "Platinum", "Palladium"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("Price History")
        title.setStyleSheet("font-size:13px;font-weight:800;color:#e8e4e0;")

        metal_lbl = QLabel("Metal")
        metal_lbl.setStyleSheet("font-size:10px;font-weight:700;color:#6a5a8a;letter-spacing:1px;")
        self._metal_combo = QComboBox()
        self._metal_combo.addItems(self.METALS)
        self._metal_combo.currentTextChanged.connect(self._on_metal_changed)

        limit_lbl = QLabel("Rows")
        limit_lbl.setStyleSheet("font-size:10px;font-weight:700;color:#6a5a8a;letter-spacing:1px;")
        self._limit_combo = QComboBox()
        self._limit_combo.addItems(["100", "500", "2000"])
        self._limit_combo.setCurrentText("500")

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self.refresh)
        self._export_btn = QPushButton("Export CSV")
        self._export_btn.setObjectName("goldBtn")
        self._export_btn.clicked.connect(self.export_csv)

        top.addWidget(title)
        top.addStretch()
        top.addWidget(metal_lbl)
        top.addWidget(self._metal_combo)
        top.addSpacing(10)
        top.addWidget(limit_lbl)
        top.addWidget(self._limit_combo)
        top.addSpacing(10)
        top.addWidget(self._refresh_btn)
        top.addWidget(self._export_btn)
        layout.addLayout(top)

        self._table = QTableWidget()
        self._table.setColumnCount(3)
        self._table.setHorizontalHeaderLabels(["Timestamp", "Metal", "Price"])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet("alternate-background-color:#1a0e2e;")

        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(1, 110)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(2, 140)
        self._table.verticalHeader().setDefaultSectionSize(42)

        layout.addWidget(self._table)

        self._info = QLabel("")
        self._info.setStyleSheet("color:#6a5a8a;font-size:11px;")
        layout.addWidget(self._info)

    def _on_metal_changed(self, metal: str):
        self.metal_selected.emit(metal)
        self.refresh()

    def set_metal(self, metal: str):
        if metal not in self.METALS:
            return
        self._metal_combo.blockSignals(True)
        self._metal_combo.setCurrentText(metal)
        self._metal_combo.blockSignals(False)
        self.refresh()

    def refresh(self):
        try:
            limit = int(self._limit_combo.currentText())
        except Exception:
            limit = 500

        metal = self._metal_combo.currentText()
        metal_filter = None if metal == "All" else metal
        rows = get_recent_prices(limit=limit, metal=metal_filter)

        self._table.setRowCount(len(rows))
        for r, (ts, m, price) in enumerate(rows):
            self._table.setItem(r, 0, self._cell(ts, center=False))
            self._table.setItem(r, 1, self._cell(m, center=True))
            self._table.setItem(r, 2, self._cell(f"${float(price):,.2f}", center=True))

        self._info.setText(f"{len(rows)} rows" if rows else "No saved prices yet. Wait for a refresh cycle.")

    def export_csv(self):
        metal = self._metal_combo.currentText()
        metal_filter = None if metal == "All" else metal
        try:
            limit = int(self._limit_combo.currentText())
        except Exception:
            limit = 500

        rows = get_recent_prices(limit=limit, metal=metal_filter)
        if not rows:
            self._info.setText("No rows to export.")
            return

        default_name = f"prices_{metal.lower()}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv" if metal != "All" else f"prices_all_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", default_name, "CSV Files (*.csv)")
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["timestamp", "metal", "price"])
            for ts, m, price in rows:
                w.writerow([ts, m, price])

        self._info.setText(f"Exported: {path}")

    @staticmethod
    def _cell(text: str, center: bool = False):
        it = QTableWidgetItem(str(text))
        it.setTextAlignment(Qt.AlignmentFlag.AlignCenter if center else (Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft))
        return it

