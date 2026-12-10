"""Seri port katmani: arka planda PIC'ten veri okur, PIC'e komut gonderir.

Arayuz donmasin diye okuma ayri bir thread'de yapilir. Cozulen paketler bir
kuyruga (queue) konur; arayuz 100 ms'de bir kuyrugu bosaltir.
"""
import queue
import threading

import serial
from serial.tools import list_ports

from protokol import PaketAyristirici, komut_paketi

SIMULATOR = "SIMULATOR"
BAUD = 9600


def portlari_listele():
    return [p.device for p in list_ports.comports()] + [SIMULATOR]


class SeriBaglanti:

    def __init__(self, port_adi):
        if port_adi == SIMULATOR:
            from simulator import SahtePIC
            self.port = SahtePIC()
            self.simulator = self.port
        else:
            self.port = serial.Serial(port_adi, BAUD, timeout=0.1)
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
