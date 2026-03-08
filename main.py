import sys, os, ctypes

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore    import Qt
from PyQt6.QtGui     import QColor, QPalette

from ui.main_window import MainWindow
from database.db    import init_db


def dark_titlebar(hwnd):
    try:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Precious Metal Tracker")

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,          QColor("#160c24"))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor("#e8e4e0"))
    pal.setColor(QPalette.ColorRole.Base,            QColor("#1e1235"))
    pal.setColor(QPalette.ColorRole.AlternateBase,   QColor("#1a0e2e"))
    pal.setColor(QPalette.ColorRole.Text,            QColor("#e8e4e0"))
    pal.setColor(QPalette.ColorRole.Button,          QColor("#1e1235"))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor("#e8e4e0"))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor("#e8b84a"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#160c24"))
    app.setPalette(pal)

    qss = os.path.join(ROOT, "ui", "styles.qss")
    if os.path.exists(qss):
        with open(qss, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())

    init_db()
    window = MainWindow()

    if sys.platform == "win32":
        dark_titlebar(int(window.winId()))

    window.show()

    if sys.platform == "win32":
        dark_titlebar(int(window.winId()))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()