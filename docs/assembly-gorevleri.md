# Assembly Görev Dağılımı

PIC16F877A, 4 MHz XT, PIC-AS. Kod stili lab föyleriyle aynı: `config` satırları, değişkenler `EQU` ile, `-Wl,-presetVec=0h` ayarı.
Kesme vektörü aynı `PSECT` içinde `ORG 0x04` ile yazıldığı için ek ayar gerekmez. Örnek: [firmware/kurulum_testi](../firmware/kurulum_testi/kurulum_testi.S).

## Dosyalar ve sahipleri

Kod: [firmware/proje](../firmware/proje). Bütün modüller yazıldı; proje derleniyor ve MPLAB simülatöründe test edildi. Herkes kendi dosyasını satır satır okuyup anlatabilir hale gelmeli (sözlü savunma).

MPLAB X projesinde **Source Files'a sadece `main.S` eklenir**; `.inc` dosyaları `#include` ile içeri alınır, ayrıca derlenmez.

| Dosya | Sahibi | İçerik |
|---|---|---|
| `main.S` | Kişi 1 | Config, reset vektörü, ISR, ana döngü, init |
| `tanimlar.inc` | Kişi 1 | RAM haritası, pin tanımları, ortak değişkenler, eşikler |
| `timer.inc` | Kişi 1 | Timer1 (100 ms tick) |
| `kontrol.inc` | Kişi 1 | Otomatik mod, alarm, acil durdurma, kalp atışı LED'i (RD3) |
| `usart.inc` | Kişi 2 | USART, telemetri paketi, komut paketi ayrıştırıcı |
| `adc.inc` | Kişi 3 | ADC, NTC / pot / LDR okuma |
| `gpio.inc` | Kişi 3 | Butonlar (debounce), çıkışlar |
| `pwm.inc` | Kişi 3 | CCP1 + Timer2, fan hızı |
| `i2c.inc` | Kişi 4 | MSSP I2C master sürücüsü |
| `rtc.inc` | Kişi 4 | DS1307 saat okuma/ayarlama |

`main.S` diğer dosyaları `#include` ile içeri alır. Her dosyayı sadece sahibi değiştirir; başkasının dosyasında değişiklik gerekiyorsa sahibine söylenir.

---

## Kişi 1: Çekirdek ve entegrasyon

**Neden:** Rubrikte "ISR yönetimi, context saving, bank seçimi" tek başına 10 puan. Bütün modüller bu iskeletin üstünde çalışıyor.

