;==================================================
; KURULUM TESTI - PIC16F877A, 4 MHz XT
;
; Amac: MPLAB X + PIC-AS, PICSimLab ve TEKOPIC2 kurulumunun
; calistigini dogrulamak. Projenin kendisi DEGIL, sadece test.
;
; Ne yapar:
;  1. Acilista PC'ye "OK" gonderir (USART TX testi)
;  2. Timer1 kesmesi ile RD0 LED'ini 500 ms'de bir yakip sondurur
;     (100 ms tick x 5)
;  3. PC'den gelen her byte'i geri gonderir (USART RX testi, echo)
;
; Seri port: 9600 baud, 8N1
; MPLAB X ayari: pic-as Global Options > Additional options:
;   -Wl,-presetVec=0h
;==================================================
    #include <xc.inc>

    config FOSC = XT         ; XT osilator (4 MHz kristal)
    config WDTE = OFF        ; Watchdog kapali
    config PWRTE = ON        ; Power-up timer acik
    config BOREN = ON        ; Brown-out reset acik
    config LVP = OFF         ; Dusuk voltaj programlama kapali (RB3 serbest)
    config CPD = OFF
    config CP = OFF
    config WRT = OFF
    config DEBUG = OFF

;--------------------------------------------------
; Degiskenler
;--------------------------------------------------
    tick_sayac  EQU 0x20     ; 100 ms tick sayaci (0-4)
    bayraklar   EQU 0x21     ; bit0: yeni byte geldi
    rx_byte     EQU 0x22     ; PC'den gelen son byte

    ; Context saving degiskenleri ortak RAM'de (0x70-0x7F):
    ; kesme hangi bankta gelirse gelsin erisilebilir.
    W_TEMP      EQU 0x70
    STATUS_TEMP EQU 0x71
    PCLATH_TEMP EQU 0x72

    #define RX_VAR  bayraklar,0

;--------------------------------------------------
; Timer1: 4 MHz -> 1 MHz komut saati, prescaler 1:2 -> 500 kHz
; 100 ms = 50000 sayim -> baslangic = 65536 - 50000 = 15536 = 0x3CB0
;--------------------------------------------------
    TMR1H_BASLANGIC EQU 0x3C
    TMR1L_BASLANGIC EQU 0xB0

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
    MOVWF W_TEMP             ; W'yi sakla (bank fark etmez, ortak RAM)
    SWAPF STATUS,W           ; STATUS'u bayraklari bozmadan W'ye al
    CLRF STATUS              ; Bank 0'a gec
    MOVWF STATUS_TEMP
    MOVF PCLATH,W
    MOVWF PCLATH_TEMP
    CLRF PCLATH

    ; --- Timer1 kesmesi mi? ---
    BTFSS PIR1,PIR1_TMR1IF_POSITION
    GOTO ISR_RX
    BCF PIR1,PIR1_TMR1IF_POSITION      ; Bayragi temizle
    BCF T1CON,T1CON_TMR1ON_POSITION    ; Sayaci durdur, yeniden yukle
    MOVLW TMR1H_BASLANGIC
    MOVWF TMR1H
    MOVLW TMR1L_BASLANGIC
    MOVWF TMR1L
    BSF T1CON,T1CON_TMR1ON_POSITION
    INCF tick_sayac,F        ; 5 tick = 500 ms
    MOVLW 5
    SUBWF tick_sayac,W
    BTFSS STATUS,STATUS_Z_POSITION
    GOTO ISR_RX
    CLRF tick_sayac
    MOVLW 00000001B
    XORWF PORTD,F            ; RD0'yu ters cevir

ISR_RX:
    ; --- USART alma kesmesi mi? ---
    BTFSS PIR1,PIR1_RCIF_POSITION
    GOTO ISR_SON
    BTFSS RCSTA,RCSTA_OERR_POSITION    ; Tasma hatasi varsa
    GOTO ISR_RX_OKU
    BCF RCSTA,RCSTA_CREN_POSITION      ; CREN'i kapatip acarak temizle
    BSF RCSTA,RCSTA_CREN_POSITION
ISR_RX_OKU:
    MOVF RCREG,W             ; Okumak RCIF'i temizler
    MOVWF rx_byte
    BSF RX_VAR               ; Ana donguye haber ver

ISR_SON:
    ; --- Context restore ---
    MOVF PCLATH_TEMP,W
    MOVWF PCLATH
    SWAPF STATUS_TEMP,W
    MOVWF STATUS             ; Bank ve bayraklar eski haline doner
    SWAPF W_TEMP,F           ; SWAPF bayraklari etkilemez
    SWAPF W_TEMP,W
    RETFIE

;--------------------------------------------------
; main(){
;--------------------------------------------------
MAIN:
    CALL init

    MOVLW 'O'                ; Acilis mesaji
    CALL usart_gonder
    MOVLW 'K'
    CALL usart_gonder
    MOVLW 0x0D
    CALL usart_gonder
    MOVLW 0x0A
    CALL usart_gonder

LOOP:                        ; Gecikme dongusu yok, sadece bayrak kontrolu
    BTFSS RX_VAR
    GOTO LOOP
    BCF RX_VAR
    MOVF rx_byte,W
    CALL usart_gonder        ; Gelen byte'i geri gonder (echo)
    GOTO LOOP
;}

;--------------------------------------------------
; void init(){
;--------------------------------------------------
init:
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    CLRF TRISD               ; PORTD cikis (LED'ler)
    BSF TRISC,6              ; RC6/TX: datasheet geregi 1 (pini USART surer)
    BSF TRISC,7              ; RC7/RX: 1
    MOVLW 25                 ; 9600 baud: 4 MHz / (16 x (25+1)) = 9615
    MOVWF SPBRG
    MOVLW 00100100B          ; TXSTA: TXEN=1, SYNC=0, BRGH=1
    MOVWF TXSTA
    MOVLW 00100001B          ; PIE1: RCIE=1 (bit5), TMR1IE=1 (bit0)
    MOVWF PIE1
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0

    CLRF PORTD
    CLRF tick_sayac
    CLRF bayraklar
    MOVLW 10010000B          ; RCSTA: SPEN=1, CREN=1
    MOVWF RCSTA

    MOVLW TMR1H_BASLANGIC
    MOVWF TMR1H
    MOVLW TMR1L_BASLANGIC
    MOVWF TMR1L
    MOVLW 00010001B          ; T1CON: prescaler 1:2, TMR1ON=1
    MOVWF T1CON

    CLRF PIR1                ; Bekleyen bayraklari temizle
    BSF INTCON,INTCON_PEIE_POSITION    ; Cevre birimi kesmeleri
    BSF INTCON,INTCON_GIE_POSITION     ; Genel kesme izni
    RETURN
;}

;--------------------------------------------------
; void usart_gonder(char W){  W'deki byte'i gonderir
;--------------------------------------------------
usart_gonder:
    MOVWF TXREG              ; Byte'i gonder
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1 (TXSTA)
tx_bekle:
    BTFSS TXSTA,TXSTA_TRMT_POSITION    ; TRMT=1: byte tamamen cikti
    GOTO tx_bekle
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    RETURN
;}

    END
