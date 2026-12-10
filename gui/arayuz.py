"""Sunucu Kabini Izleme ve Sogutma - PC arayuzu.

Calistirma:  python arayuz.py
Kart yoksa port olarak SIMULATOR secilir.

Bolumler:
  - Ust cubuk: port secimi, baglan/kes, baglanti durumu
  - Sol: anlik degerler (sicaklik, fan, guc, isik, saat, mod, kapi, acil, kapak) + alarm seridi
  - Orta: son 60 saniyenin sicaklik ve fan grafigi
  - Sag: kontroller (mod, fan, cikislar, saat ayari)
  - Alt: olay gunlugu, CSV kayit
"""
import csv
import datetime
import os
import time
import tkinter as tk
from collections import deque
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from protokol import KMT_CIKIS, KMT_DAKIKA, KMT_MOD, KMT_PWM, KMT_SAAT
from seri import SeriBaglanti, portlari_listele

GRAFIK_SANIYE = 60
VERI_ZAMAN_ASIMI = 1.0      # Bu kadar saniye paket gelmezse "veri yok"
KAYIT_KLASORU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kayitlar")

RENK_ALARM = "#c62828"
RENK_NORMAL = "#2e7d32"
RENK_PASIF = "#757575"


def alarm_sebepleri(t):
    sebepler = []
    if t.acil:
        sebepler.append("ACIL DURDURMA")
    if t.sicaklik >= 40:
        sebepler.append(f"kritik sicaklik ({t.sicaklik} C)")
    if t.kapi_acik:
        sebepler.append("kapi acik")
    if t.kapak_acik:
        sebepler.append("kapak acik (isik)")
    return sebepler


