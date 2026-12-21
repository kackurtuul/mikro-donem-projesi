"""Sunucu Kabini İzleme ve Soğutma - PC arayüzü.

Çalıştırma:  python arayuz.py
Kart yoksa port olarak SIMULATOR seçilir.

Yerleşim:
  - Üst şerit: başlık, CSV kaydı, port seçimi, bağlan/kes, bağlantı durumu, paket sayacı
  - Sol: alarm şeridi (sebepleriyle), değer kartları, durum göstergeleri
  - Orta: son 60 saniyenin sıcaklık ve fan grafiği
  - Sağ: kontroller (mod, fan, çıkışlar, simülasyon, RTC saati)
  - Alt: olay günlüğü (+ simülatör paneli)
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

from protokol import KMT_CIKIS, KMT_DAKIKA, KMT_MOD, KMT_PWM, KMT_SAAT, KMT_SIM, SIM_KAPALI
from seri import SeriBaglanti, portlari_listele

GRAFIK_SANIYE = 60
VERI_ZAMAN_ASIMI = 2.5      # Bu kadar saniye paket gelmezse "veri yok". PIC 100 ms'de
                            # bir gonderir; PICSimLab yuklenince anlik yavaslayabiliyor.
KAYIT_KLASORU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kayitlar")

# ---- Renkler ----
ARKA = "#eef1f5"        # pencere zemini
KART = "#ffffff"        # kart zemini
CIZGI = "#d7dde5"       # kart kenari
YAZI = "#1f2933"
SOLUK = "#6b7785"
MAVI = "#1565c0"
YESIL = "#2e7d32"
KIRMIZI = "#c62828"
TURUNCU = "#ef6c00"
GRI = "#8a949e"
BASLIK_ARKA = "#1f2a37"

YAZI_TIPI = "Segoe UI"


def alarm_sebepleri(t):
    sebepler = []
    if t.acil:
        sebepler.append("ACİL DURDURMA")
    if t.sicaklik >= 40:
        sebepler.append(f"kritik sıcaklık ({t.sicaklik} °C)")
    if t.kapi_acik:
        sebepler.append("kapı açık")
    if t.kapak_acik:
        sebepler.append("kapak açık (ışık)")
    return sebepler


def sicaklik_rengi(derece):
    if derece >= 40:
        return KIRMIZI
    if derece >= 35:
        return TURUNCU
    if derece >= 25:
        return MAVI
    return YESIL


class Gosterge:
    """Küçük renkli nokta + yazı: 'Kapı: kapalı' gibi durumlar için."""

    def __init__(self, ust, baslik):
        self.cerceve = tk.Frame(ust, bg=KART)
        self.nokta = tk.Canvas(self.cerceve, width=14, height=14, bg=KART, highlightthickness=0)
        self.daire = self.nokta.create_oval(2, 2, 12, 12, fill=GRI, outline="")
        self.nokta.pack(side="left", padx=(0, 6))
        tk.Label(self.cerceve, text=baslik, bg=KART, fg=SOLUK,
                 font=(YAZI_TIPI, 10)).pack(side="left")
        self.deger = tk.Label(self.cerceve, text="-", bg=KART, fg=YAZI,
                              font=(YAZI_TIPI, 10, "bold"))
        self.deger.pack(side="right")

    def ayarla(self, metin, renk):
        self.deger.config(text=metin, fg=renk)
        self.nokta.itemconfig(self.daire, fill=renk)


class Arayuz:

    def __init__(self, kok):
        self.kok = kok
        kok.title("Sunucu Kabini İzleme ve Soğutma")
        kok.configure(bg=ARKA)
        kok.minsize(1150, 720)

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

        self._stiller()
        self._ust_serit()
        self._gunluk_paneli(kok)        # Önce alt panel: pencere küçülünce ezilmesin
        govde = tk.Frame(kok, bg=ARKA)
        govde.pack(fill="both", expand=True, padx=10, pady=(8, 4))
        govde.columnconfigure(1, weight=1)
        govde.rowconfigure(0, weight=1)
        self._deger_paneli(govde)
        self._grafik_paneli(govde)
        self._kontrol_paneli(govde)

        self._kontrolleri_ayarla()
        kok.protocol("WM_DELETE_WINDOW", self.kapat)
        kok.after(100, self._guncelle)
        kok.after(500, self._grafigi_ciz)

    # ================= Görünüm =================
    def _stiller(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(".", font=(YAZI_TIPI, 10), background=KART, foreground=YAZI)
        s.configure("TCheckbutton", background=KART)
        s.map("TCheckbutton", background=[("disabled", KART), ("active", KART)],
              foreground=[("disabled", GRI)])
        s.configure("Ust.TCheckbutton", background=BASLIK_ARKA, foreground="white")
        s.map("Ust.TCheckbutton", background=[("active", BASLIK_ARKA)])
        s.configure("TRadiobutton", background=KART)
        s.configure("Horizontal.TScale", background=KART, troughcolor="#dfe5ec")
        s.configure("Ust.TCombobox", padding=3)
        s.configure("TButton", padding=(10, 4))
        s.configure("Ana.TButton", foreground="white", background=MAVI, padding=(14, 4))
        s.map("Ana.TButton", background=[("active", "#0d47a1"), ("disabled", GRI)])
        for ad, renk in (("Fan", MAVI), ("Yuk", TURUNCU), ("Isik", "#f9a825")):
            s.configure(f"{ad}.Horizontal.TProgressbar", troughcolor="#e6eaef",
                        background=renk, bordercolor="#e6eaef",
                        lightcolor=renk, darkcolor=renk, thickness=8)

    def _kart(self, ust, baslik, **pack):
        """Beyaz, ince kenarlı kart; iç çerçeveyi döndürür."""
        dis = tk.Frame(ust, bg=CIZGI)
        dis.pack(**pack)
        ic = tk.Frame(dis, bg=KART, padx=12, pady=10)
        ic.pack(fill="both", expand=True, padx=1, pady=1)
        if baslik:
            tk.Label(ic, text=baslik.upper(), bg=KART, fg=SOLUK,
                     font=(YAZI_TIPI, 9, "bold")).pack(anchor="w")
        return ic

    def _ust_serit(self):
        serit = tk.Frame(self.kok, bg=BASLIK_ARKA, padx=14, pady=10)
        serit.pack(fill="x")
        tk.Label(serit, text="❄  Sunucu Kabini İzleme ve Soğutma", bg=BASLIK_ARKA,
                 fg="white", font=(YAZI_TIPI, 15, "bold")).pack(side="left")
        tk.Label(serit, text="PIC16F877A", bg=BASLIK_ARKA, fg="#9aa7b4",
                 font=(YAZI_TIPI, 10)).pack(side="left", padx=(10, 0), pady=(5, 0))

        sag = tk.Frame(serit, bg=BASLIK_ARKA)
        sag.pack(side="right")
        self.istatistik_etiket = tk.Label(sag, text="", bg=BASLIK_ARKA, fg="#9aa7b4",
                                          font=(YAZI_TIPI, 9))
        self.istatistik_etiket.pack(side="right", padx=(12, 0))
        self.baglanti_etiket = tk.Label(sag, text="●  Bağlı değil", bg=BASLIK_ARKA,
                                        fg="#9aa7b4", font=(YAZI_TIPI, 10, "bold"))
        self.baglanti_etiket.pack(side="right", padx=(12, 0))
        self.baglan_dugme = ttk.Button(sag, text="Bağlan", style="Ana.TButton",
                                       command=self._baglan_kes)
        self.baglan_dugme.pack(side="right", padx=(6, 0))
        ttk.Button(sag, text="↻", width=3, command=self._portlari_yenile).pack(side="right")
        self.port_secim = ttk.Combobox(sag, width=12, state="readonly", style="Ust.TCombobox")
        self.port_secim.pack(side="right", padx=6)
        tk.Label(sag, text="Port", bg=BASLIK_ARKA, fg="white",
                 font=(YAZI_TIPI, 10)).pack(side="right")
        self.kayit_secim = tk.BooleanVar()
        self.kayit_kutu = ttk.Checkbutton(sag, text="CSV'ye kaydet", style="Ust.TCheckbutton",
                                          variable=self.kayit_secim,
                                          command=self._kayit_ac_kapat)
        self.kayit_kutu.pack(side="right", padx=(0, 18))
        self._portlari_yenile()

    def _deger_paneli(self, ust):
        sol = tk.Frame(ust, bg=ARKA, width=330)
        sol.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Alarm şeridi
        self.alarm_cerceve = tk.Frame(sol, bg=GRI, padx=12, pady=8)
        self.alarm_cerceve.pack(fill="x")
        self.alarm_serit = tk.Label(self.alarm_cerceve, text="VERİ YOK", bg=GRI, fg="white",
                                    font=(YAZI_TIPI, 16, "bold"))
        self.alarm_serit.pack(anchor="w")
        self.alarm_sebep = tk.Label(self.alarm_cerceve, text="Bir porta bağlanın", bg=GRI,
                                    fg="white", font=(YAZI_TIPI, 10), wraplength=290,
                                    justify="left")
        self.alarm_sebep.pack(anchor="w")

        # Sıcaklık + saat kartları
        ust_satir = tk.Frame(sol, bg=ARKA)
        ust_satir.pack(fill="x", pady=(10, 0))
        k = self._kart(ust_satir, "Sıcaklık", side="left", fill="both", expand=True)
        self.sicaklik_yazi = tk.Label(k, text="--", bg=KART, fg=YAZI,
                                      font=(YAZI_TIPI, 30, "bold"))
        self.sicaklik_yazi.pack(anchor="w")
        self.sicaklik_alt = tk.Label(k, text="NTC", bg=KART, fg=SOLUK, font=(YAZI_TIPI, 9))
        self.sicaklik_alt.pack(anchor="w")
        tk.Frame(ust_satir, bg=ARKA, width=10).pack(side="left")
        k = self._kart(ust_satir, "RTC saati", side="left", fill="both", expand=True)
        self.saat_yazi = tk.Label(k, text="--:--:--", bg=KART, fg=YAZI,
                                  font=("Consolas", 22, "bold"))
        self.saat_yazi.pack(anchor="w", pady=(6, 0))
        self.mod_yazi = tk.Label(k, text="-", bg=KART, fg=SOLUK, font=(YAZI_TIPI, 9, "bold"))
        self.mod_yazi.pack(anchor="w", pady=(4, 0))

        # Çubuklu değerler
        k = self._kart(sol, "Ölçümler", fill="x", pady=(10, 0))
        self.cubuklar = {}
        for anahtar, baslik, stil in (("fan", "Fan hızı", "Fan"),
                                      ("yuk", "Sunucu yükü (pot)", "Yuk"),
                                      ("isik", "Işık (LDR)", "Isik")):
            satir = tk.Frame(k, bg=KART)
            satir.pack(fill="x", pady=(6, 0))
            tk.Label(satir, text=baslik, bg=KART, fg=SOLUK, font=(YAZI_TIPI, 10)).pack(side="left")
            deger = tk.Label(satir, text="-", bg=KART, fg=YAZI, font=(YAZI_TIPI, 10, "bold"))
            deger.pack(side="right")
            cubuk = ttk.Progressbar(k, style=f"{stil}.Horizontal.TProgressbar",
                                    maximum=100, mode="determinate")
            cubuk.pack(fill="x", pady=(2, 0))
            self.cubuklar[anahtar] = (deger, cubuk)

        # Durum göstergeleri
        k = self._kart(sol, "Durum", fill="x", pady=(10, 0))
        self.gostergeler = {}
        for anahtar, baslik in (("kapi", "Kapı (RB0)"), ("kapak", "Kapak (LDR)"),
                                ("acil", "Acil durdurma (RB1)"), ("role", "Yedek soğutma rölesi"),
                                ("buzzer", "Buzzer"), ("led", "Alarm LED")):
            g = Gosterge(k, baslik)
            g.cerceve.pack(fill="x", pady=2)
            self.gostergeler[anahtar] = g

    def _grafik_paneli(self, ust):
        dis = tk.Frame(ust, bg=CIZGI)
        dis.grid(row=0, column=1, sticky="nsew")
        k = tk.Frame(dis, bg=KART, padx=8, pady=8)
        k.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(k, text=f"SON {GRAFIK_SANIYE} SANİYE", bg=KART, fg=SOLUK,
                 font=(YAZI_TIPI, 9, "bold")).pack(anchor="w", padx=4)

        self.sekil = Figure(figsize=(5, 3.6), dpi=100, facecolor=KART)
        self.eksen_s = self.sekil.add_subplot(211)
        self.eksen_f = self.sekil.add_subplot(212, sharex=self.eksen_s)
        self.cizgi_s, = self.eksen_s.plot([], [], color=KIRMIZI, lw=2.2)
        self.cizgi_f, = self.eksen_f.plot([], [], color=MAVI, lw=2.2, drawstyle="steps-post")
        self.dolgu_s = None
        self.dolgu_f = None
        self.eksen_s.set_ylabel("Sıcaklık (°C)", color=SOLUK)
        self.eksen_f.set_ylabel("Fan (%)", color=SOLUK)
        self.eksen_f.set_xlabel("Saniye (0 = şimdi)", color=SOLUK)
        self.eksen_f.set_ylim(-5, 105)
        # Eşik bantları: fan kademeleri ve kritik bölge
        self.eksen_s.axhspan(40, 200, color=KIRMIZI, alpha=0.07, lw=0)
        for y, ad in ((25, "düşük"), (30, "orta"), (35, "tam"), (40, "kritik")):
            renk = KIRMIZI if y == 40 else GRI
            self.eksen_s.axhline(y, color=renk, lw=0.8, ls="--")
            self.eksen_s.text(1.005, y, f" {y}° {ad}", transform=self.eksen_s.get_yaxis_transform(),
                              va="center", fontsize=8, color=renk)
        for eksen in (self.eksen_s, self.eksen_f):
            eksen.set_facecolor(KART)
            eksen.grid(alpha=0.25)
            for kenar in ("top", "right"):
                eksen.spines[kenar].set_visible(False)
            for kenar in ("left", "bottom"):
                eksen.spines[kenar].set_color(CIZGI)
            eksen.tick_params(colors=SOLUK, labelsize=9)
        self.eksen_s.set_xlim(-GRAFIK_SANIYE, 0)
        self.eksen_s.set_ylim(15, 45)
        self.sekil.subplots_adjust(left=0.11, right=0.87, top=0.97, bottom=0.12, hspace=0.25)
        self.tuval = FigureCanvasTkAgg(self.sekil, master=k)
        self.tuval.get_tk_widget().pack(fill="both", expand=True)

    def _kontrol_paneli(self, ust):
        sag = tk.Frame(ust, bg=ARKA, width=250)
        sag.grid(row=0, column=2, sticky="nsew", padx=(10, 0))

        # Mod: iki düğmeli seçici
        k = self._kart(sag, "Çalışma modu", fill="x")
        self.mod_secim = tk.IntVar(value=1)
        mod_satir = tk.Frame(k, bg=KART)
        mod_satir.pack(fill="x", pady=(6, 0))
        self.mod_dugmeler = {}
        for deger, ad in ((1, "Otomatik"), (0, "Manuel")):
            d = tk.Button(mod_satir, text=ad, relief="flat", bd=0, padx=10, pady=6,
                          font=(YAZI_TIPI, 10, "bold"), cursor="hand2",
                          command=lambda v=deger: self._mod_tikla(v))
            d.pack(side="left", fill="x", expand=True, padx=(0, 4) if deger else 0)
            self.mod_dugmeler[deger] = d
        self._mod_dugmelerini_boya()

        # Fan
        k = self._kart(sag, "Fan hızı (manuel)", fill="x", pady=(10, 0))
        self.fan_secim = tk.IntVar(value=0)
        self.fan_yazi = tk.Label(k, text="%0", bg=KART, fg=YAZI, font=(YAZI_TIPI, 18, "bold"))
        self.fan_yazi.pack(anchor="w")
        self.fan_kaydirici = ttk.Scale(k, from_=0, to=100, variable=self.fan_secim,
                                       command=lambda _: self.fan_yazi.config(
                                           text=f"%{self.fan_secim.get()}"))
        self.fan_kaydirici.pack(fill="x")
        self.fan_kaydirici.bind("<ButtonRelease-1>", lambda _: self._fan_gonder())
        tk.Label(k, text="Bırakınca PIC'e gönderilir", bg=KART, fg=SOLUK,
                 font=(YAZI_TIPI, 8)).pack(anchor="w")

        # Çıkışlar
        k = self._kart(sag, "Çıkışlar (manuel)", fill="x", pady=(10, 0))
        self.cikis_secim = [tk.BooleanVar() for _ in range(3)]
        self.cikis_kutular = []
        for degisken, ad in zip(self.cikis_secim, ("Röle (yedek soğutma)", "Buzzer", "Alarm LED")):
            kutu = ttk.Checkbutton(k, text=ad, variable=degisken, command=self._cikis_gonder)
            kutu.pack(anchor="w", pady=1)
            self.cikis_kutular.append(kutu)

        # Sıcaklık simülasyonu (sensör arızasına karşı yedek)
        k = self._kart(sag, "Sıcaklık simülasyonu", fill="x", pady=(10, 0))
        self.sim_acik = tk.BooleanVar(value=False)
        self.sim_secim = tk.IntVar(value=25)
        sim_satir = tk.Frame(k, bg=KART)
        sim_satir.pack(fill="x")
        ttk.Checkbutton(sim_satir, text="Sensör yerine kullan", variable=self.sim_acik,
                        command=self._sim_gonder).pack(side="left")
        self.sim_yazi = tk.Label(sim_satir, text="25 °C", bg=KART, fg=YAZI,
                                 font=(YAZI_TIPI, 11, "bold"))
        self.sim_yazi.pack(side="right")
        sim_kaydirici = ttk.Scale(k, from_=0, to=60, variable=self.sim_secim,
                                  command=lambda _: self.sim_yazi.config(
                                      text=f"{self.sim_secim.get()} °C"))
        sim_kaydirici.pack(fill="x")
        sim_kaydirici.bind("<ButtonRelease-1>", lambda _: self._sim_gonder())

        # RTC
        k = self._kart(sag, "RTC saat ayarı", fill="x", pady=(10, 0))
        saat_cerceve = tk.Frame(k, bg=KART)
        saat_cerceve.pack(anchor="w", pady=(6, 4))
        self.saat_girdi = ttk.Spinbox(saat_cerceve, from_=0, to=23, width=4, format="%02.0f")
        self.dakika_girdi = ttk.Spinbox(saat_cerceve, from_=0, to=59, width=4, format="%02.0f")
        self.saat_girdi.set("12")
        self.dakika_girdi.set("00")
        self.saat_girdi.pack(side="left")
        tk.Label(saat_cerceve, text=" : ", bg=KART, font=(YAZI_TIPI, 11, "bold")).pack(side="left")
        self.dakika_girdi.pack(side="left")
        self.saat_dugme = ttk.Button(k, text="Saati yaz", command=self._saat_gonder)
        self.saat_dugme.pack(fill="x", pady=2)
        self.pc_saat_dugme = ttk.Button(k, text="PC saatini yaz", command=self._pc_saati_gonder)
        self.pc_saat_dugme.pack(fill="x")

    def _gunluk_paneli(self, ust):
        self.alt_cerceve = tk.Frame(ust, bg=ARKA)
        self.alt_cerceve.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        k = self._kart(self.alt_cerceve, "Olay günlüğü", side="left", fill="both", expand=True)
        satir = tk.Frame(k, bg=KART)
        satir.pack(fill="both", expand=True, pady=(4, 0))
        self.gunluk = tk.Listbox(satir, height=6, font=("Consolas", 10), bd=0,
                                 highlightthickness=0, activestyle="none", bg=KART,
                                 selectbackground="#dbe7f5", selectforeground=YAZI)
        kaydirma = ttk.Scrollbar(satir, command=self.gunluk.yview)
        self.gunluk.config(yscrollcommand=kaydirma.set)
        self.gunluk.pack(side="left", fill="both", expand=True)
        kaydirma.pack(side="right", fill="y")

    def _mod_dugmelerini_boya(self):
        secili = self.mod_secim.get()
        for deger, d in self.mod_dugmeler.items():
            if deger == secili:
                d.config(bg=MAVI, fg="white", activebackground="#0d47a1", activeforeground="white")
            else:
                d.config(bg="#e6eaef", fg=YAZI, activebackground="#d5dbe3", activeforeground=YAZI)

    # ================= Bağlantı =================
    def _portlari_yenile(self):
        portlar = portlari_listele()
        self.port_secim["values"] = portlar
        if self.port_secim.get() not in portlar:
            self.port_secim.set(portlar[0])

    def _baglan_kes(self):
        if self.baglanti:
            self._baglantiyi_kapat("Bağlantı kesildi")
            return
        port = self.port_secim.get()
        try:
            self.baglanti = SeriBaglanti(port)
        except Exception as e:
            messagebox.showerror("Bağlantı hatası", f"{port} açılamadı:\n{e}")
            return
        self.baglan_dugme.config(text="Kes")
        self.port_secim.config(state="disabled")
        self.son = None
        self.son_zaman = time.monotonic()
        self.olay(f"{port} portuna bağlanıldı", "bilgi")
        if self.baglanti.simulator:
            self._simulator_penceresi()
        self._kontrolleri_ayarla()

    def _baglantiyi_kapat(self, mesaj):
        self.baglanti.kapat()
        self.baglanti = None
        self.son = None
        if self.sim_pencere:
            self.sim_pencere.master.destroy()      # kartın dış çerçevesi
            self.sim_pencere = None
        self.baglan_dugme.config(text="Bağlan")
        self.port_secim.config(state="readonly")
        self.olay(mesaj, "bilgi")
        self._kontrolleri_ayarla()

    def gonder(self, komut, deger, aciklama):
        if not self.baglanti:
            return
        try:
            self.baglanti.gonder(komut, deger)
            self.olay(f"→ PIC: {aciklama}", "komut")
        except Exception as e:
            self.olay(f"Gönderilemedi: {e}", "alarm")

    # ================= Komutlar =================
    def _mod_tikla(self, deger):
        if not self.baglanti:
            return
        self.mod_secim.set(deger)
        self._mod_gonder()

    def _mod_gonder(self):
        oto = self.mod_secim.get()
        self._mod_dugmelerini_boya()
        self.gonder(KMT_MOD, oto, "otomatik mod" if oto else "manuel mod")

    def _fan_gonder(self):
        yuzde = self.fan_secim.get()
        self.gonder(KMT_PWM, round(yuzde * 255 / 100), f"fan %{yuzde}")

    def _sim_gonder(self):
        if self.sim_acik.get():
            derece = self.sim_secim.get()
            self.gonder(KMT_SIM, derece, f"simülasyon {derece} °C")
        else:
            self.gonder(KMT_SIM, SIM_KAPALI, "simülasyon kapalı (sensör)")

    def _cikis_gonder(self):
        deger = sum(int(v.get()) << i for i, v in enumerate(self.cikis_secim))
        adlar = [ad for ad, v in zip(("röle", "buzzer", "LED"), self.cikis_secim) if v.get()]
        self.gonder(KMT_CIKIS, deger, "çıkışlar: " + (", ".join(adlar) if adlar else "hepsi kapalı"))

    def _saat_gonder(self, saat=None, dakika=None):
        try:
            saat = int(self.saat_girdi.get()) if saat is None else saat
            dakika = int(self.dakika_girdi.get()) if dakika is None else dakika
        except ValueError:
            messagebox.showwarning("Saat", "Saat ve dakika sayı olmalı.")
            return
        if not (0 <= saat < 24 and 0 <= dakika < 60):
            messagebox.showwarning("Saat", "Saat 0-23, dakika 0-59 olmalı.")
            return
        self.gonder(KMT_SAAT, saat, f"saat {saat:02d}")
        self.gonder(KMT_DAKIKA, dakika, f"dakika {dakika:02d}")

    def _pc_saati_gonder(self):
        simdi = datetime.datetime.now()
        self._saat_gonder(simdi.hour, simdi.minute)

    # ================= Güncelleme =================
    def _guncelle(self):
        if self.baglanti:
            while not self.baglanti.kuyruk.empty():
                self._paket_isle(self.baglanti.kuyruk.get())
            if not self.baglanti.acik:
                self._baglantiyi_kapat(f"Bağlantı koptu: {self.baglanti.hata}")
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
            self._mod_dugmelerini_boya()
            self._kontrolleri_ayarla()
            return
        if t.alarm and not onceki.alarm:
            self.olay("ALARM: " + ", ".join(alarm_sebepleri(t)), "alarm")
        elif t.alarm and alarm_sebepleri(t) != alarm_sebepleri(onceki):
            self.olay("Alarm sebebi: " + ", ".join(alarm_sebepleri(t)), "alarm")
        elif onceki.alarm and not t.alarm:
            self.olay("Alarm sona erdi", "iyi")
        if t.otomatik != onceki.otomatik:
            self.olay("PIC modu: " + ("OTOMATİK" if t.otomatik else "MANUEL"), "bilgi")
            self.mod_secim.set(int(t.otomatik))
            self._mod_dugmelerini_boya()
            self._kontrolleri_ayarla()
        if t.rtc_hata and not onceki.rtc_hata:
            self.olay("RTC okunamıyor (DS1307 bağlantısını kontrol et)", "alarm")

    def _ekrani_guncelle(self):
        t = self.son
        veri_var = t is not None and time.monotonic() - self.son_zaman < VERI_ZAMAN_ASIMI
        if self.baglanti and t is not None and not veri_var:
            self.baglanti_etiket.config(text=f"●  {self.baglanti.port_adi}: veri gelmiyor",
                                        fg="#ff8a80")
        elif self.baglanti:
            self.baglanti_etiket.config(text=f"●  {self.baglanti.port_adi}", fg="#69f0ae")
        else:
            self.baglanti_etiket.config(text="●  Bağlı değil", fg="#9aa7b4")
        if self.baglanti:
            a = self.baglanti.ayristirici
            self.istatistik_etiket.config(text=f"Paket {a.gecerli}  ·  Hatalı {a.atilan}")

        if not veri_var:
            self._alarm_seridi("VERİ YOK", "Bir porta bağlanın" if not self.baglanti
                               else "PIC'ten paket gelmiyor", GRI)
            return
        if t.alarm:
            yanip = int(time.monotonic() * 2) % 2 == 0
            self._alarm_seridi("⚠  ALARM", ", ".join(alarm_sebepleri(t)) or "alarm",
                               KIRMIZI if yanip else "#e57373")
        else:
            self._alarm_seridi("✓  NORMAL", "Tüm değerler sınırlar içinde", YESIL)

        self.sicaklik_yazi.config(text=f"{t.sicaklik} °C", fg=sicaklik_rengi(t.sicaklik))
        kademe = ("kritik" if t.sicaklik >= 40 else "fan tam" if t.sicaklik >= 35 else
                  "fan orta" if t.sicaklik >= 30 else "fan düşük" if t.sicaklik >= 25 else
                  "serin, fan kapalı")
        self.sicaklik_alt.config(text=f"NTC  ·  {kademe}")
        self.saat_yazi.config(text=t.saat_metni, fg=KIRMIZI if t.rtc_hata else YAZI)
        self.mod_yazi.config(text=("RTC HATASI  ·  " if t.rtc_hata else "") +
                             ("OTOMATİK MOD" if t.otomatik else "MANUEL MOD"),
                             fg=KIRMIZI if t.rtc_hata else (MAVI if t.otomatik else TURUNCU))

        isik_yuzde = round((255 - t.ldr) * 100 / 255)
        for anahtar, yuzde, metin in (
                ("fan", t.fan_yuzde, f"%{t.fan_yuzde}  (PWM {t.pwm})"),
                ("yuk", t.guc_yuzde, f"%{t.guc_yuzde}"),
                ("isik", isik_yuzde, f"%{isik_yuzde}  ({'aydınlık' if t.kapak_acik else 'karanlık'})")):
            deger, cubuk = self.cubuklar[anahtar]
            deger.config(text=metin)
            cubuk["value"] = yuzde

        g = self.gostergeler
        g["kapi"].ayarla("AÇIK" if t.kapi_acik else "kapalı", KIRMIZI if t.kapi_acik else YESIL)
        g["kapak"].ayarla("AÇIK" if t.kapak_acik else "kapalı", KIRMIZI if t.kapak_acik else YESIL)
        g["acil"].ayarla("BASILI" if t.acil else "yok", KIRMIZI if t.acil else YESIL)
        g["role"].ayarla("AÇIK" if t.role else "kapalı", MAVI if t.role else GRI)
        g["buzzer"].ayarla("AÇIK" if t.buzzer else "kapalı", TURUNCU if t.buzzer else GRI)
        g["led"].ayarla("AÇIK" if t.alarm_led else "kapalı", KIRMIZI if t.alarm_led else GRI)

        # Çıkış kutuları her zaman PIC'in gerçek durumunu göstersin. Örnek: acil
        # durdurma manuel moddaki komutu ezerse kutu da bunu gösterir.
        for i, degisken in enumerate(self.cikis_secim):
            degisken.set(bool(t.cikislar >> i & 1))
        # Fan kaydırıcısı sadece otomatik modda takip etsin (manuelde kullanıcı
        # sürüklüyor olabilir).
        if t.otomatik:
            self.fan_secim.set(t.fan_yuzde)
            self.fan_yazi.config(text=f"%{t.fan_yuzde}")

    def _alarm_seridi(self, baslik, alt, renk):
        self.alarm_cerceve.config(bg=renk)
        self.alarm_serit.config(text=baslik, bg=renk)
        self.alarm_sebep.config(text=alt, bg=renk)

    def _grafigi_ciz(self):
        if self.grafik_zaman:
            son = self.grafik_zaman[-1]
            x = [z - son for z in self.grafik_zaman]
            self.cizgi_s.set_data(x, self.grafik_sicaklik)
            self.cizgi_f.set_data(x, self.grafik_fan)
            for eski in (self.dolgu_s, self.dolgu_f):
                if eski is not None:
                    eski.remove()
            self.dolgu_s = self.eksen_s.fill_between(x, self.grafik_sicaklik, 0,
                                                     color=KIRMIZI, alpha=0.08, lw=0)
            self.dolgu_f = self.eksen_f.fill_between(x, self.grafik_fan, 0, step="post",
                                                     color=MAVI, alpha=0.10, lw=0)
            alt, ust = min(self.grafik_sicaklik), max(self.grafik_sicaklik)
            self.eksen_s.set_ylim(min(alt, 20) - 3, max(ust, 42) + 3)
            self.tuval.draw_idle()
        self.kok.after(500, self._grafigi_ciz)

    def _kontrolleri_ayarla(self):
        bagli = self.baglanti is not None
        manuel = bagli and self.son is not None and not self.son.otomatik
        self.fan_kaydirici.state(["!disabled"] if manuel else ["disabled"])
        for kutu in self.cikis_kutular:
            kutu.state(["!disabled"] if manuel else ["disabled"])
        for dugme in (self.saat_dugme, self.pc_saat_dugme):
            dugme.config(state="normal" if bagli else "disabled")
        for d in self.mod_dugmeler.values():
            d.config(state="normal" if bagli else "disabled")

    # ================= Günlük ve kayıt =================
    def olay(self, mesaj, tur="bilgi"):
        zaman = datetime.datetime.now().strftime("%H:%M:%S")
        self.gunluk.insert("end", f"  {zaman}   {mesaj}")
        renk = {"alarm": KIRMIZI, "iyi": YESIL, "komut": MAVI}.get(tur, YAZI)
        self.gunluk.itemconfig("end", fg=renk)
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
            self.olay(f"Kayıt başladı: kayitlar/{ad}", "bilgi")
        elif self.kayit_dosyasi:
            self.kayit_dosyasi.close()
            self.kayit_dosyasi = self.kayit_yazici = None
            self.olay("Kayıt durduruldu", "bilgi")

    # ================= Simülatör paneli =================
    def _simulator_penceresi(self):
        """Kart yokken sensörleri elle değiştirmek için."""
        pic = self.baglanti.simulator
        p = self._kart(self.alt_cerceve, "Simülatör: sensörler", side="right", fill="y",
                       padx=(10, 0))
        self.sim_pencere = p
        izgara = tk.Frame(p, bg=KART)
        izgara.pack(fill="x", pady=(4, 0))

        def kaydirici(satir, ad, alt, ust, ilk, ayarla):
            tk.Label(izgara, text=ad, bg=KART, fg=SOLUK).grid(row=satir, column=0, sticky="w")
            deger = tk.IntVar(value=ilk)
            yazi = tk.Label(izgara, text=str(ilk), width=4, bg=KART, font=(YAZI_TIPI, 10, "bold"))
            yazi.grid(row=satir, column=2, padx=(6, 0))

            def degisti(_):
                ayarla(deger.get())
                yazi.config(text=str(deger.get()))
            ttk.Scale(izgara, from_=alt, to=ust, length=170, variable=deger,
                      command=degisti).grid(row=satir, column=1, padx=6, pady=1)

        kaydirici(0, "Sıcaklık (°C)", 0, 60, pic.sicaklik, lambda v: setattr(pic, "sicaklik", v))
        kaydirici(1, "Pot (yük)", 0, 255, pic.pot, lambda v: setattr(pic, "pot", v))
        kaydirici(2, "LDR (0=aydınlık)", 0, 255, pic.ldr, lambda v: setattr(pic, "ldr", v))
        kutular = tk.Frame(p, bg=KART)
        kutular.pack(anchor="w", pady=(4, 0))
        for ad, alan in (("Kapı (RB0)", "kapi"), ("Acil (RB1)", "acil"), ("RTC bağlı", "rtc_var")):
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
    try:                    # Windows ölçeklemesinde yazılar bulanık olmasın
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    kok = tk.Tk()
    Arayuz(kok)
    try:
        kok.state("zoomed")     # Windows: ekranı kaplasın
    except tk.TclError:
        pass
    kok.mainloop()


if __name__ == "__main__":
    main()