**Yazılacaklar:**
- **Config bitleri:** XT, WDT kapalı, LVP kapalı (föydekiyle aynı).
- **Reset vektörü (0x0000)** ve **kesme vektörü (0x0004)**.
- **ISR:**
  - Girişte W, STATUS ve PCLATH'i sakla, çıkışta geri yükle (context saving). W_TEMP ortak RAM'de (0x70–0x7F) olmalı, çünkü kesme hangi bankta gelirse gelsin erişilebilmeli.
  - Hangi kesmenin geldiğini bayraklardan kontrol et: TMR1IF → Timer1, RCIF → USART alma (Kişi 2'nin rutinini çağırır).
  - ISR **kısa** olacak: sadece bayrak kur ve gelen byte'ı kaydet. ADC okuma, I2C, paket gönderme ISR'de **yapılmaz**.
- **timer.inc:** Timer1'i 100 ms'de bir kesme verecek şekilde kur (prescaler 1:2, TMR1 = 0x3CB0). Her kesmede `tick_100ms` bayrağını kur.
- **Ana döngü:** Gecikme döngüsü yok (şartname yasaklıyor). Döngü sadece bayraklara bakar:
  - `tick_100ms` kurulduysa → sensörleri oku, RTC'yi oku, otomatik mod kararını ver, telemetri gönder.
  - `paket_hazir` kurulduysa → komutu işle.
- **Otomatik mod:** Sıcaklık eşiği aşılınca fan hızını artır, kapak açıksa (LDR) alarmı çal, acil butona basıldıysa fanı durdur.
- **tanimlar.inc:** Herkesin değişkeni için RAM aralığı ayırır (aşağıdaki tablo). Çakışma olmaması bu dosyaya bağlı.

**İlk test:** Timer1 kesmesiyle bir LED'in 500 ms'de bir yanıp sönmesi (TEKOPIC2'deki LED'lerde).

---

## Kişi 2: USART ve haberleşme protokolü

**Neden:** Şartname maddesi 1 (PC haberleşmesi). Python tarafıyla tek bağlantı noktası burası.

**Yazılacaklar:**
- **usart_init:** 9600 baud (BRGH=1, SPBRG=25), TX ve RX açık, RCIE kesmesi açık. RC6 çıkış, RC7 giriş.
- **usart_gonder:** W'deki byte'ı gönderir (TXIF'i bekleyerek).
- **usart_rx_isr:** ISR'den çağrılır. Gelen byte'ı alır ve **durum makinesine** (state machine) verir: `0xAA` bekle → CMD → VAL → CHK → `0x55`. Paket tamam ve checksum doğruysa `paket_hazir` bayrağını kurar. OERR (taşma) hatasını temizler.
- **komut_isle:** Ana döngüden çağrılır. CMD'ye göre ilgili rutini çağırır (`'P'` → pwm_ayarla, `'O'` → cikis_yaz, `'M'` → mod değiştir, `'T'` → RTC saatini ayarla).
- **telemetri_gonder:** Ortak değişkenlerden paketi oluşturur, checksum'ı hesaplar, gönderir.
- **docs/protokol.md** belgesinin sahibi; Python tarafıyla protokolü bu kişi netleştirir.

**İlk test:** PC'den gönderilen byte'ın geri gelmesi (echo). Sonra sabit bir telemetri paketi.

---

## Kişi 3: ADC, GPIO ve PWM

**Neden:** Şartname maddeleri 3, 4 ve 6. Rubrikte "ADC, Timer, PWM ve GPIO register'larının hatasız yapılandırılması" 15 puan.

**Yazılacaklar:**
- **adc_init:** AN0, AN1, AN2 analog; diğer pinler dijital (ADCON1). 10 bit, sağa yaslı.
- **adc_oku:** W'deki kanalı seçer, kısa bir bekleme (acquisition, birkaç µs; föydeki 500 ms'lik bekleme **değil**) sonra dönüşüm yapar, sonucu döndürür.
- **sensorleri_oku:** NTC (AN0), pot (AN1), LDR (AN2) okur, ortak değişkenlere yazar.
  - NTC dönüşümü (`ntc_donustur`): bölücü 5V - NTC - AN0 - ~1k - GND. Oda sıcaklığındaki okuma (`NTC_ORTAM_ADC` @ `NTC_ORTAM_C`) referans alınır, `°C = ORTAM + (ADC8 - REF) × 3/8`.
  - LM35 dönüşümü (`SENSOR_NTC` kapalıyken): 10 bit ve 5V referansla `°C ≈ ADC / 2`.
  - Simülasyon: PC'den `T` komutu gelirse (`sim_sicaklik` ≠ 255) sensör yerine o değer kullanılır.
- **gpio_init:** RB0, RB1 giriş (PORTB dahili pull-up'ları açık, OPTION_REG'de RBPU). RD0, RD1, RD2 çıkış.
- **butonlari_oku:** Debounce ile (tick sayarak, gecikme döngüsü olmadan). Sonucu `buton_durum`'a yazar.
- **cikis_yaz:** `cikislar` değişkeninin bit0–2'sini RD0–RD2'ye yazar. RD3'e dokunmaz (Kişi 1'in kalp atışı LED'i); `gpio_init`'te de TRISD'nin sadece bit0–2'si değiştirilir.
- **pwm_init:** CCP1 PWM modu, Timer2 açık, RC2 çıkış.
- **pwm_ayarla:** `pwm_deger` değişkenini (0–255) duty cycle'a yazar (CCPR1L + CCP1CON'un 5–4 bitleri).
- **butonlari_oku:** `buton_durum` bit0 = kapı, bit1 = acil; **1 = basılı** (pull-up olduğu için pinin tersi).

**İlk test:** TEKOPIC2'de pot değerine göre LED parlaklığının değişmesi (ADC + PWM birlikte).

---

## Kişi 4: I2C ve RTC

**Neden:** Şartname maddesi 2 (ikincil seri kanal). Rubrikte ayrı 10 puan. Projenin en "yeni" kısmı; labda görülmedi.

