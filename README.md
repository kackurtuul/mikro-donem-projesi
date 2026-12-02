# PIC16F877A Tabanlı PC Kontrollü İzleme ve Kontrol Sistemi

Introduction to Microcomputers, 2026-27 Güz dönem projesi.

**Senaryo:** Oylamada (Sunucu Kabini İzleme ve Soğutma / Akıllı Sera)

## Klasör yapısı

| Klasör | İçerik |
|---|---|
| `firmware/` | MPLAB X projesi, saf Assembly (PIC-AS) |
| `gui/` | Python arayüzü (pyserial, tkinter/PyQt, matplotlib) |
| `docs/` | Protokol, pin tablosu, rapor |
| `hardware/` | Devre şeması, devre fotoğrafları |

## Donanım özeti

- PIC16F877A, 4 MHz kristal
- USART (RC6/RC7) + USB-UART dönüştürücü, 9600 baud
- I2C (MSSP, RC3/RC4): LM75 sıcaklık sensörü
- ADC: potansiyometre (AN0), LDR (AN1)
- PWM: CCP1 (RC2) + Timer2, fan
- Timer1 kesmesi: 100 ms telemetri
- GPIO: 2 buton (RB0, RB1), 2 çıkış (RD0, RD1)

Ayrıntılar: [docs/protokol.md](docs/protokol.md)

## Görev dağılımı

| Kişi | Alan | Sorumluluk |
|---|---|---|
| | Elektronik | Temel devre, ADC/GPIO donanımı, programlayıcı |
| | Elektronik | PWM sürücü, I2C modül, ölçümler, devre şeması |
| | Assembly | Config, ISR + context saving, Timer1, entegrasyon |
| | Assembly | USART, paket ayrıştırıcı, I2C sürücüsü |
| | Python | Seri port katmanı, protokol, hata yönetimi |
| | Python | GUI, grafikler, simülatör, rapor koordinasyonu |

## Takvim

- **1. hafta (1–7 Aralık):** Temel devre, LED blink, PC↔PIC echo testi, GUI taslağı
- **2. hafta (8–14 Aralık):** Çevre birimleri ayrı ayrı test, tek projede birleştirme
- **3. hafta (15–19 Aralık):** Uçtan uca test, rapor, demo provası

**Demo:** 19 Aralık 2026 (şartnamede 21–25 Aralık da geçiyor, netleştirilecek)

## Çalışma kuralları

- `main`'e doğrudan push yok; herkes kendi dalında çalışıp pull request açar.
- Assembly'de her çevre birimi ayrı dosyada; aynı dosyada iki kişi aynı anda çalışmaz.
