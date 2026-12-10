"""Sahte PIC: kart olmadan arayuzu gelistirmek ve test etmek icin.

PIC'teki firmware'in davranisini Python'da taklit eder:
  - 100 ms'de bir 12 byte'lik telemetri paketi uretir
  - 5 byte'lik komut paketlerini PIC'teki gibi isler (P/O sadece manuel modda)
  - kontrol mantigi firmware/proje/kontrol.inc ile ayni

Iki kullanim sekli:
  1) Arayuzde port olarak "SIMULATOR" secilir (seri.py bunu kullanir).
  2) com0com ile gercek bir seri port uzerinden:
         python simulator.py COM11
     Arayuz de COM10'a baglanir. Boylece seri port katmani da test edilir.
"""
import sys
import threading
import time

from protokol import (KMT_CIKIS, KMT_DAKIKA, KMT_MOD, KMT_PWM, KMT_SAAT,
                      PAKET_BAS, PAKET_SON, ESIK_LDR, Telemetri, telemetri_paketi)

# firmware/proje/tanimlar.inc ile ayni esikler
ESIK_SICAK_1, ESIK_SICAK_2, ESIK_SICAK_3 = 25, 30, 35
ESIK_KRITIK = 40
FAN_DUSUK, FAN_ORTA, FAN_TAM = 80, 160, 255


def otomatik_kontrol(sicaklik, ldr, kapi, acil, otomatik, pwm, cikislar):
    """kontrol.inc'teki otomatik_kontrol'un aynisi. (pwm, cikislar, alarm) dondurur."""
    alarm = kapi or ldr < ESIK_LDR or sicaklik >= ESIK_KRITIK
    if acil:
        return 0, 0b110, True
    if not otomatik:
        return pwm, cikislar, alarm
    if sicaklik >= ESIK_SICAK_3:
        pwm = FAN_TAM
    elif sicaklik >= ESIK_SICAK_2:
        pwm = FAN_ORTA
    elif sicaklik >= ESIK_SICAK_1:
        pwm = FAN_DUSUK
    else:
        pwm = 0
    cikislar = 0b001 if sicaklik >= ESIK_KRITIK else 0
    if alarm:
        cikislar |= 0b110
    return pwm, cikislar, alarm


def bcd(sayi):
    return ((sayi // 10) << 4) | (sayi % 10)


class SahtePIC:
    """pyserial.Serial gibi davranir: read(), write(), close()."""

    def __init__(self):
        # Sensorler (simulator penceresinden degistirilir)
        self.sicaklik = 24
        self.pot = 128
        self.ldr = 200           # karanlik: kapak kapali
        self.kapi = False
        self.acil = False
        self.rtc_var = True
        # PIC'in kendi durumu
        self.otomatik = True
        self.pwm = 0
        self.cikislar = 0
        self.saat, self.dakika, self.saniye = 12, 0, 0
        self._tik = 0
        self._cikti = bytearray()
        self._rx = []
        self._kilit = threading.Lock()
        self._sonraki = time.monotonic()

    # ---- pyserial arayuzu ----
    def read(self, n=1):
        bekle = self._sonraki - time.monotonic()
        if bekle > 0:
            time.sleep(min(bekle, 0.1))
        with self._kilit:
            while time.monotonic() >= self._sonraki:
                self._dongu()
                self._sonraki += 0.1
            veri = bytes(self._cikti[:n])
            del self._cikti[:n]
        return veri

    def write(self, veri):
        with self._kilit:
            for b in veri:
                self._byte_al(b)
        return len(veri)

    def close(self):
        pass

    # ---- PIC'teki ana dongunun bir turu (100 ms) ----
    def _dongu(self):
        self._tik += 1
        if self._tik % 10 == 0:
            self.saniye += 1
            if self.saniye == 60:
                self.saniye = 0
                self.dakika += 1
                if self.dakika == 60:
                    self.dakika = 0
                    self.saat = (self.saat + 1) % 24
        self.pwm, self.cikislar, alarm = otomatik_kontrol(
            self.sicaklik, self.ldr, self.kapi, self.acil, self.otomatik,
            self.pwm, self.cikislar)
        durum = (int(self.otomatik) | int(alarm) << 1 | int(not self.rtc_var) << 2
                 | self.cikislar << 3)
        if self.rtc_var:
            zaman = (bcd(self.saat), bcd(self.dakika), bcd(self.saniye))
        else:
            zaman = (0, 0, 0)
        t = Telemetri(min(self.sicaklik, 255), self.pot, self.ldr,
                      int(self.kapi) | int(self.acil) << 1, self.pwm, *zaman, durum)
        self._cikti += telemetri_paketi(t)

    # ---- usart_rx_isr + komut_isle ----
    def _byte_al(self, b):
        self._rx.append(b)
        if self._rx[0] != PAKET_BAS:
            self._rx.clear()
            return
        if len(self._rx) < 5:
            return
        _, cmd, val, chk, son = self._rx
        self._rx.clear()
        if son == PAKET_SON and chk == cmd ^ val:
            self._komut_isle(cmd, val)

    def _komut_isle(self, cmd, val):
        if cmd == KMT_PWM and not self.otomatik:
            self.pwm = val
        elif cmd == KMT_CIKIS and not self.otomatik:
            self.cikislar = val & 0x07
        elif cmd == KMT_MOD:
            self.otomatik = val != 0
        elif cmd == KMT_SAAT and val < 24:
            self.saat = val
        elif cmd == KMT_DAKIKA and val < 60:
            self.dakika, self.saniye = val, 0


def com_port_uzerinden_calistir(port_adi):
    import serial
    pic = SahtePIC()
    ad = port_adi if port_adi.startswith("\\\\.\\") or sys.platform != "win32" \
        else "\\\\.\\" + port_adi
    port = serial.Serial(ad, 9600, timeout=0)
    print(f"Sahte PIC {port_adi} uzerinde calisiyor. Durdurmak icin Ctrl+C.")
    try:
        while True:
            port.write(pic.read(64))
            gelen = port.read(64)
            if gelen:
                pic.write(gelen)
    except KeyboardInterrupt:
        port.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Kullanim: python simulator.py COM11")
        sys.exit(1)
    com_port_uzerinden_calistir(sys.argv[1])
