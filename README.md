# Precious Metal Tracker

Altın, gümüş, platin ve paladyum fiyatlarını gerçek zamanlı takip eden, teknik analiz sinyalleri üreten ve Telegram üzerinden bildirim gönderen bir masaüstü uygulaması.

<img width="941" height="684" alt="Ekran Alıntısı" src="https://github.com/user-attachments/assets/902d48bc-239b-4d8c-ab4a-7a30bca732dc" />

<img width="1366" height="703" alt="image" src="https://github.com/user-attachments/assets/4d17cff6-1304-4d02-88d8-0bec631d6910" />

<img width="1364" height="703" alt="image" src="https://github.com/user-attachments/assets/59afaab0-b01c-4ae6-a67b-dee197333ab6" />

<img width="1365" height="702" alt="image" src="https://github.com/user-attachments/assets/2029ea3d-68a2-493a-839a-20dca7a34f30" />

<img width="1360" height="699" alt="image" src="https://github.com/user-attachments/assets/ee60636d-e840-414c-bc7b-852a3faae043" />


## Özellikler

- Anlık fiyat takibi (Altın, Gümüş, Platin, Paladyum)
- Teknik analiz sinyalleri (RSI, SMA20, SMA50)
- Özel koşullu fiyat alarmları
- Telegram bot bildirimleri (fiyat özeti, alarm, BUY/SELL sinyali)
- Fiyat geçmişi tablosu ve CSV dışa aktarma
- SQLite ile yerel OHLC veri tabanı


## Kullanılan Teknolojiler

- **Python 3.11+**
- **PyQt6** — masaüstü arayüz
- **yfinance / Yahoo Finance API** — fiyat verisi
- **matplotlib** — fiyat grafikleri
- **SQLite** — yerel fiyat geçmişi
- **requests** — Telegram Bot API

## Kurulum
```bash
pip install PyQt6 yfinance matplotlib requests plyer
python main.py
```

## Telegram Kurulumu

1. Telegram'da @BotFather'a `/newbot` komutu gönderin, bot oluşturun
2. Verilen token'ı kopyalayın
3. @userinfobot'a mesaj atarak chat ID'nizi öğrenin
4. Uygulamada Settings sekmesini açın, token ve chat ID'yi girin
5. "Enable Telegram" kutusunu işaretleyip Save Settings'e basın

## Veri Kaynakları

Fiyatlar önce Yahoo Finance Chart API üzerinden çekilir. 429 rate limit hatası alınırsa yfinance'a geçilir. Her iki kaynak da başarısız olursa son bilinen fiyattan sentetik veri üretilerek grafikler işlevsel tutulur.
