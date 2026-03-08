import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore    import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve, pyqtProperty, QRectF, QPointF
from PyQt6.QtGui     import (QPainter, QLinearGradient, QColor, QPen, QBrush,
                              QRadialGradient, QFont, QPainterPath, QFontMetrics)

ACCENT = {
    "Gold":      ("#e8b84a", "#b8860b"),
    "Silver":    ("#7eb8e0", "#3a7aa8"),
    "Platinum":  ("#3dd4d4", "#0e9090"),
    "Palladium": ("#b87ee8", "#6a30a8"),
}
TICKER = {"Gold":"GC=F","Silver":"SI=F","Platinum":"PL=F","Palladium":"PA=F"}


class MetalCard(QWidget):
    clicked = pyqtSignal(str)

    def __init__(self, metal: str, parent=None):
        super().__init__(parent)
        self.metal       = metal
        self._price      = 0.0
        self._change     = 0.0
        self._change_pct = 0.0
        self._signal     = "NEUTRAL"
        self._selected   = False
        self._glow       = 0.0
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(160)
        self.setMaximumHeight(195)
        self._anim = QPropertyAnimation(self, b"_gp", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _gg(self): return self._glow
    def _sg(self, v): self._glow = v; self.update()
    _gp = pyqtProperty(float, _gg, _sg)

    def set_price(self, p):
        self._price = p
        self.update()

    def set_change(self, c, pct):
        self._change = c
        self._change_pct = pct
        self.update()

    def set_signal(self, s):
        self._signal = s
        self.update()

    def set_selected(self, v):
        self._selected = v
        self.update()

    def enterEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._glow)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._glow)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def mousePressEvent(self, e):
        self.clicked.emit(self.metal)
        super().mousePressEvent(e)

    def paintEvent(self, event):
        p   = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h   = self.width(), self.height()
        a1, a2 = ACCENT[self.metal]
        c1     = QColor(a1)
        pad    = 18

        # Background (mor/indigo tema)
        card = QPainterPath()
        card.addRoundedRect(QRectF(0, 0, w, h), 16, 16)
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0, QColor("#1e1235"))
        bg.setColorAt(1, QColor("#160c24"))
        p.fillPath(card, QBrush(bg))

        # Radial glow top-left
        gc = QColor(c1); gc.setAlpha(int(self._glow * 55))
        gr = QRadialGradient(0, 0, w * 0.95)
        gr.setColorAt(0, gc); gr.setColorAt(1, QColor(0,0,0,0))
        p.fillPath(card, QBrush(gr))

        # Top accent bar 3px
        bar = QPainterPath()
        bar.addRoundedRect(QRectF(0, 0, w, 3), 16, 16)
        clip = QPainterPath(); clip.addRect(QRectF(0, 0, w, 3))
        bar = bar.intersected(clip)
        tg = QLinearGradient(0, 0, w, 0)
        ca = QColor(a1); ca.setAlpha(int(150 + self._glow * 105))
        cb = QColor(a2); cb.setAlpha(int(25  + self._glow * 60))
        tg.setColorAt(0, ca); tg.setColorAt(1, cb)
        p.fillPath(bar, QBrush(tg))

        # Border
        bc = QColor(a1)
        bc.setAlpha(255 if self._selected else int(40 + self._glow * 140))
        p.setPen(QPen(bc, 1.5 if self._selected else 0.8))
        p.drawPath(card)

        # Ticker
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        tc = QColor(a1); tc.setAlpha(200)
        p.setPen(tc)
        p.drawText(pad, 10, w-pad*2, 22,
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   TICKER[self.metal])

        # Metal name right
        p.setPen(QColor("#4a3d6a"))
        p.drawText(0, 10, w-pad, 22,
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   self.metal.upper())

        # Price
        price_str = f"${self._price:,.2f}" if self._price else "--"
        p.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        p.setPen(QColor("#e8e2d8"))
        p.drawText(pad, 34, w-pad*2, 44,
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   price_str)

        # Change badge (canli yesil/pembe)
        if self._change != 0.0:
            is_up   = self._change >= 0
            bg_col  = QColor("#0e2a1a") if is_up else QColor("#2a1518")
            txt_col = QColor("#2ecc71") if is_up else QColor("#e74c3c")
            sign    = "+" if is_up else ""
            txt     = f"{sign}{self._change:.2f}  ({sign}{self._change_pct:.2f}%)"
            fm      = QFontMetrics(QFont("Segoe UI", 10, QFont.Weight.Bold))
            bw      = min(fm.horizontalAdvance(txt) + 24, w-pad*2)
            br      = QRectF(pad, 88, bw, 26)
            bp      = QPainterPath(); bp.addRoundedRect(br, 7, 7)
            p.fillPath(bp, QBrush(bg_col))
            # Badge border
            bbc = QColor(txt_col); bbc.setAlpha(60)
            p.setPen(QPen(bbc, 0.8))
            p.drawPath(bp)
            p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            p.setPen(txt_col)
            p.drawText(br.toRect(), Qt.AlignmentFlag.AlignCenter, txt)

        # Signal (canli renkler)
        sig_c = {"BUY":"#2ecc71","SELL":"#e74c3c","NEUTRAL":"#4a3d6a"}
        sc = QColor(sig_c.get(self._signal, "#282c44"))
        p.setBrush(QBrush(sc))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(pad, h-30, 7, 7)
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.setPen(sc)
        p.drawText(pad+13, h-40, w-pad*2, 20,
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self._signal)

        # Bottom glow line
        if self._selected or self._glow > 0.05:
            lc = QColor(a1); lc.setAlpha(int((0.2+self._glow*0.5)*255))
            lg = QLinearGradient(0,0,w,0)
            lg.setColorAt(0.0, QColor(0,0,0,0))
            lg.setColorAt(0.3, lc); lg.setColorAt(0.7, lc)
            lg.setColorAt(1.0, QColor(0,0,0,0))
            p.setPen(QPen(QBrush(lg), 1.5))
            p.drawLine(QPointF(0,h-1), QPointF(w,h-1))

        p.end()