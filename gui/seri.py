"""Seri port katmani: arka planda PIC'ten veri okur, PIC'e komut gonderir.

Arayuz donmasin diye okuma ayri bir thread'de yapilir. Cozulen paketler bir
kuyruga (queue) konur; arayuz 100 ms'de bir kuyrugu bosaltir.
"""
import queue
import sys
import threading

import serial
from serial.tools import list_ports

from protokol import PaketAyristirici, komut_paketi

SIMULATOR = "SIMULATOR"
BAUD = 9600


def _kayit_defteri_portlari():
    """Windows'taki butun seri portlar. pyserial com0com gibi sanal portlari
    her zaman listelemiyor; Windows hepsini bu kayit defteri anahtarina yazar."""
    try:
        import winreg
        anahtar = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
    except (ImportError, OSError):
        return []
    portlar = []
    i = 0
    while True:
        try:
            portlar.append(winreg.EnumValue(anahtar, i)[1])
        except OSError:
            break
        i += 1
    winreg.CloseKey(anahtar)
    return portlar


def portlari_listele():
    portlar = {p.device for p in list_ports.comports()} | set(_kayit_defteri_portlari())
    sirali = sorted(portlar, key=lambda p: (len(p), p))
    return sirali + [SIMULATOR]


class SeriBaglanti:

    def __init__(self, port_adi):
        if port_adi == SIMULATOR:
            from simulator import SahtePIC
            self.port = SahtePIC()
            self.simulator = self.port
        else:
            # Windows'ta COM10 ve ustu ile CNCA0 gibi adlar \\.\ on eki ister
            ad = port_adi if port_adi.startswith("\\\\.\\") or sys.platform != "win32" \
                else "\\\\.\\" + port_adi
            self.port = serial.Serial(ad, BAUD, timeout=0.1)
            self.simulator = None
        self.port_adi = port_adi
        self.ayristirici = PaketAyristirici()
        self.kuyruk = queue.Queue()
        self.hata = None
        self._yazma_kilidi = threading.Lock()
        self._calisiyor = True
        self._thread = threading.Thread(target=self._okuma_dongusu, daemon=True)
        self._thread.start()

    def _okuma_dongusu(self):
        while self._calisiyor:
            try:
                veri = self.port.read(64)
            except Exception as e:          # Kablo cekildi, port kapandi vb.
                self.hata = str(e)
                self._calisiyor = False
                break
            if veri:
                for paket in self.ayristirici.besle(veri):
                    self.kuyruk.put(paket)

    def gonder(self, komut, deger):
        with self._yazma_kilidi:
            self.port.write(komut_paketi(komut, deger))

    @property
    def acik(self):
        return self._calisiyor

    def kapat(self):
        self._calisiyor = False
        self._thread.join(timeout=0.5)
        self.port.close()
