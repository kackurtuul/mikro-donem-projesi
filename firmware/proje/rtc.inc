;==================================================
; rtc.inc - DS1307 gercek zaman saati
; Sahibi: Kisi 4
;
; DS1307 register'lari (degerler BCD: 0x59 = 59):
;   0x00 saniye  (bit7 = CH "clock halt": 1 ise saat durur)
;   0x01 dakika
;   0x02 saat    (bit6 = 0: 24 saat modu)
;
; Okuma sirasi: START, 0xD0 (yaz), register adresi 0x00,
;               RESTART, 0xD1 (oku), 3 byte oku (son byte'ta NACK), STOP
; DS1307 her okumada adresi kendisi bir arttirir.
;==================================================

;--------------------------------------------------
; void rtc_init(){
;   Saati bir kez okur. CH biti 1 ise (ilk calistirma / pil yok)
;   saniyeyi 0 yazarak saati baslatir.
;--------------------------------------------------
rtc_init:
    CALL rtc_oku
    MOVF rtc_hata,F
    BTFSS STATUS,STATUS_Z_POSITION
    RETURN                   ; RTC cevap vermiyor: devam et, kilitlenme
    BTFSS rtc_ham_sn,7
    RETURN                   ; Saat zaten calisiyor
    CLRF rtc_adres           ; Register 0 (saniye)
    MOVLW 0x00               ; CH = 0, saniye = 00
    GOTO rtc_yaz
;}

;--------------------------------------------------
; void rtc_oku(){   100 ms'de bir ana donguden
;   saat, dakika, saniye (BCD) -> ortak degiskenler
;   Hata olursa ortak degiskenlere dokunmaz, rtc_hata = 1.
;--------------------------------------------------
rtc_oku:
    CLRF i2c_hata
    CALL i2c_start
    MOVLW RTC_YAZ_ADRES
    CALL i2c_yaz
    MOVLW 0x00               ; Register 0'dan basla
    CALL i2c_yaz
    CALL i2c_restart
    MOVLW RTC_OKU_ADRES
    CALL i2c_yaz
    BTFSC i2c_hata,0         ; Cihaz cevap vermediyse okumaya gecme
    GOTO rtc_oku_hata

    BCF i2c_nack,0           ; ACK: devam edecegiz
    CALL i2c_oku
    MOVWF rtc_ham_sn
    CALL i2c_oku
    ANDLW 01111111B
    MOVWF bcd_onlar          ; Dakikayi gecici olarak sakla
    BSF i2c_nack,0           ; Son byte: NACK
    CALL i2c_oku
    ANDLW 00111111B          ; 24 saat modu: bit5-0
    MOVWF bcd_birler         ; Saati gecici olarak sakla
    CALL i2c_stop
    BTFSC i2c_hata,0
    GOTO rtc_oku_hata

    ; Hepsi basarili: ortak degiskenlere yaz
    MOVF rtc_ham_sn,W
    ANDLW 01111111B          ; CH bitini at
    MOVWF saniye
    MOVF bcd_onlar,W
    MOVWF dakika
    MOVF bcd_birler,W
    MOVWF saat
    CLRF rtc_hata
    RETURN

rtc_oku_hata:
    CALL i2c_stop            ; Hatti serbest birak
    MOVLW 1
    MOVWF rtc_hata
    RETURN
;}

;--------------------------------------------------
; void rtc_yaz(char W){   rtc_adres register'ina W'yi yazar
;--------------------------------------------------
rtc_yaz:
    MOVWF rtc_deger
    CLRF i2c_hata
    CALL i2c_start
    MOVLW RTC_YAZ_ADRES
    CALL i2c_yaz
    MOVF rtc_adres,W
    CALL i2c_yaz
    MOVF rtc_deger,W
    CALL i2c_yaz
    GOTO i2c_stop
;}

;--------------------------------------------------
; char ondalik_bcd(char W){   0-99 -> BCD   (ornek: 23 -> 0x23)
;   10 cikarilabildigi kadar cikarilir: cikarma sayisi onlar basamagi.
;--------------------------------------------------
ondalik_bcd:
    MOVWF bcd_birler
    CLRF bcd_onlar
bcd_dongu:
    MOVLW 10
    SUBWF bcd_birler,W       ; W = birler - 10
    BTFSS STATUS,STATUS_C_POSITION
    GOTO bcd_bitti           ; birler < 10
    MOVWF bcd_birler
    INCF bcd_onlar,F
    GOTO bcd_dongu
bcd_bitti:
    SWAPF bcd_onlar,W        ; onlar -> ust nibble
    IORWF bcd_birler,W       ; birler -> alt nibble
    RETURN
;}

;--------------------------------------------------
; void rtc_saat_ayarla(char W){   W = saat (0-23, ondalik)
;   usart.inc'teki 'H' komutu cagirir. Gecersiz deger yok sayilir.
;--------------------------------------------------
rtc_saat_ayarla:
    MOVWF rtc_deger
    MOVLW 24
    SUBWF rtc_deger,W
    BTFSC STATUS,STATUS_C_POSITION
    RETURN                   ; >= 24: gecersiz
    MOVF rtc_deger,W
    CALL ondalik_bcd         ; bit6 = 0 kalir: 24 saat modu
    MOVWF rtc_deger
    MOVLW 0x02
    MOVWF rtc_adres
    MOVF rtc_deger,W
    GOTO rtc_yaz
;}

;--------------------------------------------------
; void rtc_dakika_ayarla(char W){   W = dakika (0-59, ondalik)
;   'D' komutu cagirir. Saniyeyi de 0'lar (ve saati baslatir).
;--------------------------------------------------
rtc_dakika_ayarla:
    MOVWF rtc_deger
    MOVLW 60
    SUBWF rtc_deger,W
    BTFSC STATUS,STATUS_C_POSITION
    RETURN                   ; >= 60: gecersiz
    MOVF rtc_deger,W
    CALL ondalik_bcd
    MOVWF rtc_deger
    MOVLW 0x01
    MOVWF rtc_adres
    MOVF rtc_deger,W
    CALL rtc_yaz             ; Dakika
    CLRF rtc_adres
    MOVLW 0x00
    GOTO rtc_yaz             ; Saniye = 00, CH = 0
;}
