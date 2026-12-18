;==================================================
; main.S - Ana program
; Sahibi: Kisi 1
;
; PIC16F877A, 4 MHz XT, PIC-AS
; MPLAB X ayari: pic-as Global Options > Additional options:
;   -Wl,-presetVec=0h
;
; Calisma mantigi:
;  - Timer1 her 100 ms'de bir kesme uretir ve TICK bayragini kurar.
;  - USART her byte'ta kesme uretir; gecerli paket tamamlaninca
;    PAKET_HAZIR bayragi kurulur.
;  - Ana dongu gecikme dongusu KULLANMAZ, sadece bu bayraklara bakar.
;  - ISR kisa tutulur: sadece bayrak kurar ve gelen byte'i isler.
;    Sensor okuma, I2C, paket gonderme ana dongude yapilir.
;
; Kural: Her rutin Bank 0'da girer ve Bank 0'da cikar.
;==================================================
    #include <xc.inc>
    #include "tanimlar.inc"

    config FOSC = XT         ; XT osilator (4 MHz kristal)
    config WDTE = OFF        ; Watchdog kapali
    config PWRTE = ON        ; Power-up timer acik
    config BOREN = ON        ; Brown-out reset acik
    config LVP = OFF         ; Dusuk voltaj programlama kapali (RB3 serbest)
    config CPD = OFF
    config CP = OFF
    config WRT = OFF
    config DEBUG = OFF

    PSECT resetVec, class=CODE, delta=2

;--------------------------------------------------
; Reset vektoru (0x0000)
;--------------------------------------------------
    ORG 0x00
    GOTO MAIN

;--------------------------------------------------
; Kesme vektoru (0x0004)
;--------------------------------------------------
    ORG 0x04
ISR:
    ; --- Context saving ---
    MOVWF W_TEMP             ; W'yi sakla. W_TEMP ortak RAM'de (0x70),
                             ; kesme hangi bankta gelirse gelsin yazilabilir.
    SWAPF STATUS,W           ; STATUS'u W'ye al. MOVF yerine SWAPF cunku
                             ; SWAPF Z bayragini degistirmez.
    CLRF STATUS              ; Bank 0'a gec (RP0=RP1=0)
    MOVWF STATUS_TEMP
    MOVF PCLATH,W
    MOVWF PCLATH_TEMP
    CLRF PCLATH              ; Kesme kodu sayfa 0'da

    ; --- Kesme kaynagini bul ---
    BTFSC PIR1,PIR1_TMR1IF_POSITION
    CALL timer1_isr          ; timer.inc
    BTFSC PIR1,PIR1_RCIF_POSITION
    CALL usart_rx_isr        ; usart.inc

    ; --- Context restore (ters sirada) ---
    MOVF PCLATH_TEMP,W
    MOVWF PCLATH
    SWAPF STATUS_TEMP,W      ; Nibble'lari geri cevir
    MOVWF STATUS             ; Bank ve bayraklar eski haline doner
    SWAPF W_TEMP,F           ; W'yi STATUS'u bozmadan geri yukle:
    SWAPF W_TEMP,W           ; iki SWAPF = orijinal deger, bayrak etkilenmez
    RETFIE

;--------------------------------------------------
; main(){
;--------------------------------------------------
MAIN:
    CALL init

LOOP:
    ; PC'den komut geldiyse isle
    BTFSC PAKET_HAZIR
    CALL komut_isle          ; usart.inc

    ; 100 ms dolmadiysa basa don
    BTFSS TICK
    GOTO LOOP
    BCF TICK

    ; --- Her 100 ms'de bir ---
    CALL sensorleri_oku      ; adc.inc   -> sicaklik, pot, ldr
    CALL butonlari_oku       ; gpio.inc  -> buton_durum
    CALL rtc_oku             ; rtc.inc   -> saat, dakika, saniye
    CALL otomatik_kontrol    ; bu dosya  -> pwm_deger, cikislar, ALARM
    CALL pwm_ayarla          ; pwm.inc   <- pwm_deger
    CALL cikis_yaz           ; gpio.inc  <- cikislar
    CALL telemetri_gonder    ; usart.inc -> PC
    CALL kalp_atisi          ; bu dosya
    GOTO LOOP
;}

;--------------------------------------------------
; void init(){
;--------------------------------------------------
init:
    ; Ortak verileri sifirla (0x60-0x6F), FSR ile dolayli adresleme
    BCF STATUS,STATUS_IRP_POSITION
    MOVLW 0x60
    MOVWF FSR
init_temizle:
    CLRF INDF
    INCF FSR,F
    MOVF FSR,W
    XORLW 0x70
    BTFSS STATUS,STATUS_Z_POSITION
    GOTO init_temizle

    CLRF bayraklar
    CLRF kalp_sayac
    MOVLW 0xFF
    MOVWF sim_sicaklik       ; Simulasyon kapali baslar
    BSF MOD_OTO              ; Acilista otomatik mod

    ; Modulleri baslat
    CALL timer1_init         ; timer.inc
    CALL usart_init          ; usart.inc
    CALL adc_init            ; adc.inc
    CALL gpio_init           ; gpio.inc
    CALL pwm_init            ; pwm.inc
    CALL i2c_init            ; i2c.inc
    CALL rtc_init            ; rtc.inc

    ; Kalp atisi LED'i (RD3) cikis
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BCF TRISD,3
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    BCF KALP_LED

    ; Kesmeleri ac (en son, her sey hazir olduktan sonra)
    CLRF PIR1                ; Bekleyen bayraklari temizle
    BSF INTCON,INTCON_PEIE_POSITION    ; Cevre birimi kesmeleri
    BSF INTCON,INTCON_GIE_POSITION     ; Genel kesme izni
    RETURN
;}

;--------------------------------------------------
; Moduller
;--------------------------------------------------
    ; Kisi 1
    #include "timer.inc"
    #include "kontrol.inc"
    ; Kisi 2
    #include "usart.inc"
    ; Kisi 3
    #include "adc.inc"
    #include "gpio.inc"
    #include "pwm.inc"
    ; Kisi 4
    #include "i2c.inc"
    #include "rtc.inc"

    END
