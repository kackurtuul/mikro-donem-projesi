;==================================================
; timer.inc - Timer1, 100 ms zaman tabani
; Sahibi: Kisi 1
;
; 4 MHz kristal -> komut saati Fosc/4 = 1 MHz
; Prescaler 1:2 -> Timer1 500 kHz'de sayar (2 us / sayim)
; 100 ms / 2 us = 50000 sayim
; Timer1 16 bit, 65536'da tasar -> baslangic = 65536 - 50000 = 15536 = 0x3CB0
;==================================================

;--------------------------------------------------
; void timer1_init(){
;--------------------------------------------------
timer1_init:
    MOVLW TMR1H_BASLANGIC
    MOVWF TMR1H
    MOVLW TMR1L_BASLANGIC
    MOVWF TMR1L
    MOVLW 00010001B          ; T1CON:
                             ; bit5-4 T1CKPS = 01 (prescaler 1:2)
                             ; bit3   T1OSCEN = 0 (harici osilator yok)
                             ; bit1   TMR1CS = 0 (dahili saat Fosc/4)
                             ; bit0   TMR1ON = 1 (sayaci baslat)
    MOVWF T1CON
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BSF PIE1,PIE1_TMR1IE_POSITION      ; Timer1 kesmesine izin ver
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    RETURN
;}

;--------------------------------------------------
; void timer1_isr(){   ISR'den cagrilir (Bank 0)
;--------------------------------------------------
timer1_isr:
    BCF PIR1,PIR1_TMR1IF_POSITION      ; Bayragi temizle, yoksa kesme tekrar gelir
    BCF T1CON,T1CON_TMR1ON_POSITION    ; Yuklerken sayaci durdur
    MOVLW TMR1H_BASLANGIC
    MOVWF TMR1H
    MOVLW TMR1L_BASLANGIC
    MOVWF TMR1L
    BSF T1CON,T1CON_TMR1ON_POSITION
    BSF TICK                 ; Ana donguye: 100 ms gecti
    RETURN
;}
