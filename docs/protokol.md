# Haberleşme Protokolü (TASLAK)

USART, 9600 baud, 8N1. Sabit uzunluklu binary paketler. Sahibi: Assembly Kişi 2.

## PIC → PC: Telemetri (100 ms'de bir, 12 byte)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0xAA` | Başlangıç |
| 1 | TEMP | Sıcaklık (°C, tam kısım; NTC ya da simülasyon) |
| 2 | POT | Potansiyometre (0–255) |
| 3 | LDR | LDR (0–255). Yüksek = karanlık, düşük = aydınlık |
| 4 | GPIO_IN | bit0 = RB0 (kapı), bit1 = RB1 (acil) |
| 5 | PWM | Anlık fan duty (0–255) |
| 6 | SAAT | DS1307 saat (BCD) |
| 7 | DAKIKA | DS1307 dakika (BCD) |
| 8 | SANIYE | DS1307 saniye (BCD) |
| 9 | DURUM | bit0 = mod (1 otomatik), bit1 = alarm, bit2 = RTC hatası, bit3-5 = çıkışlar (RD0-RD2) |
| 10 | CHK | Byte 1–9'un XOR'u |
| 11 | `0x55` | Bitiş |

## PC → PIC: Komut (5 byte)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0xAA` | Başlangıç |
| 1 | CMD | Komut (aşağıda) |
| 2 | VAL | Değer |
| 3 | CHK | CMD XOR VAL |
| 4 | `0x55` | Bitiş |

| CMD | VAL | Anlamı |
|---|---|---|
| `'P'` | 0–255 | Fan PWM (manuel modda) |
| `'O'` | bit0-2 | Çıkışlar: RD0 röle, RD1 buzzer, RD2 LED (manuel modda) |
| `'M'` | 0 / 1 | Mod: 0 manuel, 1 otomatik |
| `'H'` | 0–23 | RTC saatini ayarla |
| `'D'` | 0–59 | RTC dakikasını ayarla (saniye sıfırlanır) |
| `'T'` | 0–99, 255 | Sıcaklık simülasyonu: sensör yerine bu değer kullanılır; 255 = kapalı (sensöre dön) |

Checksum tutmazsa ya da bitiş byte'ı yanlışsa paket atılır.
