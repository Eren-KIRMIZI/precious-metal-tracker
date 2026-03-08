import logging, time, requests, os, json

logger = logging.getLogger(__name__)

# settings.json her zaman bu yolda: proje_koku/assets/settings.json
_SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "settings.json"
)


def send_desktop_notification(title: str, message: str):
    try:
        from plyer import notification
        notification.notify(title=title, message=message, timeout=8)
    except Exception as e:
        logger.warning(f"Desktop notif failed: {e}")


def send_telegram_notification(token: str, chat_id: str, message: str) -> bool:
    if not token or not chat_id:
        logger.warning("Telegram token veya chat_id eksik.")
        return False
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        session = requests.Session()
        session.trust_env = True
        resp = session.post(url, json={
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=10)
        if resp.status_code == 200:
            logger.info(f"Telegram mesaji gonderildi: {message[:60]}")
            return True
        else:
            logger.warning(f"Telegram API hatasi: {resp.status_code} -> {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Telegram gonderilemedi: {e}")
        return False


class NotificationManager:
    def __init__(self):
        self.desktop_enabled  = True
        self.telegram_enabled = False
        self.telegram_token   = ""
        self.telegram_chat_id = ""
        self._last: dict      = {}
        self._load_settings()

    def _load_settings(self):
        try:
            if os.path.exists(_SETTINGS_PATH):
                with open(_SETTINGS_PATH, "r") as f:
                    s = json.load(f)
                self.desktop_enabled  = s.get("desktop_notifications", True)
                self.telegram_enabled = s.get("telegram_enabled", False)
                self.telegram_token   = s.get("telegram_token", "")
                self.telegram_chat_id = s.get("telegram_chat_id", "")
                logger.info(
                    f"Settings yuklendi. telegram_enabled={self.telegram_enabled} "
                    f"token={'OK' if self.telegram_token else 'YOK'} "
                    f"chat_id={'OK' if self.telegram_chat_id else 'YOK'}"
                )
            else:
                logger.warning(f"settings.json bulunamadi: {_SETTINGS_PATH}")
        except Exception as e:
            logger.warning(f"Settings yuklenemedi: {e}")

    def apply_settings(self, settings: dict):
        self.desktop_enabled  = settings.get("desktop_notifications", True)
        self.telegram_enabled = settings.get("telegram_enabled", False)
        self.telegram_token   = settings.get("telegram_token", "")
        self.telegram_chat_id = settings.get("telegram_chat_id", "")
        logger.info(
            f"apply_settings: telegram_enabled={self.telegram_enabled} "
            f"token={'OK' if self.telegram_token else 'YOK'} "
            f"chat_id={'OK' if self.telegram_chat_id else 'YOK'}"
        )

    def notify_alert(self, alert: dict):
        metal = alert["metal"]
        now   = time.time()
        if now - self._last.get(metal, 0) < 60:
            return
        self._last[metal] = now

        if self.desktop_enabled:
            send_desktop_notification(f"{metal} Alert", alert["message"])

        if self.telegram_enabled and self.telegram_token and self.telegram_chat_id:
            msg = f"<b>METAL ALERT</b>\n\n<b>{metal}</b>\n{alert['message']}"
            send_telegram_notification(self.telegram_token, self.telegram_chat_id, msg)

    def notify_prices(self, prices: dict, changes: dict = None):
        if not self.telegram_enabled:
            logger.warning("notify_prices: telegram_enabled=False, gonderilmedi.")
            return
        if not self.telegram_token or not self.telegram_chat_id:
            logger.warning("notify_prices: token veya chat_id bos, gonderilmedi.")
            return

        lines = ["<b>PRECIOUS METAL PRICES</b>\n"]
        for metal, price in prices.items():
            line = f"<b>{metal}</b>: <code>${price:,.2f}</code>"
            if changes and metal in changes and changes[metal]:
                ch        = changes[metal].get("change", 0)
                pct       = changes[metal].get("change_pct", 0)
                sign      = "+" if ch >= 0 else ""
                direction = "UP" if ch >= 0 else "DOWN"
                line += f"  [{direction}] {sign}{ch:.2f} ({sign}{pct:.2f}%)"
            lines.append(line)
        lines.append(f"\n<i>{time.strftime('%H:%M:%S')}</i>")

        send_telegram_notification(
            self.telegram_token,
            self.telegram_chat_id,
            "\n".join(lines)
        )

    def notify_signal(self, metal: str, signal: str, reason: str):
        if not self.telegram_enabled or signal == "NEUTRAL":
            return
        if not self.telegram_token or not self.telegram_chat_id:
            return
        msg = f"<b>SIGNAL: {signal}</b>\n\n<b>{metal}</b>\n{reason}"
        send_telegram_notification(self.telegram_token, self.telegram_chat_id, msg)


notifier = NotificationManager()