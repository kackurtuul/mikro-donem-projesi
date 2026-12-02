# Haberleşme Protokolü (TASLAK)

USART, 9600 baud, 8N1. Sabit uzunluklu binary paketler.

## PIC → PC: Telemetri (100 ms'de bir, 8 byte)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0xAA` | Başlangıç |
| 1 | ADC0 | Potansiyometre (8 bit, sola yaslı) |
| 2 | ADC1 | LDR (8 bit) |
| 3 | TEMP | LM75 sıcaklık (°C, tam kısım) |
| 4 | GPIO_IN | bit0 = RB0, bit1 = RB1 |
| 5 | PWM | Anlık fan duty (0–255) |
| 6 | CHK | Byte 1–5'in XOR'u |
| 7 | `0x55` | Bitiş |

## PC → PIC: Komut (5 byte)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0xAA` | Başlangıç |
| 1 | CMD | `'P'` PWM, `'O'` çıkış bitleri, `'M'` mod (0 = manuel, 1 = otomatik) |
| 2 | VAL | Değer |
| 3 | CHK | CMD XOR VAL |
| 4 | `0x55` | Bitiş |

Checksum tutmazsa ya da bitiş byte'ı yanlışsa paket atılır.
