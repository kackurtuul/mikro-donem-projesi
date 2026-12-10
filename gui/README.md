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

1. com0com ile sanal bir port çifti oluştur: örneğin COM10 ↔ COM11.
2. PICSimLab'ın ana penceresinde seri port olarak COM10'u seç. Kodu yükle, simülasyonu başlat.
3. `python arayuz.py` → port **COM11** → Bağlan.

Arayüzü PICSimLab olmadan ama gerçek bir seri port üzerinden denemek için sahte PIC'i COM10'da çalıştır, arayüzü COM11'e bağla:

```
python simulator.py COM10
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
- **Alarm şeridi:** NORMAL (yeşil), ALARM (yanıp sönen kırmızı), VERİ YOK (gri, 1 saniye paket gelmezse).
- **Grafik:** son 60 saniyenin sıcaklığı (25/30/35/40 eşik çizgileriyle) ve fan hızı.
- **Kontroller:**
  - Otomatik/Manuel mod.
  - Fan hızı ve çıkışlar sadece manuel modda açılır. PIC de otomatik modda bu komutları reddeder.
  - Mod değişikliği PIC'ten gelen telemetriyle onaylanır; ekranda PIC'in gerçek durumu görünür.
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
