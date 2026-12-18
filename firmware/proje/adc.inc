;==================================================
; adc.inc - Analog girisler (LM35, potansiyometre, LDR)
; Sahibi: Kisi 3
;
; 10 bit ADC, saga yasli: sonuc = ADRESH(bit1-0) : ADRESL(8 bit), 0-1023
; Referans: VDD (5V) ve VSS (0V) -> 1 adim = 5V / 1024 = 4.88 mV
;==================================================

;--------------------------------------------------
; void adc_init(){
;--------------------------------------------------
adc_init:
    BSF STATUS,STATUS_RP0_POSITION     ; Bank 1
    BSF TRISA,0              ; RA0/AN0 giris (LM35)
    BSF TRISA,1              ; RA1/AN1 giris (pot)
    BSF TRISA,2              ; RA2/AN2 giris (LDR)
    MOVLW 10000010B          ; ADCON1:
                             ; bit7   ADFM = 1 (saga yasli)
                             ; bit6   ADCS2 = 0
                             ; bit3-0 PCFG = 0010: AN0-AN4 analog,
                             ;        PORTE dijital (lab foyundeki ayar)
    MOVWF ADCON1
    BCF STATUS,STATUS_RP0_POSITION     ; Bank 0
    MOVLW 01000001B          ; ADCON0:
                             ; bit7-6 ADCS = 01 (Fosc/8 -> Tad = 2 us,
                             ;        en az 1.6 us olmali)
                             ; bit5-3 CHS = 000 (kanal 0)
                             ; bit0   ADON = 1 (ADC acik)
    MOVWF ADCON0
    RETURN
;}

;--------------------------------------------------
; void adc_oku(char W){   W = kanal (0-7)
;   Sonuc: adc_h:adc_l (10 bit)
;   Sure: ~20 us bekleme + ~24 us donusum. Gecikme dongusu sayilmaz,
;   cok kisa ve sabit.
;--------------------------------------------------
adc_oku:
    MOVWF adc_kanal
    BCF STATUS,STATUS_C_POSITION
    RLF adc_kanal,F
    RLF adc_kanal,F
    RLF adc_kanal,F          ; kanal -> bit5-3 (CHS)
    MOVF adc_kanal,W
    IORLW 01000001B          ; ADCS = 01, ADON = 1
    MOVWF ADCON0

    ; Acquisition: kanal degisince ic kondansatorun dolmasi icin ~20 us bekle
    MOVLW 7
    MOVWF adc_sayac
adc_bekle:
    DECFSZ adc_sayac,F       ; 7 x 3 komut = ~21 us
    GOTO adc_bekle

    BSF ADCON0,ADCON0_GO_POSITION      ; Donusumu baslat
adc_donusum:
    BTFSC ADCON0,ADCON0_GO_POSITION    ; GO = 0 olunca donusum bitti
    GOTO adc_donusum

    MOVF ADRESH,W            ; ADRESH Bank 0'da
    MOVWF adc_h
    BSF STATUS,STATUS_RP0_POSITION     ; ADRESL Bank 1'de
    MOVF ADRESL,W
    BCF STATUS,STATUS_RP0_POSITION     ; W'yi bozmadan Bank 0'a don
    MOVWF adc_l
    RETURN
;}

;--------------------------------------------------
; char adc_8bit(char W){   W = kanal, donus: W = 0-255
;   10 bit sonucu 2 kez saga kaydirir (1023 -> 255)
;--------------------------------------------------
adc_8bit:
    CALL adc_oku
    BCF STATUS,STATUS_C_POSITION
    RRF adc_h,F
    RRF adc_l,F
    BCF STATUS,STATUS_C_POSITION
    RRF adc_h,F
    RRF adc_l,F
    MOVF adc_l,W
    RETURN
;}

