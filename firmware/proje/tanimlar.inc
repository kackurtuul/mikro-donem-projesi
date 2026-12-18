;==================================================
; tanimlar.inc - RAM haritasi, ortak degiskenler, pin tanimlari
; Sahibi: Kisi 1
;
; Herkes SADECE kendi araligini kullanir. Yer gerekirse Kisi 1'e soylenir.
;   0x20-0x2F  Kisi 1 (cekirdek)
;   0x30-0x3F  Kisi 2 (usart)
;   0x40-0x4F  Kisi 3 (adc, gpio, pwm)
;   0x50-0x5F  Kisi 4 (i2c, rtc)
;   0x60-0x6F  Ortak veriler (moduller arasi arayuz)
;   0x70-0x7F  ISR context saving (ortak RAM, her bankta ayni)
;==================================================

;--------------------------------------------------
; Kisi 1: 0x20-0x2F
;--------------------------------------------------
    bayraklar       EQU 0x20    ; Sistem bayraklari (asagida)
    kalp_sayac      EQU 0x21    ; Kalp atisi LED'i icin tick sayaci
    sim_sicaklik    EQU 0x22    ; PC simulasyon sicakligi, 0xFF = kapali (LM35 kullan)

    ; bayraklar bitleri:
    ;   TICK        Timer1: 100 ms gecti
    ;   PAKET_HAZIR USART: gecerli komut paketi geldi
    ;   MOD_OTO     1: otomatik mod, 0: manuel mod
    ;   ALARM       1: alarm durumu var
    #define TICK        bayraklar,0
    #define PAKET_HAZIR bayraklar,1
    #define MOD_OTO     bayraklar,2
    #define ALARM       bayraklar,3

;--------------------------------------------------
; Kisi 2: 0x30-0x3F
;--------------------------------------------------
    rx_durum        EQU 0x30    ; Paket durum makinesi (0-4)
    rx_byte         EQU 0x31    ; Son alinan byte
    rx_cmd          EQU 0x32    ; Alinmakta olan paketin CMD'si
    rx_val          EQU 0x33    ; Alinmakta olan paketin VAL'i
    rx_chk          EQU 0x34    ; Alinmakta olan paketin CHK'si
    komut_cmd       EQU 0x35    ; Dogrulanmis komut (ana donguye)
    komut_val       EQU 0x36    ; Dogrulanmis deger (ana donguye)
    tx_chk          EQU 0x37    ; Gonderilen paketin checksum'i
    tx_gecici       EQU 0x38    ; Gecici

;--------------------------------------------------
; Kisi 3: 0x40-0x4F
;--------------------------------------------------
    adc_kanal       EQU 0x40    ; Okunacak ADC kanali
    adc_h           EQU 0x41    ; ADC sonucu ust byte (10 bit, saga yasli)
    adc_l           EQU 0x42    ; ADC sonucu alt byte
    adc_sayac       EQU 0x43    ; Acquisition bekleme sayaci
    adc_gecici      EQU 0x44    ; Gecici
    btn_ham         EQU 0x45    ; Bu turda okunan buton durumu
    btn_onceki      EQU 0x46    ; Onceki turda okunan buton durumu
    gpio_gecici     EQU 0x47    ; Gecici

;--------------------------------------------------
; Kisi 4: 0x50-0x5F
;--------------------------------------------------
    i2c_sayac       EQU 0x50    ; Zaman asimi sayaci
    i2c_hata        EQU 0x51    ; bit0: son islemde hata (NACK / zaman asimi)
    i2c_nack        EQU 0x52    ; bit0: okuduktan sonra 1 = NACK, 0 = ACK gonder
    i2c_veri        EQU 0x53    ; Son okunan byte
    rtc_ham_sn      EQU 0x54    ; DS1307 saniye register'i (CH biti dahil)
    rtc_adres       EQU 0x55    ; Yazilacak DS1307 register adresi
    rtc_deger       EQU 0x56    ; Yazilacak deger
    bcd_onlar       EQU 0x57    ; Ondalik -> BCD donusumu
    bcd_birler      EQU 0x58

;--------------------------------------------------
; Ortak veriler: 0x60-0x6F
; Moduller birbirine bu degiskenler uzerinden veri verir.
;--------------------------------------------------
    sicaklik        EQU 0x60    ; Kisi 3 yazar: LM35, derece C
    pot             EQU 0x61    ; Kisi 3 yazar: potansiyometre 0-255
    ldr             EQU 0x62    ; Kisi 3 yazar: LDR 0-255
    buton_durum     EQU 0x63    ; Kisi 3 yazar: bit0 kapi, bit1 acil (1 = basili)
    pwm_deger       EQU 0x64    ; Kisi 1/2 yazar, Kisi 3 PWM'e uygular (0-255)
    saat            EQU 0x65    ; Kisi 4 yazar: BCD
    dakika          EQU 0x66    ; Kisi 4 yazar: BCD
    saniye          EQU 0x67    ; Kisi 4 yazar: BCD
    cikislar        EQU 0x68    ; Kisi 1/2 yazar, Kisi 3 pinlere uygular
                                ; bit0 RD0 role, bit1 RD1 buzzer, bit2 RD2 LED
    rtc_hata        EQU 0x69    ; Kisi 4 yazar: 0 = sorun yok, 0 disi = RTC cevap vermiyor

