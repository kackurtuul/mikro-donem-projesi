"""Protokol testleri.  Calistirma:  python -m unittest test_protokol  (gui klasorunde)"""
import unittest

from protokol import (KMT_MOD, KMT_PWM, PaketAyristirici, Telemetri, bcd_coz,
                      komut_paketi, telemetri_paketi)

# MPLAB simulatorunde PIC'in gercekten gonderdigi paketler (firmware testlerinden)
PIC_PAKETLERI = [
    "AA 00 00 FF 00 C8 00 00 00 28 1F 55",   # manuel, fan 200, cikislar 5
    "AA 29 00 FF 00 FF 00 00 00 3B 12 55",   # 41 C, fan tam, alarm
    "AA 1B 00 FF 02 00 00 00 00 33 D5 55",   # acil basili
]


class ProtokolTestleri(unittest.TestCase):

    def test_komut_paketi_pic_ile_ayni(self):
        # Assembly testlerinde PIC'e gonderilip dogru islenen paketler
        self.assertEqual(komut_paketi(KMT_PWM, 0xC8).hex(" ").upper(), "AA 50 C8 98 55")
        self.assertEqual(komut_paketi(KMT_MOD, 0).hex(" ").upper(), "AA 4D 00 4D 55")

    def test_pic_paketleri_cozuluyor(self):
        a = PaketAyristirici()
        paketler = a.besle(bytes.fromhex(" ".join(PIC_PAKETLERI)))
        self.assertEqual(len(paketler), 3)
        manuel, sicak, acil = paketler
        self.assertFalse(manuel.otomatik)
        self.assertEqual(manuel.pwm, 200)
        self.assertTrue(manuel.role and manuel.alarm_led and not manuel.buzzer)
        self.assertEqual(sicak.sicaklik, 41)
        self.assertTrue(sicak.alarm and sicak.otomatik)
        self.assertEqual(sicak.cikislar, 7)
        self.assertTrue(acil.acil)
        self.assertEqual(acil.pwm, 0)

    def test_parca_parca_gelen_veri(self):
        a = PaketAyristirici()
        veri = bytes.fromhex(" ".join(PIC_PAKETLERI))
        toplam = []
        for i in range(0, len(veri), 5):          # 5'er byte besle
            toplam += a.besle(veri[i:i + 5])
        self.assertEqual(len(toplam), 3)

    def test_cop_ve_bozuk_paket_atlanir(self):
        a = PaketAyristirici()
        iyi = bytes.fromhex(PIC_PAKETLERI[0])
        bozuk = bytearray(iyi)
        bozuk[5] ^= 0x01                           # bir bit bozulmus
        paketler = a.besle(b"\x13\xAA\x00" + bytes(bozuk) + iyi)
        self.assertEqual(len(paketler), 1)
        self.assertEqual(paketler[0].pwm, 200)
        self.assertGreater(a.atilan, 0)

    def test_veri_icinde_aa_olabilir(self):
        # pot = 0xAA (170): ayristirici yanlis senkronlanmamali
        t = Telemetri(25, 0xAA, 0xAA, 0, 0xAA, 0x12, 0x34, 0x56, 1)
        a = PaketAyristirici()
        paketler = a.besle(b"\xAA\xAA" + telemetri_paketi(t) + telemetri_paketi(t))
        self.assertEqual(paketler, [t, t])

    def test_bcd_ve_saat(self):
        self.assertEqual(bcd_coz(0x59), 59)
        t = Telemetri(25, 0, 255, 0, 0, 0x14, 0x05, 0x09, 1)
        self.assertEqual(t.saat_metni, "14:05:09")
        self.assertEqual(Telemetri(25, 0, 255, 0, 0, 0, 0, 0, 0x05).saat_metni, "--:--:--")

    def test_ldr_yonu(self):
        self.assertTrue(Telemetri(25, 0, 30, 0, 0, 0, 0, 0, 1).kapak_acik)     # aydinlik
        self.assertFalse(Telemetri(25, 0, 200, 0, 0, 0, 0, 0, 1).kapak_acik)   # karanlik


if __name__ == "__main__":
    unittest.main()