;--------------------------------------------------
; char lm35_donustur(){   adc_h:adc_l -> W (derece C)
;   LM35: 10 mV / C.  1 ADC adimi = 4.88 mV
;   C = ADC x 4.88 / 10 = ADC x 0.488
;   Yaklasim: v = ADC / 2 ;  C = v - v/32  (= ADC x 0.484)
;   Ornek: 25 C -> 0.25 V -> ADC 51 -> v 25 -> 25 - 0 = 25
;          40 C -> 0.40 V -> ADC 81 -> v 40 -> 40 - 1 = 39
;   ADC >= 512 (>= 250 C) olamaz; olursa 255 doner.
;--------------------------------------------------
lm35_donustur:
    BCF STATUS,STATUS_C_POSITION
    RRF adc_h,F
    RRF adc_l,F              ; v = ADC / 2 (adc_l'de)
    MOVF adc_h,F
    BTFSS STATUS,STATUS_Z_POSITION
    RETLW 255                ; v > 255: sinir disi

    SWAPF adc_l,W            ; v / 16 (ust nibble -> alt nibble)
    ANDLW 00001111B
    MOVWF adc_gecici
    BCF STATUS,STATUS_C_POSITION
    RRF adc_gecici,F         ; v / 32
    MOVF adc_gecici,W
    SUBWF adc_l,W            ; W = v - v/32
    RETURN
;}

#ifdef SENSOR_NTC
;--------------------------------------------------
; char ntc_donustur(char W){   W = 8 bit ADC -> W = derece C
;   Oda sicakliginda (NTC_ORTAM_C) okunan deger NTC_ORTAM_ADC.
;   25 C civarinda egim ~2.7 adim/C -> C = ORTAM + (ADC - REF) x 3/8
;   x 3/8 = x/4 + x/8 (tasma olmadan). Sonuc 0-99 arasina sinirlanir.
;--------------------------------------------------
ntc_donustur:
    MOVWF adc_gecici
    MOVLW NTC_ORTAM_ADC
    SUBWF adc_gecici,F       ; adc_gecici = ADC - REF, C = 1 ise >= 0
    BTFSS STATUS,STATUS_C_POSITION
    GOTO ntc_soguk
    CALL ntc_uc_sekiz        ; W = fark x 3/8
    ADDLW NTC_ORTAM_C
    MOVWF adc_gecici
    SUBLW 99                 ; 99 - T, C = 0 ise T > 99
    BTFSS STATUS,STATUS_C_POSITION
    RETLW 99
    MOVF adc_gecici,W
    RETURN
ntc_soguk:
    COMF adc_gecici,F
    INCF adc_gecici,F        ; |fark|
    CALL ntc_uc_sekiz        ; W = |fark| x 3/8
    SUBLW NTC_ORTAM_C        ; W = ORTAM - W, C = 0 ise negatif
    BTFSS STATUS,STATUS_C_POSITION
    RETLW 0
    RETURN

ntc_uc_sekiz:                ; W = adc_gecici/4 + adc_gecici/8
    BCF STATUS,STATUS_C_POSITION
    RRF adc_gecici,F
    BCF STATUS,STATUS_C_POSITION
    RRF adc_gecici,F         ; x/4
    MOVF adc_gecici,W
    MOVWF adc_kanal          ; adc_kanal burada bos, gecici olarak kullan
    BCF STATUS,STATUS_C_POSITION
    RRF adc_gecici,W         ; x/8
    ADDWF adc_kanal,W
    RETURN
#endif

;--------------------------------------------------
; void sensorleri_oku(){   100 ms'de bir ana donguden
;--------------------------------------------------
sensorleri_oku:
#ifdef SENSOR_NTC
    MOVLW 0                  ; AN0: NTC bolucu (5V - NTC - AN0 - R - GND)
    CALL adc_8bit
    CALL ntc_donustur
#else
    MOVLW 0                  ; AN0: LM35
    CALL adc_oku
    CALL lm35_donustur
#endif
    MOVWF sicaklik

    MOVLW 1                  ; AN1: potansiyometre
    CALL adc_8bit
    MOVWF pot

; Simulasyon: PC'den T komutu geldiyse (sim_sicaklik != 0xFF)
;   LM35 yerine o deger kullanilir. Demoda sensor arizasina karsi yedek.
    INCF sim_sicaklik,W      ; 0xFF + 1 = 0 -> Z = 1: simulasyon kapali
    BTFSC STATUS,STATUS_Z_POSITION
    GOTO sim_yok
    MOVF sim_sicaklik,W
    MOVWF sicaklik
sim_yok:

    MOVLW 2                  ; AN2: LDR
    CALL adc_8bit
    MOVWF ldr
    RETURN
;}
