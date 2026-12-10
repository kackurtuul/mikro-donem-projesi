;==================================================
; pwm.inc - Fan hiz kontrolu (CCP1 + Timer2)
; Sahibi: Kisi 3
;
; PWM periyodu = (PR2 + 1) x 4 x Tosc x Timer2 prescaler
;              = 256 x 4 x 0.25 us x 1 = 256 us  ->  ~3.9 kHz
; Duty = CCPR1L : CCP1CON<5:4>  (10 bit). Biz sadece ust 8 biti
; (CCPR1L) kullaniyoruz: pwm_deger 0-255 -> %0 - %99.6
;==================================================

;--------------------------------------------------
; void pwm_init(){
;--------------------------------------------------
pwm_init:
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BCF TRISC,2              ; RC2/CCP1 cikis
    MOVLW 255
    MOVWF PR2                ; Periyot: Timer2 0-255 sayar
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    CLRF CCPR1L              ; Baslangicta duty = 0 (fan kapali)
    MOVLW 00001100B          ; CCP1CON:
                             ; bit5-4 DC1B = 00 (duty alt 2 bit)
                             ; bit3-0 CCP1M = 1100 (PWM modu)
    MOVWF CCP1CON
    MOVLW 00000100B          ; T2CON:
                             ; bit2   TMR2ON = 1
                             ; bit1-0 T2CKPS = 00 (prescaler 1)
    MOVWF T2CON
    RETURN
;}

;--------------------------------------------------
; void pwm_ayarla(){   100 ms'de bir ana donguden
;   pwm_deger (0-255) -> duty cycle
;   Yeni deger bir sonraki PWM periyodunda gecerli olur.
;--------------------------------------------------
pwm_ayarla:
    MOVF pwm_deger,W
    MOVWF CCPR1L
    RETURN
;}
