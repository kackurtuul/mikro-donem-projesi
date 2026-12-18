;==================================================
; gpio.inc - Butonlar ve dijital cikislar
; Sahibi: Kisi 3
;
; Girisler: RB0 kapi sensoru, RB1 acil durdurma
;   PORTB dahili pull-up'lari acik: buton basili degilken pin 1,
;   basiliyken 0 okunur. buton_durum'da 1 = BASILI olacak sekilde ters cevrilir.
; Cikislar: RD0 role, RD1 buzzer, RD2 alarm LED (RD3 Kisi 1'in)
;==================================================

;--------------------------------------------------
; void gpio_init(){
;--------------------------------------------------
gpio_init:
#ifdef ROLE_AKTIF_DUSUK
    BSF PORTD,0              ; Cikis olmadan once RD0 = 1: ters role kapali baslar
#endif
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BCF OPTION_REG,OPTION_REG_nRBPU_POSITION  ; RBPU = 0: PORTB pull-up'lari acik
    BSF TRISB,0              ; RB0 giris
    BSF TRISB,1              ; RB1 giris
    BCF TRISD,0              ; RD0 cikis (role)
    BCF TRISD,1              ; RD1 cikis (buzzer)
    BCF TRISD,2              ; RD2 cikis (alarm LED)
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
#ifdef ROLE_AKTIF_DUSUK
    MOVLW 11111001B
    ANDWF PORTD,F            ; RD1-RD2 = 0, RD0 = 1 kalir (role kapali)
#else
    MOVLW 11111000B
    ANDWF PORTD,F            ; RD0-RD2 = 0, digerlerine dokunma
#endif
    CLRF btn_onceki
    CLRF buton_durum
    RETURN
;}

;--------------------------------------------------
; void butonlari_oku(){   100 ms'de bir ana donguden
;   Debounce (titresim giderme): Buton basilirken kontaklar birkac ms
;   titrer. Ayni deger 2 tur ust uste (100 ms arayla) okunursa
;   kabul edilir. Gecikme dongusu yok.
;--------------------------------------------------
butonlari_oku:
#ifdef BUTON_AKTIF_YUKSEK
    MOVF PORTB,W             ; PICSimLab: basili = 1, oldugu gibi oku
#else
    COMF PORTB,W             ; Gercek devre (pull-up): ters cevir, basili = 1
#endif
    ANDLW 00000011B          ; Sadece RB0, RB1
    MOVWF btn_ham
    XORWF btn_onceki,W       ; Onceki turla ayni mi?
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO btn_kabul
    MOVF btn_ham,W           ; Farkli: kaydet, bir sonraki turu bekle
    MOVWF btn_onceki
    RETURN
btn_kabul:
    MOVF btn_ham,W           ; Ayni: kararli, kabul et
    MOVWF buton_durum
    RETURN
;}

;--------------------------------------------------
; void cikis_yaz(){   100 ms'de bir ana donguden
;   cikislar bit0-2 -> RD0-RD2. RD3-RD7 korunur.
;--------------------------------------------------
cikis_yaz:
    MOVF PORTD,W
    ANDLW 11111000B          ; RD3-RD7'yi koru
    MOVWF gpio_gecici
    MOVF cikislar,W
    ANDLW 00000111B          ; Sadece bit0-2
#ifdef ROLE_AKTIF_DUSUK
    XORLW 00000001B          ; Ters role: mantiksal 1 -> RD0 = 0
#endif
    IORWF gpio_gecici,W      ; Birlestir
    MOVWF PORTD
    RETURN
;}
