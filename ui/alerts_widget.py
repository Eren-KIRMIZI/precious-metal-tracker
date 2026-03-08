import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QComboBox, QDoubleSpinBox,
    QGroupBox, QMessageBox, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui  import QColor

from database.db import get_all_alerts, add_alert, delete_alert


class AlertsWidget(QWidget):
    alert_added = pyqtSignal()   # emitted so dashboard can react
    METALS     = ["Gold","Silver","Platinum","Palladium"]
    CONDITIONS = ["above","below"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.refresh_alerts()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        group = QGroupBox("New Alert")
        form  = QHBoxLayout(group)
        form.setSpacing(10)
        form.setContentsMargins(16, 20, 16, 16)

        ls = "color:#3a3e58;font-size:11px;font-weight:600;letter-spacing:1px;"
        self.metal_combo     = QComboBox(); self.metal_combo.addItems(self.METALS)
        self.condition_combo = QComboBox(); self.condition_combo.addItems(self.CONDITIONS)
        self.price_spin      = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 999999.99)
        self.price_spin.setDecimals(2)
        self.price_spin.setSingleStep(10.0)
        self.price_spin.setValue(2000.0)
        self.price_spin.setPrefix("$ ")
        self.price_spin.setMinimumWidth(130)

        add_btn = QPushButton("Add Alert")
        add_btn.setObjectName("goldBtn")
        add_btn.setFixedHeight(34)
        add_btn.setMinimumWidth(100)
        add_btn.clicked.connect(self._add_alert)

        ml=QLabel("Metal");ml.setStyleSheet(ls)
        cl=QLabel("Condition");cl.setStyleSheet(ls)
        pl=QLabel("Price");pl.setStyleSheet(ls)
        for w in [ml,self.metal_combo,cl,self.condition_combo,pl,self.price_spin,add_btn]:
            form.addWidget(w)
        form.addStretch()
        layout.addWidget(group)

        hdr = QHBoxLayout()
        title = QLabel("Active Alerts")
        title.setStyleSheet("font-size:13px;font-weight:700;color:#c8c4bc;")
        ref_btn = QPushButton("Refresh"); ref_btn.setFixedSize(80,28)
        ref_btn.clicked.connect(self.refresh_alerts)
        hdr.addWidget(title); hdr.addStretch(); hdr.addWidget(ref_btn)
        layout.addLayout(hdr)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID","Metal","Condition","Target Price",""])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("alternate-background-color:#0b0e1c;")
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0,QHeaderView.ResizeMode.Fixed);self.table.setColumnWidth(0,50)
        hh.setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3,QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4,QHeaderView.ResizeMode.Fixed);self.table.setColumnWidth(4,100)
        self.table.verticalHeader().setDefaultSectionSize(46)
        layout.addWidget(self.table)

        self.info_lbl = QLabel("")
        self.info_lbl.setStyleSheet("color:#282c44;font-size:11px;")
        layout.addWidget(self.info_lbl)

    def _add_alert(self):
        add_alert(self.metal_combo.currentText(),
                  self.condition_combo.currentText(),
                  self.price_spin.value())
        self.refresh_alerts()
        self.alert_added.emit()

    def refresh_alerts(self):
        alerts = get_all_alerts()
        self.table.setRowCount(len(alerts))
        for row, alert in enumerate(alerts):
            aid, metal, condition, target, active, _ = alert
            self.table.setItem(row,0,self._cell(str(aid),True))
            self.table.setItem(row,1,self._cell(metal))
            ci = self._cell(condition.upper(),True)
            ci.setForeground(QColor("#38b878") if condition=="above" else QColor("#d85050"))
            self.table.setItem(row,2,ci)
            self.table.setItem(row,3,self._cell(f"${target:,.2f}",True))
            wrap=QWidget(); wl=QHBoxLayout(wrap)
            wl.setContentsMargins(8,7,8,7)
            wl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            db=QPushButton("Delete"); db.setObjectName("dangerBtn")
            db.setFixedSize(74,28)
            db.clicked.connect(lambda _,a=aid: self._delete(a))
            wl.addWidget(db)
            self.table.setCellWidget(row,4,wrap)
        count = len(alerts)
        self.info_lbl.setText(
            f"{count} active alert{'s' if count!=1 else ''}" if count else "No active alerts"
        )

    def _delete(self, aid):
        r = QMessageBox.question(self,"Delete Alert",f"Delete alert #{aid}?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Yes:
            delete_alert(aid)
            self.refresh_alerts()

    @staticmethod
    def _cell(text, center=False):
        item = QTableWidgetItem(text)
        if center:
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        return item