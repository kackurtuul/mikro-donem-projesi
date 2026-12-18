;==================================================
; usart.inc - PC haberlesmesi (Hardware USART) ve protokol
; Sahibi: Kisi 2
;
; 9600 baud, 8N1. Paket yapisi: docs/protokol.md
;
; PIC -> PC telemetri (12 byte):
;   AA | TEMP | POT | LDR | GPIO_IN | PWM | SAAT | DAK | SN | DURUM | CHK | 55
;   CHK = byte 1..9'un XOR'u
;
; PC -> PIC komut (5 byte):
;   AA | CMD | VAL | CHK | 55        CHK = CMD XOR VAL
;==================================================

;--------------------------------------------------
; void usart_init(){
;--------------------------------------------------
usart_init:
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BSF TRISC,6              ; RC6/TX: datasheet geregi 1 (pini USART surer)
    BSF TRISC,7              ; RC7/RX: 1
                             ; Not: TRISC6=0 olursa bazi simulatorlerde (PICSimLab)
                             ; pini PORTC surer, TX hatti hep 0'da kalir.
    MOVLW 25                 ; Baud = Fosc / (16 x (SPBRG+1))
    MOVWF SPBRG              ;      = 4 MHz / (16 x 26) = 9615 (%0.16 hata)
    MOVLW 00100100B          ; TXSTA:
                             ; bit5 TXEN = 1 (gonderici acik)
                             ; bit4 SYNC = 0 (asenkron)
                             ; bit2 BRGH = 1 (yuksek hiz formulu)
    MOVWF TXSTA
    BSF PIE1,PIE1_RCIE_POSITION        ; Alma kesmesine izin ver
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    MOVLW 10010000B          ; RCSTA:
                             ; bit7 SPEN = 1 (seri port acik, RC6/RC7 USART'a gecer)
                             ; bit4 CREN = 1 (surekli alma)
    MOVWF RCSTA
    CLRF rx_durum
    RETURN
;}

;--------------------------------------------------
; void usart_gonder(char W){
;   W'deki byte'i gonderir. TXREG bosalana kadar bekler
;   (bir byte 9600 baud'da ~1 ms surer).
;--------------------------------------------------
usart_gonder:
    MOVWF TXREG              ; Byte'i gonder
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1 (TXSTA)
tx_bekle:
    BTFSS TXSTA,TXSTA_TRMT_POSITION    ; TRMT=1: byte tamamen cikti
    GOTO tx_bekle
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    RETURN
    ; Not: TXIF yerine TRMT bekleniyor. TXIF'i bekleyen surum gercek cipte ve
    ; MPLAB simulatorunde calisiyordu, ama PICSimLab'da ilk byte'ta takiliyordu
    ; (init'teki CLRF PIR1 sonrasi TXIF bir daha kurulmuyordu).
    ; W degismez; kesme gelirse ISR kendisi Bank 0'a gecer.
;}

;--------------------------------------------------
; void tx_veri(char W){
;   W'yi checksum'a ekler ve gonderir.
;   XORWF ...,F sonucu tx_chk'ya yazar, W degismez.
;--------------------------------------------------
tx_veri:
    XORWF tx_chk,F
    GOTO usart_gonder        ; usart_gonder'in RETURN'u bizim cagirana doner
;}

;--------------------------------------------------
; void usart_rx_isr(){   ISR'den cagrilir (Bank 0)
;
;   Paket durum makinesi (rx_durum):
;     0: 0xAA bekleniyor
;     1: CMD bekleniyor
;     2: VAL bekleniyor
;     3: CHK bekleniyor
;     4: 0x55 bekleniyor -> dogrula -> PAKET_HAZIR
;   Hatali paket sessizce atilir, durum 0'a doner.
;--------------------------------------------------
usart_rx_isr:
    ; Tasma hatasi (OERR) olursa alma durur; CREN kapatip acarak temizle
    BTFSS RCSTA,RCSTA_OERR_POSITION
    GOTO rx_oku
    BCF RCSTA,RCSTA_CREN_POSITION
    BSF RCSTA,RCSTA_CREN_POSITION
    CLRF rx_durum            ; Yarim kalan paketi at
rx_oku:
    MOVF RCREG,W             ; RCREG'i okumak RCIF'i temizler
    MOVWF rx_byte

    ; --- Duruma gore dallan ---
    MOVF rx_durum,W          ; MOVF Z bayragini gunceller
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO rx_bas_bekle        ; durum 0
    XORLW 1
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO rx_cmd_al           ; durum 1
    MOVF rx_durum,W
    XORLW 2
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO rx_val_al           ; durum 2
    MOVF rx_durum,W
    XORLW 3
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO rx_chk_al           ; durum 3
    GOTO rx_son_al           ; durum 4 (veya bozulmus deger: sifirlanir)

rx_bas_bekle:
    MOVF rx_byte,W
    XORLW PAKET_BAS
    BTFSC STATUS,STATUS_Z_POSITION
    INCF rx_durum,F          ; 0xAA geldi: durum 1
    RETURN

rx_cmd_al:
    MOVF rx_byte,W
    MOVWF rx_cmd
    INCF rx_durum,F
    RETURN

rx_val_al:
    MOVF rx_byte,W
    MOVWF rx_val
    INCF rx_durum,F
    RETURN

rx_chk_al:
    MOVF rx_byte,W
    MOVWF rx_chk
    INCF rx_durum,F
    RETURN

rx_son_al:
    CLRF rx_durum            ; Ne olursa olsun bastan basla
    MOVF rx_byte,W
    XORLW PAKET_SON
    BTFSS STATUS,STATUS_Z_POSITION
    RETURN                   ; Bitis byte'i yanlis: at
    MOVF rx_cmd,W            ; CMD ^ VAL ^ CHK == 0 olmali
    XORWF rx_val,W
    XORWF rx_chk,W
    BTFSS STATUS,STATUS_Z_POSITION
    RETURN                   ; Checksum yanlis: at
    MOVF rx_cmd,W            ; Gecerli paket: ana donguye ver
    MOVWF komut_cmd
    MOVF rx_val,W
    MOVWF komut_val
    BSF PAKET_HAZIR
    RETURN
;}

;--------------------------------------------------
; void komut_isle(){   Ana donguden cagrilir
;   'P' VAL: fan PWM (sadece manuel modda)
;   'O' VAL: cikislar bit0-2 (sadece manuel modda)
;   'M' VAL: 0 manuel, 1 otomatik
;   'H' VAL: RTC saat (0-23)
;   'D' VAL: RTC dakika (0-59)
;   'T' VAL: simulasyon sicakligi (0-99), 255 = kapat (LM35'e don)
;   Bilinmeyen komut yok sayilir.
;--------------------------------------------------
komut_isle:
    BCF PAKET_HAZIR
    MOVF komut_cmd,W
    XORLW 'P'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_pwm
    MOVF komut_cmd,W
    XORLW 'O'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_cikis
    MOVF komut_cmd,W
    XORLW 'M'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_mod
    MOVF komut_cmd,W
    XORLW 'H'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_saat
    MOVF komut_cmd,W
    XORLW 'D'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_dakika
    MOVF komut_cmd,W
    XORLW 'T'
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_sim
    RETURN

kmt_pwm:
    BTFSC MOD_OTO            ; Otomatik modda PC fani yonetemez
    RETURN
    MOVF komut_val,W
    MOVWF pwm_deger
    RETURN

kmt_cikis:
    BTFSC MOD_OTO
    RETURN
    MOVF komut_val,W
    ANDLW 00000111B          ; Sadece RD0-RD2
    MOVWF cikislar
    RETURN

kmt_mod:
    MOVF komut_val,F         ; Z=1 ise VAL=0
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO kmt_manuel
    BSF MOD_OTO
    RETURN
kmt_manuel:
    BCF MOD_OTO
    RETURN

kmt_sim:
    MOVF komut_val,W
    MOVWF sim_sicaklik
    RETURN

kmt_saat:
    MOVF komut_val,W
    GOTO rtc_saat_ayarla     ; rtc.inc (Kisi 4), W = saat
kmt_dakika:
    MOVF komut_val,W
    GOTO rtc_dakika_ayarla   ; rtc.inc (Kisi 4), W = dakika
;}

;--------------------------------------------------
; void telemetri_gonder(){   Ana donguden 100 ms'de bir cagrilir
;--------------------------------------------------
telemetri_gonder:
    MOVLW PAKET_BAS
    CALL usart_gonder
    CLRF tx_chk

    MOVF sicaklik,W
    CALL tx_veri
    MOVF pot,W
    CALL tx_veri
    MOVF ldr,W
    CALL tx_veri
    MOVF buton_durum,W
    CALL tx_veri
    MOVF pwm_deger,W
    CALL tx_veri
    MOVF saat,W
    CALL tx_veri
    MOVF dakika,W
    CALL tx_veri
    MOVF saniye,W
    CALL tx_veri

    ; DURUM: bit0 mod, bit1 alarm, bit2 rtc hatasi, bit3-5 cikislar
    MOVF cikislar,W
    ANDLW 00000111B
    MOVWF tx_gecici
    BCF STATUS,STATUS_C_POSITION       ; RLF carry'yi iceri alir, once temizle
    RLF tx_gecici,F
    RLF tx_gecici,F
    RLF tx_gecici,F          ; cikislar bit0-2 -> bit3-5
    BTFSC MOD_OTO
    BSF tx_gecici,0
    BTFSC ALARM
    BSF tx_gecici,1
    MOVF rtc_hata,F
    BTFSS STATUS,STATUS_Z_POSITION
    BSF tx_gecici,2
    MOVF tx_gecici,W
    CALL tx_veri

    MOVF tx_chk,W
    CALL usart_gonder
    MOVLW PAKET_SON
    CALL usart_gonder
    RETURN
;}
