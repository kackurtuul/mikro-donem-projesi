"""PIC <-> PC haberleşme protokolü (docs/protokol.md ile birebir aynı).

PIC -> PC telemetri (12 byte, 100 ms'de bir):
    AA | TEMP | POT | LDR | GPIO_IN | PWM | SAAT | DAK | SN | DURUM | CHK | 55
    CHK = byte 1..9'un XOR'u

PC -> PIC komut (5 byte):
    AA | CMD | VAL | CHK | 55        CHK = CMD XOR VAL
"""
from dataclasses import dataclass

PAKET_BAS = 0xAA
PAKET_SON = 0x55
TELEMETRI_UZUNLUK = 12

# PIC'teki ESIK_LDR ile ayni: LDR bu degerin altindaysa aydinlik (kapak acik)
ESIK_LDR = 128

KMT_PWM = ord("P")      # VAL: 0-255 fan hizi (sadece manuel modda)
KMT_CIKIS = ord("O")    # VAL: bit0 role, bit1 buzzer, bit2 alarm LED (sadece manuel)
KMT_MOD = ord("M")      # VAL: 0 manuel, 1 otomatik
KMT_SAAT = ord("H")     # VAL: 0-23
KMT_DAKIKA = ord("D")   # VAL: 0-59 (saniye sifirlanir)
KMT_SIM = ord("T")      # VAL: 0-99 simulasyon sicakligi, 255 = kapali (sensor)
SIM_KAPALI = 255


def bcd_coz(deger: int) -> int:
    """BCD byte'i sayiya cevirir: 0x59 -> 59."""
    return (deger >> 4) * 10 + (deger & 0x0F)


@dataclass(frozen=True)
class Telemetri:
    """PIC'ten gelen tek bir telemetri paketinin cozulmus hali."""

    sicaklik: int   # derece C
    pot: int        # 0-255
    ldr: int        # 0-255, yuksek = karanlik
    gpio: int       # bit0 kapi, bit1 acil (1 = basili)
    pwm: int        # 0-255 fan
    saat_bcd: int
    dakika_bcd: int
    saniye_bcd: int
    durum: int      # bit0 mod, bit1 alarm, bit2 rtc hatasi, bit3-5 cikislar

    @property
    def kapi_acik(self) -> bool:
        return bool(self.gpio & 0x01)

    @property
    def acil(self) -> bool:
        return bool(self.gpio & 0x02)

    @property
    def otomatik(self) -> bool:
        return bool(self.durum & 0x01)

    @property
    def alarm(self) -> bool:
        return bool(self.durum & 0x02)

    @property
    def rtc_hata(self) -> bool:
        return bool(self.durum & 0x04)

    @property
    def cikislar(self) -> int:
        return (self.durum >> 3) & 0x07

    @property
    def role(self) -> bool:
        return bool(self.cikislar & 0x01)

    @property
    def buzzer(self) -> bool:
        return bool(self.cikislar & 0x02)

    @property
    def alarm_led(self) -> bool:
        return bool(self.cikislar & 0x04)

    @property
    def kapak_acik(self) -> bool:
        return self.ldr < ESIK_LDR

    @property
    def fan_yuzde(self) -> int:
        return round(self.pwm * 100 / 255)

    @property
    def guc_yuzde(self) -> int:
        return round(self.pot * 100 / 255)

    @property
    def saat_metni(self) -> str:
        if self.rtc_hata:
            return "--:--:--"
        return (f"{bcd_coz(self.saat_bcd):02d}:{bcd_coz(self.dakika_bcd):02d}:"
                f"{bcd_coz(self.saniye_bcd):02d}")


def checksum(veri) -> int:
    """Byte'larin XOR'u."""
    sonuc = 0
    for b in veri:
        sonuc ^= b
    return sonuc


def komut_paketi(komut: int, deger: int) -> bytes:
    """PIC'e gonderilecek 5 byte'lik komut paketini olusturur."""
    deger &= 0xFF
    return bytes([PAKET_BAS, komut, deger, komut ^ deger, PAKET_SON])


def telemetri_paketi(t: Telemetri) -> bytes:
    """Telemetri paketini byte'a cevirir (simulator ve testler icin)."""
    govde = bytes([t.sicaklik, t.pot, t.ldr, t.gpio, t.pwm,
                   t.saat_bcd, t.dakika_bcd, t.saniye_bcd, t.durum])
    return bytes([PAKET_BAS]) + govde + bytes([checksum(govde), PAKET_SON])


class PaketAyristirici:
    """Seri porttan parca parca gelen byte'lardan telemetri paketlerini cikarir.

    Paketler her zaman tam gelmez: bir okumada 7 byte, sonrakinde 17 byte
    gelebilir. Byte'lar tampona eklenir, tamponda gecerli bir paket bulundukca
    cikarilir.

    Senkron kaybi: 0xAA veri icinde de gecebilir (ornegin pot = 170). Bu
    yuzden 0xAA ile baslayan her 12 byte'i paket sanmayiz; bitis byte'i ve
    checksum da tutmali. Tutmazsa 1 byte kaydirip tekrar aranir.
    """

    def __init__(self):
        self._tampon = bytearray()
        self.gecerli = 0     # Basariyla cozulen paket sayisi
        self.atilan = 0      # Gecersiz oldugu icin atlanan baslangic sayisi

    def besle(self, veri: bytes) -> list:
        self._tampon += veri
        paketler = []
        while True:
            bas = self._tampon.find(PAKET_BAS)
            if bas < 0:
                self._tampon.clear()
                break
            if bas > 0:
                del self._tampon[:bas]
            if len(self._tampon) < TELEMETRI_UZUNLUK:
                break
            aday = self._tampon[:TELEMETRI_UZUNLUK]
            if aday[11] == PAKET_SON and aday[10] == checksum(aday[1:10]):
                paketler.append(Telemetri(*aday[1:10]))
                self.gecerli += 1
                del self._tampon[:TELEMETRI_UZUNLUK]
            else:
                self.atilan += 1
                del self._tampon[:1]
        return paketler