**Yazılacaklar:**
- **i2c_init:** MSSP I2C master modu, 100 kHz (SSPADD = 9). RC3 ve RC4 giriş olarak ayarlanır (MSSP kendisi sürer).
- **Temel I2C rutinleri:** `i2c_start`, `i2c_stop`, `i2c_restart`, `i2c_yaz` (W'deki byte'ı gönderir, ACK kontrol eder), `i2c_oku` (byte okur, ACK/NACK gönderir). Her biri SSPIF'i bekler ya da SSPCON2 bitlerini kontrol eder.
- **rtc_oku:** DS1307'den (adres 0xD0/0xD1) saniye, dakika, saat register'larını okur, ortak değişkenlere yazar. Değerler BCD formatında gelir.
- **rtc_saat_ayarla / rtc_dakika_ayarla:** W'deki ondalık değeri BCD'ye çevirip DS1307'ye yazar (PC'den gelen `'H'` / `'D'` komutları çağırır).
- **rtc_init:** Saniye register'ının 7. biti (CH) temizlenir, yoksa saat çalışmaz.
- RTC bağlı değilse ya da ACK gelmezse sistem kilitlenmemeli; `rtc_hata` sıfırdan farklı yapılıp devam edilmeli.

**İlk test:** DS1307'den saniyeyi okuyup TEKOPIC2'deki LED'lerde ya da LCD'de göstermek.

---

## RAM haritası (tanimlar.inc)

Herkes sadece kendi aralığını kullanır. Daha fazla yer gerekirse Kişi 1'e söylenir.

| Aralık | Kullanan | Örnek |
|---|---|---|
| 0x20–0x2F | Kişi 1 | bayraklar, sayaçlar, mod |
| 0x30–0x3F | Kişi 2 | rx durumu, rx tamponu, checksum |
| 0x40–0x4F | Kişi 3 | adc sonucu, debounce sayaçları |
| 0x50–0x5F | Kişi 4 | i2c geçici değişkenleri |
| 0x60–0x6F | Ortak veriler | sicaklik, pot, ldr, buton_durum, pwm_deger, saat, dakika, saniye, cikislar, rtc_hata |
| 0x70–0x7F | ISR (Kişi 1) | W_TEMP, STATUS_TEMP, PCLATH_TEMP |

## Ortak kurallar

1. **Her rutin Bank 0'da girer ve Bank 0'da çıkar.** Bank 1'e geçen rutin dönmeden Bank 0'a döner. Hataların çoğu buradan çıkar.
2. **Gecikme döngüsü yok.** Zamanlama gereken her şey `tick_100ms` ya da kısa µs beklemeleriyle yapılır.
3. **ISR'den uzun rutin çağrılmaz.** ISR bayrak kurar, iş ana döngüde yapılır.
4. **Rutin isimleri ve parametreler bu belgedeki gibi.** Değişiklik olursa önce bu belge güncellenir.
5. Herkes kendi modülünü önce **PICSimLab** ya da **TEKOPIC2** üzerinde tek başına test eder, sonra Kişi 1'e entegrasyon için verir.

## Pin tablosu

| Pin | Görev | Modül |
|---|---|---|
| RA0/AN0 | NTC (bölücü) | Kişi 3 |
| RA1/AN1 | Potansiyometre (güç tüketimi / nem) | Kişi 3 |
| RA2/AN2 | LDR (kapak / ışık) | Kişi 3 |
| RB0, RB1 | Butonlar (kapı sensörü, acil durdurma) | Kişi 3 |
| RC2/CCP1 | Fan PWM | Kişi 3 |
| RC3/SCL, RC4/SDA | DS1307 RTC | Kişi 4 |
| RC6/TX, RC7/RX | USB-UART | Kişi 2 |
| RD0 | Röle (yedek soğutma) | Kişi 3 |
| RD1 | Buzzer | Kişi 3 |
| RD2 | Alarm LED'i | Kişi 3 |
| RD3 | Kalp atışı LED'i (500 ms yanıp söner) | Kişi 1 |

RB3, RB6 ve RB7 boş bırakılır (programlama pinleri).

## Takvim

- **1. hafta:** Herkes kendi modülünü tek başına çalıştırır (ilk testler yukarıda).
- **2. hafta:** Kişi 1 modülleri tek projede birleştirir; Kişi 2 Python tarafıyla protokolü uçtan uca dener.
- **3. hafta:** Breadboard üzerinde tam sistem testi, hata ayıklama.

Python arayüzü de 4 bilgisayarcı arasında paylaşılacak; Assembly modülleri 1. hafta sonunda çalışır hale gelince Python işleri ayrıca dağıtılır.
