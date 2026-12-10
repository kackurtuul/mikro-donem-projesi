# Kurulum Testi

Projenin kendisi değil; MPLAB X, PICSimLab, TEKOPIC2 ve seri port bağlantısının çalıştığını doğrulamak için.

**Ne yapar:**
1. Açılışta PC'ye `OK` gönderir.
2. RD0'daki LED 500 ms'de bir yanıp söner (Timer1 kesmesi).
3. PC'den gönderilen her karakteri geri gönderir (echo).

## 1. MPLAB X'te derleme

1. File → New Project → Microchip Embedded → Standalone Project
2. Device: **PIC16F877A**, Tool: Simulator (sonra değiştirilebilir), Compiler: **pic-as**
3. Projeye `kurulum_testi.S` dosyasını ekle (Source Files → Add Existing Item).
4. Production → Set Project Configuration → Customize → pic-as Global Options → Additional options: `-Wl,-presetVec=0h`
5. Build. Çıktı: `dist/default/production/*.hex`

## 2. PICSimLab'da test

1. Board olarak lab föyündeki kartı seç, işlemci **PIC16F877A**, saat **4 MHz**.
2. File → Load Hex ile hex dosyasını yükle.
3. RD0 LED'i yanıp sönmeli.
4. Seri port testi için sanal COM port çifti gerekir (com0com). PICSimLab'ın seri portunu çiftin bir ucuna, terminal programını diğer ucuna bağla.

## 3. TEKOPIC2'de test

1. "LED göstergeler" bölümündeki PORTD DIP anahtarlarını aç.
2. Programlama anahtarını PRG'ye al, MicroPro ile hex'i yükle, RUN'a al.
3. RD0 LED'i yanıp sönmeli.

## 4. Seri port (echo) testi

Bağlantı (USB-UART modülüyle):

| USB-UART modülü | PIC |
|---|---|
| TX | RC7/RX |
| RX | RC6/TX |
| GND | GND |

TX ve RX çapraz bağlanır. TEKOPIC2'nin kendi RS232 portu kullanılacaksa USB-RS232 kablosu gerekir.

Terminal (9600 baud, 8N1). Python kuruluysa:

```
python -m pip install pyserial
python -m serial.tools.miniterm COM3 9600
```

`COM3` yerine Aygıt Yöneticisi'nde görünen portu yaz. Reset sonrası `OK` gelmeli; yazdığın her karakter ekranda görünmeli.

## Sorun giderme

| Belirti | Olası sebep |
|---|---|
| LED yanıp sönmüyor | Kristal 4 MHz değil, config yanlış, PORTD DIP anahtarları kapalı |
| LED yanıp sönüyor ama hızı yanlış | Kristal frekansı farklı (Timer1 değeri 4 MHz'e göre) |
| `OK` gelmiyor | TX/RX ters bağlı, GND ortak değil, baud 9600 değil, yanlış COM port |
| Anlamsız karakterler geliyor | Baud hızı veya kristal frekansı uyuşmuyor |
| `OK` geliyor ama echo yok | Modülün TX ucu RC7'ye bağlı değil |
