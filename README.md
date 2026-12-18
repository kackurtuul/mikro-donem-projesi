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
- I2C (MSSP, RC3/RC4): DS1307 RTC modülü
- ADC: NTC termistör (AN0), potansiyometre (AN1), LDR (AN2). LM35 desteği kodda duruyor (`tanimlar.inc` içinde `SENSOR_NTC` kapatılırsa).
- PWM: CCP1 (RC2) + Timer2, fan
- Timer1 kesmesi: 100 ms telemetri
- GPIO: 2 buton (RB0, RB1), 3 çıkış (RD0 röle, RD1 buzzer, RD2 LED)

Ayrıntılar: [docs/protokol.md](docs/protokol.md), Assembly görevleri: [docs/assembly-gorevleri.md](docs/assembly-gorevleri.md)

## Görev dağılımı

| Kişi | Alan | Sorumluluk |
|---|---|---|
| | Elektronik | Temel devre, ADC/GPIO donanımı, programlayıcı |
| | Elektronik | PWM sürücü, I2C modül, ölçümler, devre şeması |
| | Bilgisayar (Kişi 1) | Assembly: config, ISR + context saving, Timer1, ana döngü, entegrasyon |
| | Bilgisayar (Kişi 2) | Assembly: USART, protokol, paket ayrıştırıcı |
| | Bilgisayar (Kişi 3) | Assembly: ADC, GPIO, PWM |
| | Bilgisayar (Kişi 4) | Assembly: I2C, DS1307 RTC |

Python arayüzü Assembly modülleri çalışır hale gelince 4 bilgisayarcı arasında ayrıca dağıtılacak.

## Takvim

- **1. hafta (1–7 Aralık):** Temel devre, LED blink, PC↔PIC echo testi, GUI taslağı
- **2. hafta (8–14 Aralık):** Çevre birimleri ayrı ayrı test, tek projede birleştirme
- **3. hafta (15–19 Aralık):** Uçtan uca test, rapor, demo provası

**Demo:** 19 Aralık 2026 (şartnamede 21–25 Aralık da geçiyor, netleştirilecek)

## Çalışma kuralları

- `main`'e doğrudan push yok; herkes kendi dalında çalışıp pull request açar.
- Assembly'de her çevre birimi ayrı dosyada; aynı dosyada iki kişi aynı anda çalışmaz.
