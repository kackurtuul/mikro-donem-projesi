;==================================================
; i2c.inc - MSSP I2C master surucusu
; Sahibi: Kisi 4
;
; RC3 = SCL, RC4 = SDA. Hat uzerinde pull-up direncleri olmali (4.7k).
; Hiz: Fosc / (4 x (SSPADD + 1)) = 4 MHz / (4 x 10) = 100 kHz
;
; Her islem SSPIF bayragini zaman asimiyla bekler. Cihaz bagli degilse
; ya da hat kilitlenirse sistem donmaz; i2c_hata bit0 kurulur.
; Bank kurali: Bu rutinler Bank 1'e gecer (SSPCON2) ama her zaman
; Bank 0'da cikar. Bank 1'deyken 0x50 gibi Bank 0 degiskenlerine
; DOKUNULMAZ (o adres Bank 1'de 0xD0 olur).
;==================================================

;--------------------------------------------------
; void i2c_init(){
;--------------------------------------------------
i2c_init:
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BSF TRISC,3              ; SCL giris (MSSP kendisi surer)
    BSF TRISC,4              ; SDA giris
    MOVLW 9
    MOVWF SSPADD             ; 100 kHz
    MOVLW 10000000B          ; SSPSTAT: SMP = 1 (100 kHz'de slew rate kontrolu kapali)
    MOVWF SSPSTAT
    CLRF SSPCON2
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    MOVLW 00101000B          ; SSPCON:
                             ; bit5   SSPEN = 1 (MSSP acik)
                             ; bit3-0 SSPM = 1000 (I2C master)
    MOVWF SSPCON
    BCF PIR1,PIR1_SSPIF_POSITION
    CLRF i2c_hata
    RETURN
;}

;--------------------------------------------------
; void i2c_bekle(){
;   SSPIF = 1 olana kadar bekler (islem bitti).
;   ~1 ms icinde olmazsa zaman asimi: i2c_hata bit0 = 1.
;   (100 kHz'de bir byte ~90 us surer; 1 ms bol bol yeter.)
;--------------------------------------------------
i2c_bekle:
    MOVLW 255
    MOVWF i2c_sayac
i2c_bekle_dongu:
    BTFSC PIR1,PIR1_SSPIF_POSITION     ; 4 komut x 255 = ~1 ms
    GOTO i2c_bekle_tamam
    DECFSZ i2c_sayac,F
    GOTO i2c_bekle_dongu
    BSF i2c_hata,0           ; Zaman asimi
    RETURN
i2c_bekle_tamam:
    BCF PIR1,PIR1_SSPIF_POSITION
    RETURN
;}

;--------------------------------------------------
; void i2c_start(){      Baslangic kosulu (SDA, SCL yuksekken duser)
; void i2c_restart(){    Tekrar baslangic (yazmadan okumaya gecerken)
; void i2c_stop(){       Bitis kosulu (SDA, SCL yuksekken yukselir)
;--------------------------------------------------
i2c_start:
    BCF PIR1,PIR1_SSPIF_POSITION
    BSF STATUS,STATUS_RP0_POSITION
    BSF SSPCON2,SSPCON2_SEN_POSITION
    BCF STATUS,STATUS_RP0_POSITION
    GOTO i2c_bekle

i2c_restart:
    BCF PIR1,PIR1_SSPIF_POSITION
    BSF STATUS,STATUS_RP0_POSITION
    BSF SSPCON2,SSPCON2_RSEN_POSITION
    BCF STATUS,STATUS_RP0_POSITION
    GOTO i2c_bekle

i2c_stop:
    BCF PIR1,PIR1_SSPIF_POSITION
    BSF STATUS,STATUS_RP0_POSITION
    BSF SSPCON2,SSPCON2_PEN_POSITION
    BCF STATUS,STATUS_RP0_POSITION
    GOTO i2c_bekle
;}

;--------------------------------------------------
; void i2c_yaz(char W){
;   W'deki byte'i gonderir. Karsi taraf ACK vermezse i2c_hata bit0 = 1.
;--------------------------------------------------
i2c_yaz:
    BCF PIR1,PIR1_SSPIF_POSITION
    MOVWF SSPBUF             ; Yazmak gonderimi baslatir
    CALL i2c_bekle
    BSF STATUS,STATUS_RP0_POSITION
    BTFSC SSPCON2,SSPCON2_ACKSTAT_POSITION ; ACKSTAT = 1: ACK gelmedi
    GOTO i2c_yaz_nack
    BCF STATUS,STATUS_RP0_POSITION
    RETURN
i2c_yaz_nack:
    BCF STATUS,STATUS_RP0_POSITION     ; Once Bank 0, sonra degiskene yaz
    BSF i2c_hata,0
    RETURN
;}

;--------------------------------------------------
; char i2c_oku(){   Donus: W = okunan byte
;   Okuduktan sonra: i2c_nack bit0 = 0 ise ACK ("devam et"),
;                    1 ise NACK ("son byte, yeter") gonderir.
;--------------------------------------------------
i2c_oku:
    BCF PIR1,PIR1_SSPIF_POSITION
    BSF STATUS,STATUS_RP0_POSITION
    BSF SSPCON2,SSPCON2_RCEN_POSITION  ; Almayi baslat
    BCF STATUS,STATUS_RP0_POSITION
    CALL i2c_bekle
    MOVF SSPBUF,W
    MOVWF i2c_veri

    ; ACK / NACK sec. i2c_nack ve PIR1 Bank 0'da: Bank 1'e gecmeden hallet.
    BCF PIR1,PIR1_SSPIF_POSITION
    BTFSC i2c_nack,0
    GOTO i2c_oku_nack
    BSF STATUS,STATUS_RP0_POSITION
    BCF SSPCON2,SSPCON2_ACKDT_POSITION ; ACKDT = 0: ACK
    GOTO i2c_oku_ack_gonder
i2c_oku_nack:
    BSF STATUS,STATUS_RP0_POSITION
    BSF SSPCON2,SSPCON2_ACKDT_POSITION ; ACKDT = 1: NACK
i2c_oku_ack_gonder:
    BSF SSPCON2,SSPCON2_ACKEN_POSITION ; ACK/NACK bitini gonder
    BCF STATUS,STATUS_RP0_POSITION
    CALL i2c_bekle
    MOVF i2c_veri,W
    RETURN
;}
