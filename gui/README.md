# PC Arayüzü (Python)

PIC'ten gelen telemetriyi gösterir, PIC'e komut gönderir. Protokol: [docs/protokol.md](../docs/protokol.md).

## Kurulum ve çalıştırma

```
pip install -r requirements.txt
python arayuz.py
```

Kart ya da PICSimLab yoksa port listesinden **SIMULATOR** seçilir. Alttaki "Simulator: sensorler" panelinden sıcaklık, pot, LDR, kapı, acil ve RTC elle değiştirilir.

Testler (bu klasörde):

```
python -m unittest test_protokol test_simulator
```

## PICSimLab ile kullanım (com0com)

Denenmiş ve çalışan düzen: **PICSimLab 0.9.3 + PICGenios kartı + com0com 2.2.2.0**.

### 1. com0com (sanal kablo)

- **2.2.2.0 x64 signed** sürümünü kur (`com0com-2.2.2.0-x64-fre-signed.zip`). 3.0 sürümü imzasız; Windows'ta Bellek Bütünlüğü açıksa sürücüsü yüklenmez.
- Setup programında çifti **COM5 ↔ COM6** olarak adlandır. PICSimLab COM10 ve üstünü açamıyor. Çiftin GUI tarafında (COM6) "emulate baud rate" kapalı kalabilir, "enable buffer overrun" açık olsun.
- pyserial com0com portlarını kendisi listelemiyor; `seri.py` bunları kayıt defterinden (`HARDWARE\DEVICEMAP\SERIALCOMM`) okur, o yüzden listede görünürler.

### 2. PICSimLab

- **0.9.3** kullan. 0.9.2'de seri porttan veri gelmiyor.
- **Board: PICGenios**, mikrodenetleyici PIC16F877A, saat **4 MHz**. gpboard seri portu hiç açmıyor, onunla çalışmaz.
- **File → Configure**: seri port **COM5**. DTR/RTS reset kapalı olsun.
- Kartın sağdaki DIP anahtarlarından **P1, P2 ve TEMP**'i kapat; bu sensörleri Spare parts'tan kendimiz bağlıyoruz.
- **Modules → Spare parts**:

| Parça | Bağlantı | Ne için |
|---|---|---|
| LM35 | OUT → RA0 | sıcaklık (kaydırıcıyla değiştirilir) |
| Potansiyometre | → RA1 | sunucu yükü |
| LDR | A0 → RA2 | kapak (aydınlık = açık) |

- Butonlar kartın kendisinde: **RB0 = kapı**, **RB1 = acil**. Pull-up'lı oldukları için firmware'de `BUTON_AKTIF_YUKSEK` kapalı kalmalı (`tanimlar.inc`).
- Fan: kartın **COOLER**'ı (RC2 / PWM). Röle, buzzer ve alarm LED'i PORTD LED'lerinde (D0, D1, D2), D3 kalp atışı.
- Spare parts'ta VTerm varsa kaldır; RC6/RC7 hattını meşgul edebilir.
- Kurulumu **File → Save Workspace** ile `.pzw` olarak kaydet, bir daha baştan kurma.

### 3. Arayüz

`python arayuz.py` → port **COM6** → Bağlan. Paket sayacı artmalı, "Hatalı" 0 kalmalı.

PICSimLab yavaşladığında paketler gecikebilir; arayüz 2.5 saniye paket gelmezse "VERİ YOK" der.

### PICSimLab olmadan sanal port denemesi

Sahte PIC'i COM5'te çalıştır, arayüzü COM6'ya bağla:

```
python simulator.py COM5
```

## Dosyalar

| Dosya | Görevi |
|---|---|
| `protokol.py` | Paket yapısı: telemetri çözme, komut paketi oluşturma, checksum, byte akışından paket ayıklama |
| `seri.py` | Seri port: arka plan thread'inde okuma, komut gönderme, port listesi |
| `arayuz.py` | Tkinter penceresi: anlık değerler, grafik, kontroller, olay günlüğü, CSV kaydı |
| `simulator.py` | Sahte PIC: firmware'in kontrol mantığının Python kopyası |
| `test_*.py` | Birim testleri. Beklenen değerler MPLAB simülatöründe gerçek firmware'den alındı |

## Arayüzün özellikleri

- **Anlık değerler:** sıcaklık, fan %, sunucu yükü (pot), ışık (LDR), RTC saati, mod, kapı, kapak, acil, çıkışlar.
- **Alarm şeridi:** NORMAL (yeşil), ALARM (yanıp sönen kırmızı), VERİ YOK (gri, 2.5 saniye paket gelmezse). Alarmda sebep de yazılır.
- **Grafik:** son 60 saniyenin sıcaklığı (25/30/35/40 eşik çizgileriyle) ve fan hızı.
- **Kontroller:**
  - Otomatik/Manuel mod.
  - Fan hızı ve çıkışlar sadece manuel modda açılır. PIC de otomatik modda bu komutları reddeder.
  - Mod değişikliği PIC'ten gelen telemetriyle onaylanır; ekranda PIC'in gerçek durumu görünür. Çıkış kutuları da her zaman PIC'in gerçek çıkışlarını gösterir (örneğin acil durdurma bir komutu ezerse).
  - RTC saat ayarı, "PC saatini yaz".
- **Olay günlüğü:** alarm başlangıcı ve sebebi, alarm bitişi, mod değişimi, RTC hatası, bağlantı olayları, gönderilen komutlar.
- **CSV kaydı:** `kayitlar/` klasörüne zaman damgalı dosya (rapordaki grafikler için).
- **Hatalara dayanıklılık:**
  - Bozuk ya da yarım paketler checksum ile atılır.
  - Veri içinde 0xAA geçse de senkron kaybolmaz.
  - Kablo çekilirse bağlantı kapanır ve günlüğe yazılır.

## Görev dağılımı (bilgisayar mühendisleri)

Assembly'deki gibi herkesin sözlü savunmada anlatacağı bir parçası var:

| Kişi | Dosya / bölüm | Anlatması gereken |
|---|---|---|
| Kişi 1 | `arayuz.py`: genel yapı, `_guncelle`, `_ekrani_guncelle` | Thread + kuyruk + `after()` döngüsü; arayüz neden donmuyor |
| Kişi 2 (Melis) | `protokol.py`, `seri.py` | Paket yapısı, checksum, `PaketAyristirici`'nin senkron kaybını nasıl çözdüğü |
| Kişi 3 | `arayuz.py`: grafik, değer paneli, CSV | matplotlib'in Tkinter'a gömülmesi, 60 saniyelik kayan pencere |
| Kişi 4 | `arayuz.py`: kontroller ve olaylar, `simulator.py` | Komutların gönderilmesi, manuel/otomatik kilidi, olay tespiti, sahte PIC |