;--------------------------------------------------
; ISR context saving: 0x70-0x7F
;--------------------------------------------------
    W_TEMP          EQU 0x70
    STATUS_TEMP     EQU 0x71
    PCLATH_TEMP     EQU 0x72

;--------------------------------------------------
; Pinler
;--------------------------------------------------
    ; RA0/AN0  LM35            (Kisi 3)
    ; RA1/AN1  Potansiyometre  (Kisi 3)
    ; RA2/AN2  LDR             (Kisi 3)
    ; RB0      Kapi butonu     (Kisi 3)
    ; RB1      Acil durdurma   (Kisi 3)
    ; RC2      Fan PWM         (Kisi 3)
    ; RC3/RC4  I2C SCL/SDA     (Kisi 4)
    ; RC6/RC7  USART TX/RX     (Kisi 2)
    ; RD0-RD2  Role, buzzer, LED (Kisi 3)
    ; Kisi 1: sistem calisiyor gostergesi
    #define KALP_LED    PORTD,3

;--------------------------------------------------
; BUTON YONU  (!!! DEMODAN ONCE KONTROL ET !!!)
;   Gercek devre: butonlar PORTB pull-up ile, basiliyken pin = 0.
;                 -> asagidaki satir YORUM olmali (basina ; koy).
;   PICSimLab PICGenios karti: gercek devre gibi (pull-up) -> YORUM.
;   PICSimLab gpboard + Spare parts butonu: basiliyken pin = 1
;                 -> asagidaki satirin basindaki ; kaldirilmali.
;--------------------------------------------------
    ;#define BUTON_AKTIF_YUKSEK

;--------------------------------------------------
; ROLE YONU
;   Gercek devredeki 5V role karti TERS mantikli: IN = 0 iken role ceker.
;   -> asagidaki satir ACIK olmali. RD0 pine ters yazilir,
;      cikislar/telemetri yine mantiksal durumu gosterir (1 = role acik).
;   PICSimLab'da RD0 LED'i dogrudan izlenecekse satiri yorum yap.
;--------------------------------------------------
    #define ROLE_AKTIF_DUSUK

;--------------------------------------------------
; SICAKLIK SENSORU
;   SENSOR_NTC acik: AN0'da NTC bolucu (5V - NTC - AN0 - ~1k - GND).
;   Kapali: LM35 (10 mV/C).
;   NTC_ORTAM_ADC: oda sicakliginda (NTC_ORTAM_C) okunan 8 bit ADC.
;   18 Ara olcum: AN0 = 1.76 V -> 1.76 / 5 x 255 = 90
;--------------------------------------------------
    #define SENSOR_NTC
    NTC_ORTAM_ADC   EQU 90
    NTC_ORTAM_C     EQU 22

;--------------------------------------------------
; Sabitler
;--------------------------------------------------
    ; Timer1: 4 MHz -> 1 MHz komut saati, prescaler 1:2 -> 500 kHz
    ; 100 ms = 50000 sayim -> 65536 - 50000 = 15536 = 0x3CB0
    TMR1H_BASLANGIC EQU 0x3C
    TMR1L_BASLANGIC EQU 0xB0

    ; Otomatik mod esikleri (devre kurulunca ayarlanacak)
    ESIK_SICAK_1    EQU 25      ; >= 25 C: fan dusuk
    ESIK_SICAK_2    EQU 30      ; >= 30 C: fan orta
    ESIK_SICAK_3    EQU 35      ; >= 35 C: fan tam
    ESIK_KRITIK     EQU 40      ; >= 40 C: yedek sogutma rolesi + alarm
    ESIK_LDR        EQU 128     ; LDR < 128: aydinlik, kapak acik kabul edilir
                                ; (LDR modulu: aydinlikta dusuk, karanlikta yuksek gerilim.
                                ;  Breadboard'da: 10k VCC->RA2, LDR RA2->GND ayni sonucu verir.)

    FAN_DUSUK       EQU 80
    FAN_ORTA        EQU 160
    FAN_TAM         EQU 255

    ; DS1307 I2C adresleri (7 bit adres 0x68, sola kaydirilmis + R/W biti)
    RTC_YAZ_ADRES   EQU 0xD0
    RTC_OKU_ADRES   EQU 0xD1

    ; Paket byte'lari
    PAKET_BAS       EQU 0xAA
    PAKET_SON       EQU 0x55
