;==================================================
; kontrol.inc - Otomatik kontrol mantigi ve kalp atisi
; Sahibi: Kisi 1
;==================================================

;--------------------------------------------------
; void otomatik_kontrol(){
;   Alarm durumunu her modda hesaplar.
;   Acil durdurma her modda onceliklidir.
;   Otomatik modda fan hizini ve cikislari sicakliga gore belirler.
;   Manuel modda pwm_deger ve cikislar'a dokunmaz (PC belirler).
;
;   Karsilastirma: MOVLW K / SUBWF x,W  ->  C=1 ise x >= K
;--------------------------------------------------
otomatik_kontrol:
    ; --- Alarm: kapi acik, kapak acik (LDR) veya kritik sicaklik ---
    BCF ALARM
    BTFSC buton_durum,0      ; Kapi sensoru
    BSF ALARM
    MOVLW ESIK_LDR
    SUBWF ldr,W
    BTFSS STATUS,STATUS_C_POSITION     ; ldr < ESIK_LDR: aydinlik, kapak acik
    BSF ALARM
    MOVLW ESIK_KRITIK
    SUBWF sicaklik,W
    BTFSC STATUS,STATUS_C_POSITION     ; sicaklik >= ESIK_KRITIK
    BSF ALARM

    ; --- Acil durdurma ---
    BTFSS buton_durum,1
    GOTO oto_mod_mu
    BSF ALARM
    CLRF pwm_deger           ; Fan dursun
    MOVLW 00000110B          ; Buzzer + alarm LED, role kapali
    MOVWF cikislar
    RETURN

oto_mod_mu:
    BTFSS MOD_OTO
    RETURN                   ; Manuel mod: PC ne dediyse o

    ; --- Fan hizi: sicakliga gore kademeli ---
    MOVLW ESIK_SICAK_3
    SUBWF sicaklik,W
    BTFSC STATUS,STATUS_C_POSITION
    GOTO fan_tam
    MOVLW ESIK_SICAK_2
    SUBWF sicaklik,W
    BTFSC STATUS,STATUS_C_POSITION
    GOTO fan_orta
    MOVLW ESIK_SICAK_1
    SUBWF sicaklik,W
    BTFSC STATUS,STATUS_C_POSITION
    GOTO fan_dusuk
    CLRF pwm_deger           ; Serin: fan kapali
    GOTO oto_cikislar
fan_dusuk:
    MOVLW FAN_DUSUK
    MOVWF pwm_deger
    GOTO oto_cikislar
fan_orta:
    MOVLW FAN_ORTA
    MOVWF pwm_deger
    GOTO oto_cikislar
fan_tam:
    MOVLW FAN_TAM
    MOVWF pwm_deger

oto_cikislar:
    CLRF cikislar
    MOVLW ESIK_KRITIK
    SUBWF sicaklik,W
    BTFSC STATUS,STATUS_C_POSITION
    BSF cikislar,0           ; Kritik sicaklik: yedek sogutma rolesi
    BTFSS ALARM
    RETURN
    BSF cikislar,1           ; Alarm: buzzer
    BSF cikislar,2           ; Alarm: LED
    RETURN
;}

;--------------------------------------------------
; void kalp_atisi(){
;   RD3 LED'ini 500 ms'de bir ters cevirir (5 x 100 ms).
;   Sistem kilitlenirse LED durur; hata ayiklamada isimize yarar.
;--------------------------------------------------
kalp_atisi:
    INCF kalp_sayac,F
    MOVLW 5
    SUBWF kalp_sayac,W
    BTFSS STATUS,STATUS_Z_POSITION
    RETURN
    CLRF kalp_sayac
    MOVLW 00001000B
    XORWF PORTD,F            ; RD3 ters
    RETURN
;}