class Arayuz:

    def __init__(self, kok):
        self.kok = kok
        kok.title("Sunucu Kabini Izleme ve Sogutma")
        kok.minsize(1000, 650)

        self.baglanti = None
        self.son = None                 # Son telemetri
        self.son_zaman = 0.0
        self.baslangic = time.monotonic()
        self.grafik_zaman = deque()
        self.grafik_sicaklik = deque()
        self.grafik_fan = deque()
        self.kayit_dosyasi = None
        self.kayit_yazici = None
        self.sim_pencere = None

        self._ust_cubuk()
        self._gunluk_paneli(kok)        # Once alt panel: pencere kuculunce ezilmesin
        govde = ttk.Frame(kok, padding=6)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(1, weight=1)
        govde.rowconfigure(0, weight=1)
        self._deger_paneli(govde)
        self._grafik_paneli(govde)
        self._kontrol_paneli(govde)

        self._kontrolleri_ayarla()
        kok.protocol("WM_DELETE_WINDOW", self.kapat)
        kok.after(100, self._guncelle)
        kok.after(500, self._grafigi_ciz)

    # ================= Arayuz parcalari =================
    def _ust_cubuk(self):
        cubuk = ttk.Frame(self.kok, padding=(6, 6, 6, 0))
        cubuk.pack(fill="x")
        ttk.Label(cubuk, text="Port:").pack(side="left")
        self.port_secim = ttk.Combobox(cubuk, width=14, state="readonly")
        self.port_secim.pack(side="left", padx=4)
        ttk.Button(cubuk, text="Yenile", command=self._portlari_yenile).pack(side="left")
        self.baglan_dugme = ttk.Button(cubuk, text="Baglan", command=self._baglan_kes)
        self.baglan_dugme.pack(side="left", padx=4)
        self.baglanti_etiket = tk.Label(cubuk, text="Bagli degil", fg=RENK_PASIF,
                                        font=("Segoe UI", 10, "bold"))
        self.baglanti_etiket.pack(side="left", padx=10)
        self.istatistik_etiket = ttk.Label(cubuk, text="")
        self.istatistik_etiket.pack(side="right")
        self._portlari_yenile()

    def _deger_paneli(self, ust):
        panel = ttk.LabelFrame(ust, text="Anlik degerler", padding=8)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.alarm_serit = tk.Label(panel, text="VERI YOK", bg=RENK_PASIF, fg="white",
                                    font=("Segoe UI", 14, "bold"), width=22, pady=8)
        self.alarm_serit.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.degerler = {}
        satirlar = [("sicaklik", "Sicaklik"), ("fan", "Fan"), ("guc", "Sunucu yuku (pot)"),
                    ("isik", "Isik (LDR)"), ("saat", "Saat (RTC)"), ("mod", "Mod"),
                    ("kapi", "Kapi"), ("kapak", "Kapak"), ("acil", "Acil durdurma"),
                    ("cikis", "Role / Buzzer / LED")]
        for i, (anahtar, baslik) in enumerate(satirlar, start=1):
            ttk.Label(panel, text=baslik + ":").grid(row=i, column=0, sticky="w", pady=2)
            etiket = tk.Label(panel, text="-", font=("Segoe UI", 12, "bold"), anchor="w")
            etiket.grid(row=i, column=1, sticky="w", padx=(8, 0))
            self.degerler[anahtar] = etiket

    def _grafik_paneli(self, ust):
        panel = ttk.LabelFrame(ust, text=f"Son {GRAFIK_SANIYE} saniye", padding=4)
        panel.grid(row=0, column=1, sticky="nsew")
        self.sekil = Figure(figsize=(5, 3.6), dpi=100)
        self.eksen_s = self.sekil.add_subplot(211)
        self.eksen_f = self.sekil.add_subplot(212, sharex=self.eksen_s)
        self.cizgi_s, = self.eksen_s.plot([], [], color="#d84315", lw=2)
        self.cizgi_f, = self.eksen_f.plot([], [], color="#1565c0", lw=2)
        self.eksen_s.set_ylabel("Sicaklik (C)")
        self.eksen_f.set_ylabel("Fan (%)")
        self.eksen_f.set_xlabel("Saniye")
        self.eksen_f.set_ylim(-5, 105)
        for y, renk in ((25, "#9e9e9e"), (30, "#9e9e9e"), (35, "#9e9e9e"), (40, RENK_ALARM)):
            self.eksen_s.axhline(y, color=renk, lw=0.8, ls="--")
        for eksen in (self.eksen_s, self.eksen_f):
            eksen.grid(alpha=0.3)
        self.sekil.tight_layout()
        self.tuval = FigureCanvasTkAgg(self.sekil, master=panel)
        self.tuval.get_tk_widget().pack(fill="both", expand=True)

    def _kontrol_paneli(self, ust):
        panel = ttk.LabelFrame(ust, text="Kontrol", padding=8)
        panel.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        ttk.Label(panel, text="Calisma modu", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.mod_secim = tk.IntVar(value=1)
        mod_cerceve = ttk.Frame(panel)
        mod_cerceve.pack(anchor="w", pady=(0, 10))
        ttk.Radiobutton(mod_cerceve, text="Otomatik", value=1, variable=self.mod_secim,
                        command=self._mod_gonder).pack(side="left")
        ttk.Radiobutton(mod_cerceve, text="Manuel", value=0, variable=self.mod_secim,
                        command=self._mod_gonder).pack(side="left", padx=8)

        ttk.Label(panel, text="Fan hizi (manuel)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.fan_secim = tk.IntVar(value=0)
        self.fan_kaydirici = ttk.Scale(panel, from_=0, to=100, variable=self.fan_secim,
                                       command=lambda _: self.fan_yazi.config(
                                           text=f"%{self.fan_secim.get()}"))
        self.fan_kaydirici.pack(fill="x")
        self.fan_kaydirici.bind("<ButtonRelease-1>", lambda _: self._fan_gonder())
        self.fan_yazi = ttk.Label(panel, text="%0")
        self.fan_yazi.pack(anchor="e", pady=(0, 10))

        ttk.Label(panel, text="Cikislar (manuel)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.cikis_secim = [tk.BooleanVar() for _ in range(3)]
        self.cikis_kutular = []
        for degisken, ad in zip(self.cikis_secim, ("Role (yedek sogutma)", "Buzzer", "Alarm LED")):
            kutu = ttk.Checkbutton(panel, text=ad, variable=degisken, command=self._cikis_gonder)
            kutu.pack(anchor="w")
            self.cikis_kutular.append(kutu)

        ttk.Separator(panel).pack(fill="x", pady=10)
        ttk.Label(panel, text="RTC saat ayari", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        saat_cerceve = ttk.Frame(panel)
        saat_cerceve.pack(anchor="w", pady=2)
        self.saat_girdi = ttk.Spinbox(saat_cerceve, from_=0, to=23, width=4, format="%02.0f")
        self.dakika_girdi = ttk.Spinbox(saat_cerceve, from_=0, to=59, width=4, format="%02.0f")
        self.saat_girdi.set("12")
        self.dakika_girdi.set("00")
        self.saat_girdi.pack(side="left")
        ttk.Label(saat_cerceve, text=":").pack(side="left")
        self.dakika_girdi.pack(side="left")
        self.saat_dugme = ttk.Button(panel, text="Saati yaz", command=self._saat_gonder)
        self.saat_dugme.pack(fill="x", pady=2)
        self.pc_saat_dugme = ttk.Button(panel, text="PC saatini yaz", command=self._pc_saati_gonder)
        self.pc_saat_dugme.pack(fill="x")

        ttk.Separator(panel).pack(fill="x", pady=10)
        self.kayit_secim = tk.BooleanVar()
        ttk.Checkbutton(panel, text="CSV'ye kaydet", variable=self.kayit_secim,
                        command=self._kayit_ac_kapat).pack(anchor="w")

    def _gunluk_paneli(self, ust):
        self.alt_cerceve = ttk.Frame(ust)
        self.alt_cerceve.pack(side="bottom", fill="x", padx=6, pady=(0, 6))
        panel = ttk.LabelFrame(self.alt_cerceve, text="Olay gunlugu", padding=4)
        panel.pack(side="left", fill="both", expand=True)
        self.gunluk = tk.Listbox(panel, height=7, font=("Consolas", 10))
        kaydirma = ttk.Scrollbar(panel, command=self.gunluk.yview)
        self.gunluk.config(yscrollcommand=kaydirma.set)
        self.gunluk.pack(side="left", fill="x", expand=True)
        kaydirma.pack(side="right", fill="y")

    # ================= Baglanti =================
    def _portlari_yenile(self):
        portlar = portlari_listele()
        self.port_secim["values"] = portlar
        if self.port_secim.get() not in portlar:
            self.port_secim.set(portlar[0])

    def _baglan_kes(self):
        if self.baglanti:
            self._baglantiyi_kapat("Baglanti kesildi")
            return
        port = self.port_secim.get()
        try:
            self.baglanti = SeriBaglanti(port)
        except Exception as e:
            messagebox.showerror("Baglanti hatasi", f"{port} acilamadi:\n{e}")
            return
        self.baglan_dugme.config(text="Kes")
        self.port_secim.config(state="disabled")
        self.son = None
        self.son_zaman = time.monotonic()
        self.olay(f"{port} portuna baglanildi")
        if self.baglanti.simulator:
            self._simulator_penceresi()
        self._kontrolleri_ayarla()

    def _baglantiyi_kapat(self, mesaj):
        self.baglanti.kapat()
        self.baglanti = None
        self.son = None
        if self.sim_pencere:
            self.sim_pencere.destroy()
            self.sim_pencere = None
        self.baglan_dugme.config(text="Baglan")
        self.port_secim.config(state="readonly")
        self.olay(mesaj)
        self._kontrolleri_ayarla()

    def gonder(self, komut, deger, aciklama):
        if not self.baglanti:
            return
        try:
            self.baglanti.gonder(komut, deger)
            self.olay(f"Komut gonderildi: {aciklama}")
        except Exception as e:
            self.olay(f"Gonderilemedi: {e}")

    # ================= Komutlar =================
    def _mod_gonder(self):
        oto = self.mod_secim.get()
        self.gonder(KMT_MOD, oto, "otomatik mod" if oto else "manuel mod")

    def _fan_gonder(self):
        yuzde = self.fan_secim.get()
        self.gonder(KMT_PWM, round(yuzde * 255 / 100), f"fan %{yuzde}")

    def _cikis_gonder(self):
        deger = sum(int(v.get()) << i for i, v in enumerate(self.cikis_secim))
        self.gonder(KMT_CIKIS, deger, f"cikislar {deger:03b}")

    def _saat_gonder(self, saat=None, dakika=None):
        try:
            saat = int(self.saat_girdi.get()) if saat is None else saat
            dakika = int(self.dakika_girdi.get()) if dakika is None else dakika
        except ValueError:
            messagebox.showwarning("Saat", "Saat ve dakika sayi olmali.")
            return
        if not (0 <= saat < 24 and 0 <= dakika < 60):
            messagebox.showwarning("Saat", "Saat 0-23, dakika 0-59 olmali.")
            return
        self.gonder(KMT_SAAT, saat, f"saat {saat:02d}")
        self.gonder(KMT_DAKIKA, dakika, f"dakika {dakika:02d}")

    def _pc_saati_gonder(self):
        simdi = datetime.datetime.now()
        self._saat_gonder(simdi.hour, simdi.minute)

    # ================= Guncelleme =================
    def _guncelle(self):
        if self.baglanti:
            while not self.baglanti.kuyruk.empty():
                self._paket_isle(self.baglanti.kuyruk.get())
            if not self.baglanti.acik:
                hata = self.baglanti.hata
                self._baglantiyi_kapat(f"Baglanti koptu: {hata}")
        self._ekrani_guncelle()
        self.kok.after(100, self._guncelle)

    def _paket_isle(self, t):
        onceki = self.son
        self.son = t
        self.son_zaman = time.monotonic()
        x = self.son_zaman - self.baslangic
        self.grafik_zaman.append(x)
        self.grafik_sicaklik.append(t.sicaklik)
        self.grafik_fan.append(t.fan_yuzde)
        while self.grafik_zaman and self.grafik_zaman[0] < x - GRAFIK_SANIYE:
            self.grafik_zaman.popleft()
            self.grafik_sicaklik.popleft()
            self.grafik_fan.popleft()
        if self.kayit_yazici:
            self.kayit_yazici.writerow([
                datetime.datetime.now().isoformat(timespec="milliseconds"), t.sicaklik,
                t.pot, t.ldr, int(t.kapi_acik), int(t.acil), t.pwm, t.saat_metni,
                "OTO" if t.otomatik else "MAN", int(t.alarm), f"{t.cikislar:03b}"])
        self._olaylari_bul(onceki, t)

    def _olaylari_bul(self, onceki, t):
        if onceki is None:
            self.mod_secim.set(int(t.otomatik))
            return
        if t.alarm and not onceki.alarm:
            self.olay("ALARM: " + ", ".join(alarm_sebepleri(t)))
        elif onceki.alarm and not t.alarm:
            self.olay("Alarm sona erdi")
        if t.otomatik != onceki.otomatik:
            self.olay("PIC modu: " + ("OTOMATIK" if t.otomatik else "MANUEL"))
            self.mod_secim.set(int(t.otomatik))
            self._kontrolleri_ayarla()
        if t.rtc_hata and not onceki.rtc_hata:
            self.olay("RTC okunamiyor (DS1307 baglantisini kontrol et)")

    def _ekrani_guncelle(self):
        t = self.son
        veri_var = t is not None and time.monotonic() - self.son_zaman < VERI_ZAMAN_ASIMI
        if self.baglanti and self.son is not None and not veri_var:
            self.baglanti_etiket.config(text=f"{self.baglanti.port_adi}: VERI GELMIYOR",
                                        fg=RENK_ALARM)
        elif self.baglanti:
            self.baglanti_etiket.config(text=f"{self.baglanti.port_adi}: bagli", fg=RENK_NORMAL)
        else:
            self.baglanti_etiket.config(text="Bagli degil", fg=RENK_PASIF)
        if self.baglanti:
            a = self.baglanti.ayristirici
            self.istatistik_etiket.config(text=f"Paket: {a.gecerli}   Hatali: {a.atilan}")

        if not veri_var:
            self.alarm_serit.config(text="VERI YOK", bg=RENK_PASIF)
            return
        if t.alarm:
            yanip = int(time.monotonic() * 2) % 2 == 0
            self.alarm_serit.config(text="ALARM", bg=RENK_ALARM if yanip else "#ef9a9a")
        else:
            self.alarm_serit.config(text="NORMAL", bg=RENK_NORMAL)

        d = self.degerler
        d["sicaklik"].config(text=f"{t.sicaklik} C",
                             fg=RENK_ALARM if t.sicaklik >= 40 else "black")
        d["fan"].config(text=f"%{t.fan_yuzde}  (PWM {t.pwm})")
        d["guc"].config(text=f"%{t.guc_yuzde}")
        d["isik"].config(text=f"{t.ldr}  ({'aydinlik' if t.kapak_acik else 'karanlik'})")
        d["saat"].config(text=t.saat_metni + ("  RTC HATASI" if t.rtc_hata else ""),
                         fg=RENK_ALARM if t.rtc_hata else "black")
        d["mod"].config(text="OTOMATIK" if t.otomatik else "MANUEL")
        d["kapi"].config(text="ACIK" if t.kapi_acik else "kapali",
                         fg=RENK_ALARM if t.kapi_acik else RENK_NORMAL)
        d["kapak"].config(text="ACIK" if t.kapak_acik else "kapali",
                          fg=RENK_ALARM if t.kapak_acik else RENK_NORMAL)
        d["acil"].config(text="BASILI" if t.acil else "yok",
                         fg=RENK_ALARM if t.acil else RENK_NORMAL)
        d["cikis"].config(text=" / ".join("ACIK" if b else "kapali"
                                          for b in (t.role, t.buzzer, t.alarm_led)))

        # Otomatik modda kontroller PIC'in o anki degerlerini gostersin;
        # manuel moda gecince kullanici kaldigi yerden devam eder.
        if t.otomatik:
            self.fan_secim.set(t.fan_yuzde)
            self.fan_yazi.config(text=f"%{t.fan_yuzde}")
            for i, degisken in enumerate(self.cikis_secim):
                degisken.set(bool(t.cikislar >> i & 1))

    def _grafigi_ciz(self):
        if self.grafik_zaman:
            son = self.grafik_zaman[-1]
            x = [z - son for z in self.grafik_zaman]
            self.cizgi_s.set_data(x, self.grafik_sicaklik)
            self.cizgi_f.set_data(x, self.grafik_fan)
            self.eksen_s.set_xlim(-GRAFIK_SANIYE, 0)
            alt, ust = min(self.grafik_sicaklik), max(self.grafik_sicaklik)
            self.eksen_s.set_ylim(min(alt, 20) - 2, max(ust, 42) + 2)
            self.tuval.draw_idle()
        self.kok.after(500, self._grafigi_ciz)

    def _kontrolleri_ayarla(self):
        bagli = self.baglanti is not None
        manuel = bagli and self.son is not None and not self.son.otomatik
        durum = "normal" if manuel else "disabled"
        self.fan_kaydirici.state(["!disabled"] if manuel else ["disabled"])
        for kutu in self.cikis_kutular:
            kutu.config(state=durum)
        for dugme in (self.saat_dugme, self.pc_saat_dugme):
            dugme.config(state="normal" if bagli else "disabled")

    # ================= Gunluk ve kayit =================
    def olay(self, mesaj):
        zaman = datetime.datetime.now().strftime("%H:%M:%S")
        self.gunluk.insert("end", f"[{zaman}] {mesaj}")
        self.gunluk.see("end")
        if self.gunluk.size() > 500:
            self.gunluk.delete(0)

    def _kayit_ac_kapat(self):
        if self.kayit_secim.get():
            os.makedirs(KAYIT_KLASORU, exist_ok=True)
            ad = datetime.datetime.now().strftime("kayit_%Y%m%d_%H%M%S.csv")
            yol = os.path.join(KAYIT_KLASORU, ad)
            self.kayit_dosyasi = open(yol, "w", newline="", encoding="utf-8")
            self.kayit_yazici = csv.writer(self.kayit_dosyasi)
            self.kayit_yazici.writerow(["zaman", "sicaklik", "pot", "ldr", "kapi", "acil",
                                        "pwm", "rtc_saat", "mod", "alarm", "cikislar"])
            self.olay(f"Kayit basladi: kayitlar/{ad}")
        elif self.kayit_dosyasi:
            self.kayit_dosyasi.close()
            self.kayit_dosyasi = self.kayit_yazici = None
            self.olay("Kayit durduruldu")

    # ================= Simulator penceresi =================
    def _simulator_penceresi(self):
        """Kart yokken sensorleri elle degistirmek icin."""
        pic = self.baglanti.simulator
        p = ttk.LabelFrame(self.alt_cerceve, text="Simulator: sensorler", padding=4)
        p.pack(side="right", fill="y", padx=(6, 0))
        self.sim_pencere = p

        def kaydirici(satir, ad, alt, ust, ilk, ayarla):
            ttk.Label(p, text=ad).grid(row=satir, column=0, sticky="w", padx=6, pady=1)
            deger = tk.IntVar(value=ilk)
            yazi = ttk.Label(p, text=str(ilk), width=4)
            yazi.grid(row=satir, column=2, padx=6)

            def degisti(_):
                ayarla(deger.get())
                yazi.config(text=str(deger.get()))
            ttk.Scale(p, from_=alt, to=ust, length=180, variable=deger,
                      command=degisti).grid(row=satir, column=1)

        kaydirici(0, "Sicaklik (C)", 0, 60, pic.sicaklik, lambda v: setattr(pic, "sicaklik", v))
        kaydirici(1, "Pot (yuk)", 0, 255, pic.pot, lambda v: setattr(pic, "pot", v))
        kaydirici(2, "LDR (0=aydinlik)", 0, 255, pic.ldr, lambda v: setattr(pic, "ldr", v))
        kutular = ttk.Frame(p)
        kutular.grid(row=3, column=0, columnspan=3, sticky="w", padx=6)
        for ad, alan in (("Kapi acik (RB0)", "kapi"), ("Acil (RB1)", "acil"),
                         ("RTC bagli", "rtc_var")):
            deger = tk.BooleanVar(value=getattr(pic, alan))
            ttk.Checkbutton(kutular, text=ad, variable=deger,
                            command=lambda a=alan, v=deger: setattr(pic, a, v.get())
                            ).pack(side="left", padx=(0, 8))

    def kapat(self):
        if self.baglanti:
            self.baglanti.kapat()
        if self.kayit_dosyasi:
            self.kayit_dosyasi.close()
        self.kok.destroy()


def main():
    try:                    # Windows olceklemesinde yazilar bulanik olmasin
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    kok = tk.Tk()
    Arayuz(kok)
    kok.mainloop()


if __name__ == "__main__":
    main()
