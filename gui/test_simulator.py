"""Sahte PIC testleri. Beklenen degerler MPLAB simulatorunde gercek firmware'den alindi."""
import unittest

from protokol import KMT_CIKIS, KMT_MOD, KMT_PWM, KMT_SAAT, PaketAyristirici, komut_paketi
from simulator import SahtePIC, otomatik_kontrol


class KontrolTestleri(unittest.TestCase):

    def test_firmware_ile_ayni(self):
        # (sicaklik, ldr, kapi, acil) -> (pwm, cikislar, alarm), firmware testlerinden
        durumlar = [
            ((36, 255, False, False), (255, 0b000, False)),
            ((41, 255, False, False), (255, 0b111, True)),
            ((27, 255, False, True), (0, 0b110, True)),
            ((27, 0, False, False), (80, 0b110, True)),
            ((20, 255, False, False), (0, 0b000, False)),
            ((32, 255, True, False), (160, 0b110, True)),
        ]
        for (s, l, k, a), beklenen in durumlar:
            self.assertEqual(otomatik_kontrol(s, l, k, a, True, 0, 0), beklenen, (s, l, k, a))

    def test_manuel_modda_pc_ne_dediyse(self):
        self.assertEqual(otomatik_kontrol(45, 255, False, False, False, 200, 5), (200, 5, True))


class SahtePICTestleri(unittest.TestCase):

    def paketler(self, pic, adet=1):
        a = PaketAyristirici()
        sonuc = []
        while len(sonuc) < adet:
            sonuc += a.besle(pic.read(64))
        return sonuc

    def test_komutlar(self):
        pic = SahtePIC()
        pic.write(komut_paketi(KMT_PWM, 99))            # otomatikte reddedilir
        self.assertEqual(pic.pwm, 0)
        pic.write(komut_paketi(KMT_MOD, 0))
        pic.write(komut_paketi(KMT_PWM, 200))
        pic.write(komut_paketi(KMT_CIKIS, 0xFF))
        pic.write(komut_paketi(KMT_SAAT, 30))           # gecersiz saat, yok sayilir
        bozuk = bytearray(komut_paketi(KMT_PWM, 10))
        bozuk[3] ^= 1
        pic.write(bytes(bozuk))                          # checksum yanlis
        t = self.paketler(pic)[-1]
        self.assertFalse(t.otomatik)
        self.assertEqual((t.pwm, t.cikislar, t.saat_metni[:2]), (200, 7, "12"))

    def test_rtc_yok(self):
        pic = SahtePIC()
        pic.rtc_var = False
        t = self.paketler(pic)[-1]
        self.assertTrue(t.rtc_hata)
        self.assertEqual(t.saat_metni, "--:--:--")


if __name__ == "__main__":
    unittest.main()
