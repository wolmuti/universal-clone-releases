#!/usr/bin/env python3
"""Universal Clone by wolmuti: interfaccia grafica. Vista standard (tutto in una schermata) e vista avanzata (console)."""
import json, os, signal, subprocess, sys, threading, time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango

import statistiche

QUI = os.path.dirname(os.path.realpath(__file__))
ARREDO = next(d for d in (os.path.join(QUI, "grafica"), os.path.join(QUI, "../grafica")) if os.path.isdir(d))
LEGALE = next(d for d in (os.path.join(QUI, "legal"), os.path.join(QUI, "../legal")) if os.path.isdir(d))
MOTORE = os.environ.get("UCLONE_MOTORE") or os.path.join(QUI, "uclone.py")
VERSIONE = open(next(f for f in (os.path.join(QUI, "VERSIONE"), os.path.join(QUI, "../VERSIONE")) if os.path.isfile(f))).read().strip()
LINGUA = "en" if "en" in sys.argv[1:] else "it"


def t(it, en):
    return it if LINGUA == "it" else en


TESTI = {   # voci del menu: standard, avanzata
    "disco": ("Clona", "Clone", "Disco su disco", "Disk to disk"),
    "partizioni": (None, None, "Partizioni", "Partitions"),
    "crea": ("Crea immagine", "Create image", "Crea immagine", "Create image"),
    "ripristina": ("Ripristina", "Restore", "Ripristina immagine", "Restore image"),
    "ripara": ("Ripara avvio", "Fix boot", "Ripara avvio", "Fix boot"),
    "salute": ("Salute dischi", "Disk health", "Salute SMART", "SMART health"),
}
ICONE = {
    "disco": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 14h18M7 17h.01M11 17h.01"/>',
    "nvme": '<rect x="2" y="8" width="20" height="8" rx="1.5"/><path d="M6 11h3v2H6zM12 11h4v2h-4zM19 16v2M5 16v2"/>',
    "raid": '<rect x="4" y="3" width="16" height="5" rx="1.5"/><rect x="4" y="9.5" width="16" height="5" rx="1.5"/><rect x="4" y="16" width="16" height="5" rx="1.5"/>',
    "usb": '<rect x="7" y="9" width="10" height="12" rx="2"/><path d="M9 9V3h6v6M11 6h.01M13 6h.01"/>',
    "rete": '<rect x="9" y="3" width="6" height="5" rx="1"/><rect x="3" y="16" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M12 8v4M6 16v-4h12v4"/>',
    "file": '<path d="M6 3h8l5 5v13H6zM14 3v5h5"/>',
    "freccia": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "fatto": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "avviso": '<path d="M12 3.5L2.5 20h19L12 3.5zM12 10v4.5M12 17.5h.01"/>',
    "sole": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>',
    "luna": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z"/>',
    "spegni": '<path d="M12 3v8M6.5 7a8 8 0 1 0 11 0"/>',
    "aggiorna": '<path d="M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6"/>',
}
COLORI_FS = {"ntfs": "#2B95E5", "ext4": "#1C74BD", "ext3": "#1C74BD", "ext2": "#1C74BD", "xfs": "#155C96", "btrfs": "#155C96",
             "apfs": "#6C5BC8", "hfsplus": "#6C5BC8", "exfat": "#1596A8", "LVM2_member": "#3E5C8A", "crypto_LUKS": "#9A5B12", "BitLocker": "#9A5B12", "swap": "#B7C0CF"}
NOMI_FS = {"vfat": "FAT32", "ntfs": "NTFS", "exfat": "exFAT", "hfsplus": "HFS+", "apfs": "APFS", "LVM2_member": "LVM", "crypto_LUKS": "LUKS", "f2fs": "F2FS"}


def nome_fs(fs):
    return NOMI_FS.get(fs, fs or t("non formattata", "not formatted"))


def grande(b):
    if b is None:
        return ""
    for u in ("B", "kB", "MB", "GB", "TB"):
        if b < 999.5 or u == "TB":
            s = f"{b:.0f}" if b >= 100 or u == "B" or abs(b - round(b)) < 0.05 else f"{b:.1f}"
            return (s.replace(".", ",") if LINGUA == "it" else s) + " " + u
        b /= 1000


def bus(d):
    return {"nvme": "NVMe", "virtio": "virtio"}.get(d["bus"], (d["bus"] or "").upper())


def su(a, b):
    """«260 di 412 GB»: l'unità si scrive una volta sola quando è la stessa."""
    x, y = grande(a), grande(b)
    if x.split()[1] == y.split()[1]:
        x = x.split()[0]
    return t(f"{x} di {y}", f"{x} of {y}")


def durata(s):
    if s is None:
        return "..."
    m = round(s / 60)
    if m < 1:
        return t("meno di 1 min", "under 1 min")
    return t(f"circa {m} min", f"about {m} min") if m < 90 else t(f"circa {m // 60} h {m % 60} min", f"about {m // 60} h {m % 60} min")


# ---------------------------------------------------------------- mattoni

def classi(w, *c):
    for x in " ".join(c).split():
        w.get_style_context().add_class(x)
    return w


def testo(s, c="", x=0.0, avvolgi=True, larga=None):
    w = classi(Gtk.Label(label=s, xalign=x), c)
    if avvolgi:
        w.set_line_wrap(True)
        w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    else:
        w.set_ellipsize(Pango.EllipsizeMode.END)
    if larga:
        w.set_max_width_chars(larga)
    return w


def pila(*figli, spazio=8, c="", verso="v"):
    b = classi(Gtk.Box(orientation=Gtk.Orientation.VERTICAL if verso == "v" else Gtk.Orientation.HORIZONTAL, spacing=spazio), c)
    for f in figli:
        if f is None:
            continue
        if f == "molla":
            b.pack_start(Gtk.Box(), True, True, 0)
        elif isinstance(f, tuple):
            b.pack_start(f[0], True, True, 0)
        else:
            b.pack_start(f, False, False, 0)
    return b


def fila(*figli, spazio=8, c=""):
    return pila(*figli, spazio=spazio, c=c, verso="o")


def icona(nome, colore, lato=22):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{lato}" height="{lato}" viewBox="0 0 24 24" fill="none" '
           f'stroke="{colore}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{ICONE[nome]}</svg>')
    f = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg.encode()))
    i = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_stream(f, None))
    i.set_valign(Gtk.Align.CENTER)
    return i


def bottone(scritta, fai, c="", nome=None, figlio=None, aiuto=None):
    b = classi(Gtk.Button(), c)
    b.add(figlio or Gtk.Label(label=scritta))
    b.connect("clicked", lambda *_: fai())
    b.set_name(nome or "b-" + scritta)
    if aiuto or figlio:
        b.set_tooltip_text(aiuto or scritta)
        b.get_accessible().set_name(aiuto or scritta)
    return b


def scorri(w, nome, orizzontale=False):
    s = Gtk.ScrolledWindow()
    s.set_policy(Gtk.PolicyType.AUTOMATIC if orizzontale else Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    s.set_name(nome)
    s.add(w)
    return s


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


class App(Gtk.Window):
    def __init__(self):
        super().__init__(title="Universal Clone")
        self.tema, self.vista, self.op = "chiaro", "std", "disco"
        self.dischi, self.luoghi, self.dett = None, None, {}
        self.orig = self.dest = self.luogo = self.file = None   # disco, disco o partizione, luogo, immagine
        self.escluse = set()
        self.errori, self.modo = "ignora", "usato"
        self.opz = {"avviabile": True, "adatta": True, "verifica": True, "nuovi_id": False, "spegni": False}
        self.accettato, self.corsa, self.nota = False, None, None
        self.rete, self.statistiche = {}, True
        self.disegno = False
        self.css, self.stile = Gtk.CssProvider(), Gtk.CssProvider()
        sc = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(sc, self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.sopra = Gtk.Overlay()
        self.corpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sopra.add(self.corpo)
        self.add(self.sopra)
        self.dialogo = None
        self.connect("delete-event", lambda *_: True)
        self.connect("key-press-event", self.tasto)
        self.stretta = False
        self.connect("size-allocate", self.misura)
        self.applica_tema()
        self.ridisegna()

    def misura(self, _, a):
        """Sotto i 1150 punti (schermi 1024x768) il menu laterale mostra solo le icone e gli spazi si riducono."""
        if (a.width < 1150) != self.stretta:
            self.stretta = a.width < 1150
            contesto = self.get_style_context()
            (contesto.add_class if self.stretta else contesto.remove_class)("stretta")
            GLib.idle_add(lambda: self.ridisegna() and False)

    # ------------------------------------------------------------ stato e motore

    def colore(self, nome):
        return self.tinte[nome]

    def applica_tema(self):
        d = open(os.path.join(ARREDO, self.tema + ".css")).read()
        self.tinte = {r.split()[1]: r.split()[2].rstrip(";") for r in d.splitlines()}
        self.css.load_from_data((d + open(os.path.join(ARREDO, "stile.css")).read()).encode())
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", self.tema == "scuro")

    def motore(self, args, arriva, fine=None, ingresso=None, ambiente=None):
        """Lancia il motore e passa ogni riga alla funzione `arriva`, nel filo dell'interfaccia."""
        p = subprocess.Popen([sys.executable, MOTORE, "--lingua", LINGUA, *args], stdout=subprocess.PIPE, text=True, start_new_session=True,
                             stdin=subprocess.PIPE if ingresso is not None else subprocess.DEVNULL, env={**os.environ, **(ambiente or {})})

        def leggi():
            if ingresso is not None:
                p.stdin.write(ingresso)
                p.stdin.close()
            for r in p.stdout:
                try:
                    GLib.idle_add(arriva, json.loads(r))
                except ValueError:
                    pass
            p.wait()
            if fine:
                GLib.idle_add(fine, p.returncode)
        threading.Thread(target=leggi, daemon=True).start()
        return p

    def cerca_dischi(self):
        self.dischi, self.dett, self.luoghi = None, {}, None
        self.orig = self.dest = self.luogo = self.file = None
        self.escluse = set()

        def arriva(r):
            if r["tipo"] == "dischi":
                self.dischi = r["dischi"]
                for d in self.dischi:
                    if not d["avvio"] and not d["in_uso"]:
                        self.motore(["dettagli", d["dev"]], dettaglio)
            elif r["tipo"] == "errore":
                self.dischi, self.nota = [], r["testo"]
            self.ridisegna()

        def dettaglio(r):
            if r["tipo"] == "dettaglio":
                self.dett[r["dev"]] = r
                self.ridisegna()
        self.motore(["dischi"], arriva)
        if self.op in ("crea", "ripristina"):
            self.cerca_luoghi()

    def cerca_luoghi(self, rete=None):
        if not rete:
            self.luoghi = None

        def arriva(r):
            if r["tipo"] == "luoghi":
                if rete:
                    self.luoghi = [l for l in self.luoghi or [] if l["dev"] != rete] + r["luoghi"]
                    self.luogo = r["luoghi"][0] if r["luoghi"] and self.op == "crea" else self.luogo
                else:
                    self.luoghi = r["luoghi"] + [l for l in self.luoghi or [] if l["fs"] == "cifs"]
            elif r["tipo"] == "errore":
                self.nota = r["testo"]
                self.luoghi = self.luoghi or []
            self.ridisegna()
        self.motore(["luoghi"] + ([rete] if rete else []), arriva, ambiente=self.rete)

    def vai(self, op):
        self.op, self.nota = op, None
        self.orig = self.dest = self.luogo = self.file = None
        self.escluse = set()
        if op in ("crea", "ripristina") and self.luoghi is None:
            self.cerca_luoghi()
        self.ridisegna()

    # ------------------------------------------------------------ cosa si può scegliere

    def descrivi(self, d):
        if d.get("file"):
            return d["file"]
        return d.get("modello") or (d["raid"].upper().replace("RAID", "RAID ") + f" ({d['dev'][5:]})" if d.get("raid") else d["dev"])

    def nome_unico(self, d):
        """Due dischi dello stesso modello si distinguono dal nome che ha dato loro il sistema."""
        s = self.descrivi(d)
        return s + f" ({d['dev'].replace('/dev/', '')})" if d.get("modello") and sum(x["modello"] == d["modello"] for x in self.dischi or []) > 1 else s

    def sotto(self, d):
        """Seconda riga di un disco: grandezza, collegamento, contenuto."""
        s = [grande(d["byte"]), bus(d)]
        if d["membri"]:
            s.append(t(f"su {len(d['membri'])} disco", f"on {len(d['membri'])} disk") if len(d["membri"]) == 1 else ", ".join(m.replace("/dev/", "") for m in d["membri"]))
        sistemi = [self.dett[p["dev"]]["sistema"] for p in d["partizioni"] if self.dett.get(p["dev"], {}).get("sistema")]
        s += sistemi[:2] or [", ".join(dict.fromkeys(nome_fs(p["fs"]) for p in d["partizioni"] if p["fs"])) or (nome_fs(d["fs"]) if d["fs"] else t("vuoto", "empty"))]
        return ", ".join(x for x in s if x)

    def origini(self):
        if self.op == "ripristina":
            return [{**i, "luogo": l, "dev": l["dev"] + "/" + i["file"]} for l in self.luoghi or [] for i in l["immagini"]]
        if self.op == "partizioni":
            return self.partizioni()
        return [d for d in self.dischi or [] if not d["avvio"]]

    def partizioni(self):
        return [{**p, "modello": p["nome"] or p["dev"].replace("/dev/", ""), "disco": d, "raid": None, "bus": None, "membri": [], "partizioni": [],
                 "settori_danneggiati": None, "smart_buono": None, "in_uso": d["in_uso"]}
                for d in self.dischi or [] if not d["avvio"] for p in d["partizioni"]]

    def destinazioni(self):
        if self.op == "crea":
            return [l for l in self.luoghi or [] if not (self.orig and l["dev"].startswith(self.orig["dev"]))]
        if self.op == "partizioni":
            return [p for p in self.partizioni() if not self.orig or p["dev"] != self.orig["dev"]]
        o = self.orig or {}
        return [d for d in self.dischi or [] if not d["avvio"] and d["dev"] != o.get("dev") and d["dev"] not in o.get("membri", [])
                and not (self.op == "ripristina" and o and o["luogo"]["dev"].startswith(d["dev"]))]

    def scegli_o(self, d):
        self.orig, self.escluse, self.nota = d, set(), None
        if self.dest and self.dest["dev"] not in [x["dev"] for x in self.destinazioni()]:
            self.dest = None
        self.ridisegna()

    def scegli_d(self, d):
        self.dest, self.nota = d, None
        self.ridisegna()

    def da_copiare(self):
        if not self.orig:
            return None
        if self.op == "ripristina":
            return self.orig["occupa"]
        if self.modo == "settori" or not self.orig.get("partizioni"):
            return self.dett.get(self.orig["dev"], {}).get("usati") if self.modo == "usato" and self.op == "partizioni" else self.orig["byte"]
        return sum(self.dett.get(p["dev"], {}).get("usati") or p["byte"] for p in self.orig["partizioni"] if p["dev"] not in self.escluse)

    def ostacolo(self):
        """Perché non si può ancora partire, oppure None."""
        if not self.orig:
            return t("Scegli che cosa copiare.", "Choose what to copy.")
        if not self.dest:
            return t("Scegli dove copiare.", "Choose where to copy.")
        if self.orig.get("in_uso") or self.dest.get("in_uso"):
            return t("Uno dei dischi è in uso.", "One of the disks is in use.")
        if self.op == "disco" and self.orig["partizioni"] and len(self.escluse) == len(self.orig["partizioni"]):
            return t("Scegli almeno una partizione.", "Choose at least one partition.")
        if self.op == "crea" and self.dest["liberi"] < (self.da_copiare() or 0) * 1.02:
            return t("Lì non c'è abbastanza spazio libero.", "There is not enough free space there.")
        if self.op == "crea" and self.dest["fs"] == "vfat" and (self.da_copiare() or 0) > 4e9:
            return t("FAT32 non accetta file oltre 4 GB: usa un disco exFAT o NTFS.", "FAT32 does not accept files over 4 GB: use an exFAT or NTFS disk.")
        if self.op == "partizioni" and self.dest["byte"] < self.orig["byte"]:
            return t("La partizione di destinazione è più piccola.", "The destination partition is smaller.")
        if self.op in ("disco", "ripristina") and self.dest["byte"] < self.orig["byte"]:
            if self.modo == "settori":
                return t("Settore per settore serve un disco grande almeno uguale.", "Sector by sector needs a disk at least as large.")
            if not self.opz["adatta"]:
                return t("Il disco è più piccolo: attiva «Adatta le partizioni».", "The disk is smaller: turn on \"Fit partitions\".")
            if self.op == "disco" and self.dest["byte"] < (self.da_copiare() or 0):
                return t("I dati non entrano in quel disco.", "The data does not fit on that disk.")
        return None

    # ------------------------------------------------------------ disegno

    def tasto(self, _, e):
        if e.keyval == Gdk.KEY_Escape and self.dialogo and self.accettato:
            self.chiudi()
            return True

    def ridisegna(self):
        """Rifà la pagina dallo stato, conservando il controllo attivo e gli scorrimenti."""
        attivo = self.get_focus().get_name() if self.get_focus() else None
        posizioni = {}

        def visita(w, f):
            f(w)
            if isinstance(w, Gtk.Container):
                w.forall(visita, f)
        visita(self.corpo, lambda w: isinstance(w, Gtk.ScrolledWindow) and posizioni.__setitem__(w.get_name(), w.get_vadjustment().get_value()))
        self.disegno = True
        for f in self.corpo.get_children():
            f.destroy()
        self.vivi = {}
        self.corpo.pack_start(self.testata(), False, False, 0)
        if not self.accettato:
            p = self.pagina_condizioni()
        elif self.corsa:
            p = self.pagina_corsa()
        elif self.vista == "av":
            p = self.pagina_avanzata()
        else:
            p = self.pagina_standard()
        self.corpo.pack_start(p, True, True, 0)
        self.corpo.show_all()
        self.disegno = False
        if self.corsa:
            self.aggiorna_corsa()

        def ripristina(w):
            if isinstance(w, Gtk.ScrolledWindow) and w.get_name() in posizioni:
                y = posizioni[w.get_name()]
                GLib.idle_add(lambda a=w.get_vadjustment(): a.set_value(y) and False)
            if attivo and not self.dialogo and w.get_name() == attivo and w.get_can_focus():
                w.grab_focus()
        visita(self.corpo, ripristina)

    def testata(self):
        logo = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(os.path.join(ARREDO, "logo.png"), 36, 36, True))
        voci = None
        if self.vista == "std" and self.accettato and not self.corsa:
            voci = fila(*[bottone(t(*v[:2]), lambda o=o: self.vai(o), "voce" + (" attiva" if self.op == o else "")) for o, v in TESTI.items() if v[0]], spazio=2)
        vista = bottone(t("Avanzata", "Advanced") if self.vista == "std" else "Standard", self.cambia_vista, nome="vista",
                        aiuto=t("Mostra tutti i dettagli e le opzioni", "Show all details and options") if self.vista == "std" else t("Torna alla schermata semplice", "Back to the simple screen"))
        tema = bottone("", self.cambia_tema, nome="tema", figlio=icona("luna" if self.tema == "chiaro" else "sole", self.colore("testo"), 20),
                       aiuto=t("Tema scuro", "Dark theme") if self.tema == "chiaro" else t("Tema chiaro", "Light theme"))
        lingue = fila(*[bottone(l.upper(), lambda l=l: self.cambia_lingua(l), "lingua" + (" attiva" if LINGUA == l else ""), nome="l-" + l) for l in ("it", "en")], spazio=0)
        spegni = bottone("", self.chiedi_spegni, nome="spegni", figlio=icona("spegni", self.colore("testo"), 20), aiuto=t("Spegni o riavvia", "Shut down or restart"))
        for w in (vista, tema, lingue, spegni):
            w.set_valign(Gtk.Align.CENTER)
        b = testo("BETA", "beta")
        b.set_valign(Gtk.Align.CENTER)
        return fila(logo, classi(Gtk.Label(label="Universal Clone"), "nome"), b, "molla", voci, vista if self.accettato else None, tema, lingue, spegni, spazio=6 if self.stretta else 10, c="testata")

    def cambia_vista(self):
        self.vista = "av" if self.vista == "std" else "std"
        if self.vista == "std" and not TESTI[self.op][0]:
            self.vai("disco")
        self.ridisegna()

    def cambia_tema(self):
        self.tema = "scuro" if self.tema == "chiaro" else "chiaro"
        self.applica_tema()
        self.ridisegna()

    def cambia_lingua(self, l):
        global LINGUA
        LINGUA = l
        if not os.environ.get("UCLONE_MOTORE"):
            subprocess.run(["setxkbmap", "it" if l == "it" else "us"], stderr=subprocess.DEVNULL)
        self.ridisegna()

    def pagina_condizioni(self):
        v = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=14, right_margin=14, top_margin=12, bottom_margin=12)
        v.get_buffer().set_text(open(os.path.join(LEGALE, t("CONDIZIONI-IT.txt", "CONDITIONS-EN.txt")), encoding="utf-8").read())
        si = Gtk.CheckButton(label=t("Ho letto e accetto le condizioni, comprese le clausole del punto 13", "I have read and accept the terms, including the clauses in section 13"))
        si.set_name("accetto")

        def entra():
            self.accettato = True
            if stat.get_active():
                statistiche.invia(VERSIONE, LINGUA)
            self.cerca_dischi()
            self.ridisegna()
        ok = bottone(t("Continua", "Continue"), entra, "primo", nome="continua")
        ok.set_sensitive(False)
        si.connect("toggled", lambda w: ok.set_sensitive(w.get_active()))
        stat = Gtk.CheckButton(label=t("Invia una statistica anonima a wolmuti.com, se c'è la rete via cavo (punto 8)", "Send an anonymous statistic to wolmuti.com, if there is a wired network (section 8)"))
        stat.set_active(self.statistiche)
        stat.set_name("statistiche")
        stat.connect("toggled", lambda w: setattr(self, "statistiche", w.get_active()))
        p = pila(testo(t("Prima di cominciare", "Before you start"), "grande"),
                 testo(t("Versione di prova gratuita, senza garanzie: può contenere errori. Prima di clonare fai una copia dei dati importanti.",
                         "Free test version, without warranty: it may contain errors. Back up important data before cloning.")),
                 (scorri(v, "condizioni"),), fila(pila(si, stat, spazio=8), "molla", ok), spazio=14)
        p.set_border_width(26)
        return p

    def avviso_in_riga(self):
        if not self.nota:
            return None
        return fila(icona("avviso", self.colore("pericolo"), 20), testo(self.nota, "pericolo"), "molla", bottone(t("Ho capito", "Got it"), self.togli_nota))

    def togli_nota(self):
        self.nota = None
        self.ridisegna()

    def icona_di(self, d):
        if "immagini" in d:
            return "rete" if d["fs"] == "cifs" else "usb"
        return "file" if "luogo" in d else "raid" if d["raid"] else {"nvme": "nvme", "usb": "usb"}.get(d["bus"], "disco")

    def segno_guasto(self, d, corto=False):
        n = d.get("settori_danneggiati")
        if d.get("smart_buono") is False:
            s = t("disco in guasto", "disk failing")
        elif n:
            s = t(f"{n} settori danneggiati", f"{n} bad sectors") if n > 1 else t("1 settore danneggiato", "1 bad sector")
        else:
            return None
        if corto:
            s = t("in guasto", "failing") if d["smart_buono"] is False else t(f"{n} settori", f"{n} sectors")
        w = fila(icona("avviso", self.colore("giallo_testo"), 15), Gtk.Label(label=s), spazio=5, c="guasto")
        w.set_valign(Gtk.Align.CENTER)
        return w

    def riga_disco(self, d, scelto, gruppo, fai):
        r = Gtk.RadioButton.new_from_widget(gruppo)
        classi(r, "riga", "scelta" if scelto else "")
        if "immagini" in d:
            nome = d["nome"] or d["dev"].replace("/dev/", "")
            sotto = t(f"{grande(d['liberi'])} liberi", f"{grande(d['liberi'])} free") + f", {t('rete', 'network') if d['fs'] == 'cifs' else nome_fs(d['fs'])}"
        elif "luogo" in d:
            nome, sotto = d["file"], t(f"disco da {grande(d['byte'])}, file da {grande(d['occupa'])}", f"{grande(d['byte'])} disk, {grande(d['occupa'])} file")
        else:
            nome, sotto = self.nome_unico(d), self.sotto(d)
        r.add(fila(icona(self.icona_di(d), self.colore("collegamento"), 24), (pila(testo(nome, "forte", avvolgi=False), testo(sotto, "tenue piccolo", avvolgi=False), spazio=1),), self.segno_guasto(d), spazio=10))
        r.set_name("r-" + str(id(fai)) if False else ("o-" if fai == self.scegli_o else "d-") + d["dev"])
        r.set_active(scelto)
        r.connect("toggled", lambda w: w.get_active() and not self.disegno and fai(d))
        r.get_accessible().set_name(f"{nome}, {sotto}")
        return r

    def elenco(self, voci, scelto, fai, attesa, vuoto):
        if attesa:
            g = Gtk.Spinner()
            g.start()
            return fila(g, testo(t("Cerco i dischi...", "Looking for disks..."), "tenue"))
        if not voci:
            return testo(vuoto, "tenue")
        # Un pulsante nascosto tiene il gruppo quando nulla è ancora scelto.
        nessuno = Gtk.RadioButton()
        nessuno.set_active(True)
        nessuno.set_no_show_all(True)
        b = pila(nessuno, spazio=8)
        for d in voci:
            b.pack_start(self.riga_disco(d, bool(scelto) and scelto["dev"] == d["dev"], nessuno, fai), False, False, 0)
        return b

    def barra_parti(self, parti, totale, alta=22):
        a = Gtk.DrawingArea()
        a.set_size_request(120, alta)
        linea, carta = rgb(self.colore("linea")), rgb(self.colore("fondo"))

        def disegna(w, c):
            larga = w.get_allocated_width()
            c.set_source_rgb(*carta)
            c.rectangle(0, 0, larga, alta)
            c.fill()
            pesi = [(max(b / max(totale, 1), 0.03), col, u) for b, col, u in parti]
            k = larga / max(sum(p for p, _, _ in pesi), 1)
            x = 0
            for p, col, usato in pesi:
                q = p * k
                r, g, b = rgb(col)
                if usato is not None:
                    c.set_source_rgba(r, g, b, 0.35)
                    c.rectangle(x, 0, max(q - 2, 1), alta)
                    c.fill()
                c.set_source_rgb(r, g, b)
                c.rectangle(x, 0, max((q - 2) * (usato if usato is not None else 1), 1), alta)
                c.fill()
                x += q
            c.set_source_rgb(*linea)
            c.set_line_width(1)
            c.rectangle(0.5, 0.5, larga - 1, alta - 1)
            c.stroke()
        a.connect("draw", disegna)
        return a

    def pezzi(self, d, byte=None):
        """Partizioni da disegnare: (byte, colore, parte usata)."""
        vive = [p for p in d["partizioni"] if p["dev"] not in self.escluse]
        extra = (byte - d["byte"]) if byte and self.opz["adatta"] and vive else 0
        grossa = max(vive, key=lambda p: p["byte"] if p["fs"] in ("ntfs", "ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs", "LVM2_member") else 0, default=None)
        out = []
        for p in vive if byte else d["partizioni"]:
            b = max(p["byte"] + (extra if p is grossa else 0), 1)
            u = self.dett.get(p["dev"], {}).get("usati")
            out.append((b, "#8A94A6" if p["efi"] else COLORI_FS.get(p["fs"], "#8A94A6"), min(u / b, 1) if u is not None else None))
        return out

    def righe_parti(self):
        b = pila(spazio=5)
        for p in self.orig["partizioni"]:
            u = self.dett.get(p["dev"], {}).get("usati")
            s = t("Avvio (EFI)", "Boot (EFI)") if p["efi"] else p["nome"] or t(f"Partizione {p['n']}", f"Partition {p['n']}")
            c = Gtk.CheckButton()
            c.set_name("p-" + p["dev"])
            c.add(fila((testo(f"{s}, {nome_fs(p['fs'])}", avvolgi=False),),
                       testo(su(u, p["byte"]) if u is not None else grande(p["byte"]), "tenue piccolo", avvolgi=False)))
            c.set_active(p["dev"] not in self.escluse)
            c.connect("toggled", lambda w, dev=p["dev"]: self.segna(dev, w.get_active()))
            c.set_sensitive(self.op == "disco")
            b.pack_start(c, False, False, 0)
        return b

    def segna(self, dev, si):
        if not self.disegno:
            (self.escluse.discard if si else self.escluse.add)(dev)
            self.ridisegna()

    def colonna_o(self):
        titoli = {"disco": t("Da questo disco", "From this disk"), "crea": t("Da questo disco", "From this disk"),
                  "ripristina": t("Da questa immagine", "From this image"), "partizioni": t("Da questa partizione", "From this partition")}
        attesa = self.luoghi is None if self.op == "ripristina" else self.dischi is None
        vuoto = t("Nessuna immagine trovata. Collega il disco USB che la contiene e premi Aggiorna, oppure apri una cartella di rete.",
                  "No image found. Plug in the USB disk that holds it and press Refresh, or open a network folder.") if self.op == "ripristina" else t("Nessun disco trovato.", "No disk found.")
        giu = None
        if self.orig and self.orig.get("partizioni"):
            giu = pila(self.barra_parti(self.pezzi(self.orig), self.orig["byte"]), self.righe_parti(), spazio=8)
        cima = fila((testo(titoli[self.op], "titolo"),), bottone(t("Aggiorna", "Refresh"), self.cerca_dischi, "voce", nome="aggiorna", figlio=icona("aggiorna", self.colore("tenue"), 18)))
        cima.set_size_request(-1, 38)
        return pila(cima, (scorri(self.elenco(self.origini(), self.orig, self.scegli_o, attesa, vuoto), "s-o"),), giu,
                    self.bottone_rete() if self.op == "ripristina" else None, spazio=10, c="carta")

    def colonna_d(self):
        titoli = {"disco": t("A questo disco", "To this disk"), "ripristina": t("A questo disco", "To this disk"),
                  "crea": t("Salva qui", "Save here"), "partizioni": t("A questa partizione", "To this partition")}
        attesa = self.luoghi is None if self.op == "crea" else self.dischi is None
        voci = self.destinazioni()
        vuoto = t("Collega un disco USB formattato NTFS, exFAT o ext4 e premi Aggiorna, oppure apri una cartella di rete.",
                  "Plug in a USB disk formatted as NTFS, exFAT or ext4 and press Refresh, or open a network folder.") if self.op == "crea" else \
            t("Collega un altro disco e premi Aggiorna.", "Plug in another disk and press Refresh.")
        giu = None
        if self.op == "crea":
            giu = self.bottone_rete()
        elif self.dest:
            barra = None
            if self.orig and self.orig.get("partizioni"):
                barra = pila(self.barra_parti(self.pezzi(self.orig, self.dest["byte"]), self.dest["byte"]),
                             testo(t("Come sarà dopo la copia.", "How it will look after the copy."), "tenue piccolo"), spazio=5)
            giu = pila(barra, self.cancella(), spazio=8)
        cima = fila((testo(titoli[self.op], "titolo"),))
        cima.set_size_request(-1, 38)
        return pila(cima, (scorri(self.elenco(voci, self.dest, self.scegli_d, attesa, vuoto), "s-d"),), giu, spazio=10, c="carta")

    def cancella(self):
        n = self.nome_unico(self.dest)
        return fila(icona("avviso", self.colore("pericolo"), 19), (testo(larga=24 if self.vista == "av" else None, c="pericolo", s=t(f"Tutto ciò che c'è su {n} verrà cancellato.", f"Everything on {n} will be erased.")),))

    def bottone_rete(self):
        return bottone(t("Apri una cartella di rete", "Open a network folder"), self.chiedi_rete, nome="rete")

    def scelta(self, attr, valore, scritta, gruppo, sotto=None):
        r = Gtk.RadioButton.new_from_widget(gruppo)
        r.add(pila(testo(scritta, "forte" if sotto else ""), testo(sotto, "tenue piccolo") if sotto else None, spazio=1))
        r.set_name(attr + valore)
        r.set_active(getattr(self, attr) == valore)

        def cambia(w):
            if w.get_active() and not self.disegno:
                setattr(self, attr, valore)
                self.ridisegna()
        r.connect("toggled", cambia)
        return r

    def spunta(self, chiave, scritta):
        c = Gtk.CheckButton(label=scritta)
        c.set_name("s-" + chiave)
        c.set_active(self.opz[chiave])

        def cambia(w):
            if not self.disegno:
                self.opz[chiave] = w.get_active()
                self.ridisegna()
        c.connect("toggled", cambia)
        return c

    def usato(self):
        c = Gtk.CheckButton(label=t("Solo spazio usato", "Used space only"))
        c.set_name("s-usato")
        c.set_active(self.modo == "usato")

        def cambia(w):
            if not self.disegno:
                self.modo = "usato" if w.get_active() else "settori"
                self.ridisegna()
        c.connect("toggled", cambia)
        return c

    def via(self):
        perche = self.ostacolo()
        b = bottone({"crea": t("Crea l'immagine", "Create the image"), "ripristina": t("Ripristina", "Restore")}.get(self.op, t("Avvia la copia", "Start copying")), self.chiedi_conferma, "primo via", nome="via")
        b.set_sensitive(not perche)
        q = self.da_copiare()
        s = perche or (t(f"{grande(q)} da copiare", f"{grande(q)} to copy") if q else "")
        return b, testo(s, "tenue piccolo", 0.5, larga=28)

    def pagina_standard(self):
        if self.op in ("ripara", "salute"):
            p = self.pagina_ripara() if self.op == "ripara" else self.pagina_salute()
            p.set_border_width(18)
            return p
        frecce = fila(icona("freccia", self.colore("collegamento"), 34))
        frecce.set_valign(Gtk.Align.CENTER)
        colonne = Gtk.Box(spacing=12)
        a, b = self.colonna_o(), self.colonna_d()
        gruppo = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        gruppo.add_widget(a)
        gruppo.add_widget(b)
        colonne.pack_start(a, True, True, 0)
        colonne.pack_start(frecce, False, False, 0)
        colonne.pack_start(b, True, True, 0)
        # Al centro della vista standard restano solo le due scelte utili; "riprova" sta nella vista avanzata.
        g = Gtk.RadioButton()
        g.set_no_show_all(True)
        if self.errori == "riprova":
            seconda = self.scelta("errori", "riprova", t("Riprova, poi continua", "Retry, then continue"), g, t("3 tentativi", "3 attempts"))
        else:
            seconda = self.scelta("errori", "fermati", t("Fermati", "Stop"), g, t("Al primo errore", "At the first error"))
        settori = pila(testo(t("Settori danneggiati", "Bad sectors"), "forte"),
                       fila(self.scelta("errori", "ignora", t("Ignora e continua", "Ignore and continue"), g, t("Elenca i file colpiti", "Lists affected files")), seconda, spazio=18), spazio=6)
        griglia = Gtk.Grid(column_spacing=18, row_spacing=8, valign=Gtk.Align.CENTER)
        opz = [self.usato(), self.spunta("verifica", t("Controlla alla fine", "Check at the end"))]
        if self.op != "crea":
            opz = [self.spunta("avviabile", t("Rendi avviabile", "Make bootable")), self.spunta("adatta", t("Adatta le partizioni", "Fit partitions"))] + opz
        for i, w in enumerate(opz):
            griglia.attach(w, i % 2, i // 2, 1, 1)
        v, s = self.via()
        via = pila(v, s, spazio=5)
        via.set_valign(Gtk.Align.CENTER)
        p = pila(self.avviso_in_riga(), (colonne,), fila(settori, "molla", griglia, "molla", via, spazio=12, c="carta"), spazio=12)
        p.set_border_width(16)
        return p

    def pagina_ripara(self):
        b = pila(testo(t("Ripara l'avvio di un disco", "Fix the boot of a disk"), "grande"),
                 testo(t("Serve quando un disco clonato non parte. Sistema l'avvio UEFI, attiva in Windows i driver SATA e NVMe e corregge i nomi dei dischi in Linux. I tuoi file non cambiano.",
                         "Use it when a cloned disk does not start. It fixes UEFI boot, turns on the SATA and NVMe drivers in Windows and corrects disk names in Linux. Your files do not change.")),
                 self.avviso_in_riga(),
                 (scorri(self.elenco([d for d in self.dischi or [] if not d["avvio"] and d["partizioni"]], self.dest, self.scegli_d, self.dischi is None, t("Nessun disco trovato.", "No disk found.")), "s-r"),), spazio=12)

        def ripara():
            esito = []

            def arriva(r):
                if r["tipo"] == "avvio":
                    esito.append(t("Avvio sistemato per: ", "Boot fixed for: ") + ", ".join(r["trovati"]) + "." if r["trovati"] else t("Su questo disco non ho trovato un sistema da sistemare.", "No system to fix was found on this disk."))
                elif "testo" in r:
                    esito.append(r["testo"])

            def fine(_):
                self.mostra(t("Ripara avvio", "Fix boot"), [testo("\n".join(esito))], [(t("Chiudi", "Close"), self.chiudi, "primo")])
            self.motore(["ripara", self.dest["dev"]], arriva, fine)
        v = bottone(t("Ripara l'avvio", "Fix the boot"), ripara, "primo", nome="via")
        v.set_sensitive(bool(self.dest))
        b.pack_start(fila("molla", v), False, False, 0)
        return b

    def pagina_salute(self):
        righe = pila(spazio=10)
        for d in self.dischi or []:
            s = d["smart"]
            if not s and d["raid"]:
                continue
            male = d["smart_buono"] is False or d["settori_danneggiati"]
            stato = t("Da sostituire presto", "Replace soon") if male else t("Buono", "Good") if d["smart_buono"] else t("Il disco non lo dichiara", "Not reported by the disk")
            dati = [(t("Settori danneggiati", "Bad sectors"), s.get("settori")), (t("Ore di lavoro", "Hours in use"), s.get("ore")),
                    (t("Temperatura", "Temperature"), f"{s['gradi']} °C" if s.get("gradi") else None), (t("Usura", "Wear"), f"{s['usura']}%" if s.get("usura") is not None else None)]
            righe.pack_start(fila(icona(self.icona_di(d), self.colore("collegamento"), 28),
                                  (pila(testo(self.descrivi(d), "forte"), testo(self.sotto(d), "tenue piccolo"), spazio=1),),
                                  *[pila(testo(a, "tenue piccolo"), testo(str(v), "forte"), spazio=1) for a, v in dati if v is not None],
                                  testo(stato, "pericolo" if male else "forte"), spazio=22, c="carta"), False, False, 0)
        return pila(testo(t("Salute dei dischi", "Disk health"), "grande"),
                    testo(t("Sono i dati SMART che ogni disco dichiara di sé. Se ci sono settori danneggiati, copia subito i dati.", "This is the SMART data each disk reports about itself. If there are bad sectors, copy the data right away.")),
                    (scorri(righe, "s-s"),), spazio=12)

    # ------------------------------------------------------------ vista avanzata

    def lato(self):
        icone = {"disco": "disco", "partizioni": "raid", "crea": "file", "ripristina": "usb", "ripara": "fatto", "salute": "avviso"}
        b = pila(spazio=4, c="lato")
        for o, v in TESTI.items():
            att = o == self.op
            s = t(*v[2:])
            w = bottone(s, lambda o=o: self.vai(o), "voce" + (" attiva" if att else ""), figlio=fila(icona(icone[o], self.colore("collegamento" if att else "tenue"), 19), None if self.stretta else testo(s, avvolgi=False), spazio=10))
            w.set_sensitive(not self.corsa)
            b.pack_start(w, False, False, 0)
        if not self.stretta:
            b.pack_end(testo(t("Prova gratuita, senza garanzie", "Free trial, no warranty") + f"\nsupport@wolmuti.com\n{VERSIONE}", "tenue piccolo"), False, False, 0)
            b.set_size_request(196, -1)
        return b

    def tabella(self):
        g = classi(Gtk.Grid(), "tabella")
        capi = [t("Dispositivo", "Device"), t("Tipo", "Type"), t("Formato", "Format"), t("Grandezza", "Size"), t("Usati", "Used"), "SMART", t("Da", "From"), t("A", "To")]
        for i, c in enumerate(capi):
            w = classi(Gtk.Label(label=c, xalign=0), "capo cella")
            w.set_hexpand(i == 0)
            g.attach(w, i, 0, 1, 1)
        go, gd = Gtk.RadioButton(), Gtk.RadioButton()
        for x in (go, gd):
            x.set_no_show_all(True)
        self.gruppi = (go, gd)
        y = 1
        origini, destinazioni = {d["dev"]: d for d in self.origini()}, {d["dev"]: d for d in self.destinazioni()}

        def riga(celle, disco, dev):
            nonlocal y
            for i, c in enumerate(celle):
                if i == 0 and not isinstance(c, Gtk.Widget):
                    c = testo(c, "forte", avvolgi=False)
                if i == 0:
                    c.set_width_chars(min(len(c.get_text()), 24))
                    c.set_tooltip_text(c.get_text().strip())
                w = c if isinstance(c, Gtk.Widget) else testo(c or "", "" if i == 0 else "tenue", avvolgi=False)
                if 0 < i < 5 and isinstance(w, Gtk.Label):
                    w.set_width_chars(min(len(c or ""), 10))
                w = fila((w,), c="cella" + (" disco" if disco else ""))
                g.attach(w, i, y, 1, 1)
            for i, (quali, scelto, fai, gr, pre) in enumerate(((origini, self.orig, self.scegli_o, go, "o-"), (destinazioni, self.dest, self.scegli_d, gd, "d-"))):
                b = fila(c="cella" + (" disco" if disco else ""))
                if dev in quali:
                    r = Gtk.RadioButton.new_from_widget(gr)
                    r.set_active(bool(scelto) and scelto["dev"] == dev)
                    r.set_name(pre + dev)
                    r.get_accessible().set_name((t("Origine ", "Source ") if i == 0 else t("Destinazione ", "Destination ")) + dev)
                    r.connect("toggled", lambda w, f=fai, d=quali[dev]: w.get_active() and not self.disegno and f(d))
                    b.pack_start(r, False, False, 0)
                g.attach(b, 6 + i, y, 1, 1)
            y += 1
        if self.op == "ripristina":
            for d in origini.values():
                riga([d["file"], t("immagine", "image"), "qcow2", grande(d["byte"]), grande(d["occupa"]), ""], True, d["dev"])
        for d in self.dischi or []:
            if d["avvio"]:
                continue
            salute = self.segno_guasto(d, True) or (t("Buono", "Good") if d["smart_buono"] else "")
            riga([testo(self.nome_unico(d), "forte", avvolgi=False), "RAID" if d["raid"] else bus(d), {"gpt": "GPT", "dos": "MBR"}.get(d["tabella"], d["tabella"] or (nome_fs(d["fs"]) if d["fs"] else t("vuoto", "empty"))), grande(d["byte"]), "", salute], True, d["dev"])
            for p in d["partizioni"]:
                x = self.dett.get(p["dev"], {})
                nome = testo("     " + p["dev"].replace("/dev/", "") + (f", {p['nome']}" if p["nome"] else ""), avvolgi=False)
                riga([nome, "EFI" if p["efi"] else x.get("sistema") or "", nome_fs(p["fs"]), grande(p["byte"]), grande(x.get("usati")), ""], False, p["dev"])
        if self.op == "crea":
            for l in self.luoghi or []:
                if l["fs"] == "cifs":
                    riga([l["dev"], t("rete", "network"), "SMB", grande(l["byte"]), grande(l["byte"] - l["liberi"]), ""], True, l["dev"])
        return g

    def pagina_avanzata(self):
        if self.op in ("ripara", "salute"):
            p = self.pagina_ripara() if self.op == "ripara" else self.pagina_salute()
            p.set_border_width(18)
            return fila(self.lato(), (p,), spazio=0)
        aspetta = self.dischi is None or (self.op in ("crea", "ripristina") and self.luoghi is None)
        centro = self.elenco([], None, None, True, "") if aspetta else self.tabella()
        mappe = None
        if self.orig and self.orig.get("partizioni") and self.op in ("disco", "crea"):
            o = self.pezzi(self.orig)
            mappe = pila(testo(t("Origine", "Source"), "tenue piccolo"), self.barra_parti(o, self.orig["byte"], 24), spazio=5)
            if self.op == "disco":
                mappe.pack_start(self.righe_parti(), False, False, 0)
                if self.dest:
                    mappe.pack_start(testo(t("Destinazione dopo la copia", "Destination after the copy"), "tenue piccolo"), False, False, 0)
                    mappe.pack_start(self.barra_parti(self.pezzi(self.orig, self.dest["byte"]), self.dest["byte"], 24), False, False, 0)
        cima = fila((testo(t(*TESTI[self.op][2:]), "titolo"),), self.bottone_rete() if self.op in ("crea", "ripristina") else None,
                    bottone(t("Aggiorna", "Refresh"), self.cerca_dischi, nome="aggiorna"))
        mezzo = pila(cima, self.avviso_in_riga(), (scorri(centro, "s-t", True),), mappe, spazio=12)
        mezzo.set_border_width(16)
        g1, g2 = Gtk.RadioButton(), Gtk.RadioButton()
        for g in (g1, g2):
            g.set_no_show_all(True)
        copia = [self.spunta("verifica", t("Controllo finale", "Final check")), self.spunta("spegni", t("Spegni al termine", "Shut down when done"))]
        if self.op in ("disco", "ripristina"):
            copia = [self.spunta("avviabile", t("Rendi avviabile (BIOS e UEFI)", "Make bootable (BIOS and UEFI)")), self.spunta("adatta", t("Adatta le partizioni", "Fit partitions")),
                     self.spunta("nuovi_id", t("Nuovi identificativi disco", "New disk identifiers"))] + copia
        elif self.op == "partizioni":
            copia = [self.spunta("adatta", t("Allarga il file system", "Grow the file system"))] + copia
        v, s = self.via()
        opzioni = pila(testo(t("Settori danneggiati", "Bad sectors"), "forte"),
                       self.scelta("errori", "ignora", t("Ignora e continua", "Ignore and continue"), g1),
                       self.scelta("errori", "riprova", t("Riprova 3 volte, poi continua", "Retry 3 times, then continue"), g1),
                       self.scelta("errori", "fermati", t("Fermati al primo errore", "Stop at the first error"), g1),
                       Gtk.Box(), testo(t("Lettura", "Reading"), "forte"),
                       self.scelta("modo", "usato", t("Solo spazio usato", "Used space only"), g2),
                       self.scelta("modo", "settori", t("Settore per settore", "Sector by sector"), g2),
                       Gtk.Box(), testo(t("Opzioni", "Options"), "forte"), *copia, spazio=7)
        pannello = pila((scorri(opzioni, "s-op"),), self.cancella() if self.dest and self.op != "crea" else None, v, s, spazio=9, c="pannello")
        pannello.set_size_request(250, -1)
        return fila(self.lato(), (mezzo,), pannello, spazio=0)

    # ------------------------------------------------------------ dialoghi

    def mostra(self, titolo, figli, bottoni):
        self.chiudi()
        velo = classi(Gtk.EventBox(), "velo")
        velo.connect("button-press-event", lambda *_: True)
        tasti = fila("molla", *[bottone(s, f, c) for s, f, c in bottoni], spazio=10)
        d = pila(testo(titolo, "titolo"), *figli, tasti, spazio=14, c="dialogo")
        d.set_halign(Gtk.Align.CENTER)
        d.set_valign(Gtk.Align.CENTER)
        d.set_size_request(520, -1)
        velo.add(d)
        self.dialogo = velo
        self.sopra.add_overlay(velo)
        self.corpo.set_sensitive(False)
        velo.show_all()
        tasti.get_children()[1].grab_focus()   # il primo tasto è sempre quello che non fa danni
        return d

    def chiudi(self):
        if self.dialogo:
            self.dialogo.destroy()
            self.dialogo = None
        self.corpo.set_sensitive(True)

    def chiedi_spegni(self):
        if self.corsa and self.corsa["stato"] in ("corre", "pausa"):
            self.mostra(t("La copia è ancora in corso", "The copy is still running"), [testo(t("Interrompila prima di spegnere.", "Stop it before shutting down."))], [(t("Chiudi", "Close"), self.chiudi, "")])
            return
        self.mostra(t("Spegnere il computer?", "Shut down the computer?"), [testo(t("Togli poi la chiavetta, così parte il disco.", "Then remove the USB stick, so the disk starts."))],
                    [(t("Annulla", "Cancel"), self.chiudi, ""), (t("Riavvia", "Restart"), lambda: self.sistema("reboot"), ""), (t("Spegni", "Shut down"), lambda: self.sistema("poweroff"), "primo")])

    def sistema(self, cosa):
        if os.environ.get("UCLONE_MOTORE"):
            Gtk.main_quit()
        else:
            subprocess.run(["systemctl", cosa])

    def chiedi_rete(self):
        campi = {}

        def campo(chiave, scritta, segreto=False):
            e = Gtk.Entry(activates_default=False, visibility=not segreto, width_chars=34)
            e.set_text(self.rete.get(chiave, "") if not segreto else "")
            l = testo(scritta, "forte")
            l.set_mnemonic_widget(e)
            campi[chiave] = e
            return pila(l, e, spazio=4)

        def apri():
            v = {k: e.get_text().strip() if k != "UCLONE_PASSWORD" else e.get_text() for k, e in campi.items()}
            posto = "//" + v.pop("posto").replace("\\", "/").strip("/")
            self.rete = v
            self.chiudi()
            self.nota = t("Mi collego alla rete...", "Connecting to the network...")
            self.ridisegna()
            self.nota = None
            self.cerca_luoghi(posto)
        d = self.mostra(t("Apri una cartella di rete", "Open a network folder"),
                        [testo(t("Funziona con le cartelle condivise di Windows e dei NAS, con il cavo di rete collegato.", "Works with Windows and NAS shared folders, with the network cable plugged in."), "tenue"),
                         campo("posto", t("Cartella, per esempio //192.168.1.10/copie", "Folder, for example //192.168.1.10/copies")), campo("UCLONE_UTENTE", t("Nome utente", "User name")), campo("UCLONE_PASSWORD", "Password", True)],
                        [(t("Annulla", "Cancel"), self.chiudi, ""), (t("Apri", "Open"), apri, "primo")])
        campi["posto"].grab_focus()
        return d

    def usati(self, d):
        """Byte usati da un disco o da una partizione; None se non si sa (file system cifrati o sconosciuti)."""
        parti = d.get("partizioni") or ([d] if d.get("fs") else [])
        if not parti:
            return 0
        u = [self.dett.get(p["dev"], {}).get("usati") for p in parti if p["fs"]]
        return None if None in u else sum(u)

    def forse_scambiati(self):
        """Origine vuota, o quasi, sopra una destinazione con dei dati: di solito i dischi sono stati scelti al contrario."""
        if self.op not in ("disco", "partizioni"):
            return None
        o, d = self.usati(self.orig), self.usati(self.dest)
        pieno = bool(self.dest.get("partizioni") or self.dest.get("fs"))
        if o == 0 and pieno:
            return "vuoto"
        # Un disco appena formattato occupa comunque qualche decina di MB.
        return "quasi" if o is not None and d is not None and o < 300e6 and d > 1e9 else None

    def scambia(self):
        self.chiudi()
        self.orig, self.dest, self.escluse, self.nota = self.dest, self.orig, set(), None
        self.ridisegna()

    def chiedi_conferma(self, sicuro=False):
        o, d = self.orig, self.dest
        caso = None if sicuro else self.forse_scambiati()
        if caso:
            nomi = self.nome_unico(o), self.nome_unico(d)
            return self.mostra(t("Hai scambiato i dischi?", "Did you swap the disks?"),
                               [testo(t(f"{nomi[0]}, da copiare, {'è vuoto' if caso == 'vuoto' else 'è quasi vuoto'}.", f"{nomi[0]}, the one to copy, {'is empty' if caso == 'vuoto' else 'is almost empty'}.")),
                                testo(t(f"{nomi[1]}, che verrebbe cancellato, contiene dati.", f"{nomi[1]}, which would be erased, contains data."), "guasto")],
                               [(t("Annulla", "Cancel"), self.chiudi, ""), (t("Copia lo stesso", "Copy anyway"), lambda: self.chiedi_conferma(True), ""), (t("Scambiali", "Swap them"), self.scambia, "primo")])
        avvisi = []
        if o.get("smart_buono") is False or o.get("settori_danneggiati"):
            avvisi.append(t("Il disco di origine è danneggiato: leggerlo può peggiorarlo. Se i dati sono preziosi, prima senti un laboratorio.",
                            "The source disk is damaged: reading it can make it worse. If the data is precious, contact a laboratory first."))
        if d.get("smart_buono") is False or d.get("settori_danneggiati"):
            avvisi.append(t("Anche il disco di destinazione ha problemi: meglio usarne un altro.", "The destination disk has problems too: better use another one."))
        if any(p["fs"] in ("BitLocker", "crypto_LUKS") for p in o.get("partizioni", [])):
            avvisi.append(t("C'è una partizione cifrata: la copio per intero, senza ridimensionarla. Tieni pronta la chiave di ripristino.", "There is an encrypted partition: it is copied in full, without resizing. Keep the recovery key ready."))
        figli = [testo(w, "guasto") for w in avvisi]
        if self.op == "crea":
            e = Gtk.Entry()
            e.set_text((self.descrivi(o) + time.strftime(" %Y-%m-%d")).replace("/", "-"))
            figli = [testo(t("Nome dell'immagine", "Image name"), "forte"), e] + figli
            return self.mostra(t("Creare l'immagine?", "Create the image?"), figli, [(t("Annulla", "Cancel"), self.chiudi, ""), (t("Crea", "Create"), lambda: self.parti(e.get_text().strip()), "primo")])
        dentro = [nome_fs(p["fs"]) + (f" «{p['nome']}»" if p["nome"] else "") + ", " + grande(p["byte"]) for p in d.get("partizioni", []) if p["fs"]] or ([nome_fs(d["fs"])] if d.get("fs") else [])
        figli = [testo(t("Stai per cancellare per sempre tutto ciò che c'è su:", "You are about to permanently erase everything on:")),
                 fila(icona(self.icona_di(d), self.colore("collegamento"), 28), (pila(testo(self.nome_unico(d), "forte"), testo(self.sotto(d) + (f", {t('seriale', 'serial')} {d['seriale']}" if d.get("seriale") else ""), "tenue piccolo"), spazio=1),), c="riga"),
                 testo(t("Contiene: ", "It contains: ") + "; ".join(dentro[:5]) + "." if dentro else t("Risulta vuoto.", "It looks empty."))] + figli
        return self.mostra(t("Confermi la copia?", "Confirm the copy?"), figli, [(t("Annulla", "Cancel"), self.chiudi, ""), (t("Cancella e copia", "Erase and copy"), self.parti, "rosso")])

    # ------------------------------------------------------------ copia in corso

    def parti(self, nome=None):
        self.chiudi()
        o, d = self.orig, self.dest
        if self.op == "crea":
            args = ["crea", o["dev"], d["dev"], nome]
        elif self.op == "ripristina":
            args = ["ripristina", o["luogo"]["dev"], o["file"], d["dev"]]
        else:
            args = ["clona", o["dev"], d["dev"], "--anche-vuoto"]
        args += ["--errori", self.errori, "--modo", self.modo, "--conferma"]
        for k, v in (("adatta", "--no-adatta"), ("avviabile", "--no-avviabile"), ("verifica", "--no-verifica")):
            if not self.opz[k]:
                args.append(v)
        if self.opz["nuovi_id"]:
            args.append("--nuovi-id")
        if self.op == "disco" and self.escluse:
            args += ["--solo", ",".join(str(p["n"]) for p in o["partizioni"] if p["dev"] not in self.escluse)]
        self.corsa = c = {"stato": "corre", "da": self.nome_unico(o), "a": d.get("nome") or self.nome_unico(d) if self.op != "crea" else d["nome"] or d["dev"],
                          "passi": [], "registro": [], "avvisi": [], "ultimo": {}, "punti": [], "celle": None, "fine": None, "inizio": time.strftime("%d/%m/%Y %H:%M")}
        c["registro"].append(time.strftime("%H:%M:%S  ") + f"{c['da']} -> {c['a']}")
        c["proc"] = self.motore(args, self.arriva, self.finita, ambiente=self.rete)
        self.ridisegna()

    def arriva(self, r):
        c = self.corsa
        if not c:
            return
        k = r["tipo"]
        if k in ("avanzamento", "controllo"):
            c["ultimo"] = {**c["ultimo"], **r, "controllo": k == "controllo"}
            if k == "avanzamento":
                ora = time.monotonic()
                c["punti"] = [p for p in c["punti"] if ora - p[0] < 20] + [(ora, r["fatti"])]
                self.leggi_celle(r)
            self.aggiorna_corsa()
            return
        if k in ("passo", "avviso", "errore"):
            c["registro"].append(time.strftime("%H:%M:%S  ") + r["testo"])
        if k == "passo":
            c["passi"].append(r["testo"])
        elif k == "avviso":
            c["avvisi"].append(r["testo"])
        elif k == "errore":
            c["errore"] = r["testo"]
        elif k == "fine":
            c["fine"] = r
        self.ridisegna()

    def finita(self, codice):
        c = self.corsa
        c["stato"] = "fatta" if c["fine"] and codice == 0 else "ferma" if c.get("fermata") else "errore"
        self.ridisegna()
        if self.opz["spegni"] and c["stato"] == "fatta":
            self.mostra(t("Copia finita", "Copy finished"), [testo(t("Il computer si spegne tra 30 secondi.", "The computer shuts down in 30 seconds."))], [(t("Non spegnere", "Do not shut down"), self.non_spegnere, "")])
            self.timer = GLib.timeout_add_seconds(30, lambda: self.sistema("poweroff") and False)

    def non_spegnere(self):
        GLib.source_remove(self.timer)
        self.chiudi()

    def leggi_celle(self, r, quante=480):
        """Riassume la mappa di ddrescue in 480 caselle: vuota, da copiare, copiata, illeggibile."""
        c = self.corsa
        if time.monotonic() - c.get("letta", 0) < 2 or c.get("leggo") or not r.get("byte"):
            return
        c["letta"], c["leggo"] = time.monotonic(), True

        def leggi(file):
            zone, primo = [], True
            for x in open(file):
                if x.startswith("#"):
                    continue
                if primo:
                    primo = False
                    continue
                a, b, s = x.split()[:3]
                zone.append((int(a, 0), int(b, 0), s))
            return zone

        def lavora():
            try:
                k = r["byte"] / quante
                if c.get("zona") != r["zona"]:
                    c["zona"] = r["zona"]
                    c["base"] = [not r.get("dominio")] * quante
                    for a, b, s in leggi(r["dominio"]) if r.get("dominio") else []:
                        if s == "+":
                            for i in range(int(a / k), min(int((a + b - 1) / k), quante - 1) + 1):
                                c["base"][i] = True
                stato = ["d" if u else "v" for u in c["base"]]
                for a, b, s in leggi(r["mappa"]):
                    if s == "?":
                        continue
                    for i in range(int(a / k), min(int((a + b - 1) / k), quante - 1) + 1):
                        stato[i] = "g" if s in "-*/" or stato[i] == "g" else "c"
                c["celle"] = stato
            except (OSError, ValueError, IndexError):
                pass
            c["leggo"] = False
            GLib.idle_add(lambda: self.vivi.get("mappa") and self.vivi["mappa"].queue_draw() and False)
        threading.Thread(target=lavora, daemon=True).start()

    def numeri(self):
        c, u = self.corsa, self.corsa["ultimo"]
        tot, fatti, p = u.get("totale") or 0, u.get("fatti") or 0, c["punti"]
        vel = (p[-1][1] - p[0][1]) / (p[-1][0] - p[0][0]) if len(p) > 1 and p[-1][0] > p[0][0] else None
        if u.get("controllo"):
            vel = None
        perc = 100 if c["stato"] == "fatta" else min(int(100 * fatti / tot), 100) if tot else 0
        resta = (tot - fatti) / vel if vel and tot else None
        return {"perc": f"{perc}%", "copiati": su(fatti, tot) if tot else "...",
                "velocita": grande(vel) + "/s" if vel else "...", "resta": durata(resta) if c["stato"] == "corre" else t("in pausa", "paused") if c["stato"] == "pausa" else "...",
                "saltati": str((c["fine"] or u).get("saltati", 0)), "frazione": perc / 100}

    def aggiorna_corsa(self):
        n = self.numeri()
        for k, w in self.vivi.items():
            if k == "barra":
                w.set_fraction(n["frazione"])
            elif k in n:
                w.set_text(n[k])

    def riquadro(self, scritta, chiave):
        v = testo("...", "cifra", avvolgi=False)
        self.vivi[chiave] = v
        return pila(testo(scritta, "tenue piccolo", avvolgi=False), v, spazio=1, c="carta")

    def comandi(self):
        c = self.corsa
        if c["stato"] in ("corre", "pausa"):
            return fila(self.spunta("spegni", t("Spegni il computer al termine", "Shut down the computer when done")), "molla",
                        bottone(t("Pausa", "Pause") if c["stato"] == "corre" else t("Riprendi", "Resume"), self.pausa, nome="pausa"), bottone(t("Interrompi", "Stop"), self.chiedi_ferma, nome="ferma"), spazio=10)
        return fila("molla", bottone(t("Salva il rapporto", "Save the report"), self.chiedi_rapporto, nome="rapporto"), bottone(t("Nuova copia", "New copy"), self.nuova, nome="nuova"),
                    bottone(t("Spegni o riavvia", "Shut down or restart"), self.chiedi_spegni, "primo", nome="esci"), spazio=10)

    def pagina_corsa(self):
        c = self.corsa
        dove = fila(testo(c["da"], "forte", avvolgi=False), icona("freccia", self.colore("collegamento"), 22), testo(c["a"], "forte", avvolgi=False), spazio=12)
        if c["stato"] not in ("corre", "pausa"):
            p = self.pagina_esito(dove)
        elif self.vista == "av":
            p = self.pagina_corsa_avanzata(dove)
        else:
            perc = self.vivi["perc"] = testo("0%", "enorme", avvolgi=False)
            barra = self.vivi["barra"] = Gtk.ProgressBar()
            passi = pila(spazio=9, c="carta")
            for i, s in enumerate(c["passi"][-6:]):
                ultimo = i == len(c["passi"][-6:]) - 1
                passi.pack_start(fila(icona("freccia" if ultimo else "fatto", self.colore("collegamento"), 19), testo(s, "forte" if ultimo else ""), spazio=10), False, False, 0)
            quadri = Gtk.Box(spacing=12, homogeneous=True)
            for a, k in ((t("Copiati", "Copied"), "copiati"), (t("Velocità", "Speed"), "velocita"), (t("Tempo rimasto", "Time left"), "resta"), (t("Settori saltati", "Skipped sectors"), "saltati")):
                quadri.pack_start(self.riquadro(a, k), True, True, 0)
            ora = testo(c["passi"][-1] if c["passi"] else t("Preparo la copia", "Getting ready"), "titolo")
            ora.set_valign(Gtk.Align.CENTER)
            p = pila(dove, fila(perc, ora, spazio=20), barra, quadri, passi, "molla", self.comandi(), spazio=14)
            p.set_border_width(26)
        return fila(self.lato(), (p,), spazio=0) if self.vista == "av" else p

    def pagina_corsa_avanzata(self, dove):
        c = self.corsa
        quadri = Gtk.Box(spacing=8, homogeneous=True)
        for a, k in ((t("Avanzamento", "Progress"), "perc"), (t("Copiati", "Copied"), "copiati"), (t("Velocità", "Speed"), "velocita"), (t("Tempo rimasto", "Time left"), "resta"), (t("Settori saltati", "Skipped"), "saltati")):
            quadri.pack_start(self.riquadro(a, k), True, True, 0)
        colori = {"v": self.colore("fondo"), "d": self.colore("linea"), "c": "#2B95E5", "g": "#F08C00"}
        mappa = self.vivi["mappa"] = Gtk.DrawingArea()
        mappa.set_size_request(200, 170)
        linea = rgb(self.colore("linea"))

        def disegna(w, cr):
            larga, alta = w.get_allocated_width(), w.get_allocated_height()
            col, righe = 40, 12
            a, b = larga / col, alta / righe
            for i, s in enumerate(c["celle"] or ["v"] * 480):
                x, y = i % col * a, i // col * b
                cr.set_source_rgb(*rgb(colori[s]))
                cr.rectangle(x + 1, y + 1, a - 2, b - 2)
                cr.fill()
                if s == "v":
                    cr.set_source_rgb(*linea)
                    cr.set_line_width(1)
                    cr.rectangle(x + 1.5, y + 1.5, a - 3, b - 3)
                    cr.stroke()
        mappa.connect("draw", disegna)

        def voce(k, s):
            q = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
            q.set_size_request(13, 13)
            q.connect("draw", lambda w, cr: (cr.set_source_rgb(*linea), cr.paint(), cr.set_source_rgb(*rgb(colori[k])), cr.rectangle(1, 1, 11, 11), cr.fill()) and False)
            return fila(q, testo(s, "tenue piccolo"), spazio=6)
        legenda = fila(voce("c", t("copiato", "copied")), voce("g", t("illeggibile, saltato", "unreadable, skipped")), voce("d", t("da copiare", "to copy")), voce("v", t("spazio vuoto", "empty space")), spazio=18)
        p = pila(fila(testo(c["passi"][-1] if c["passi"] else t("Preparo la copia", "Getting ready"), "titolo"), "molla", dove), quadri, pila((mappa,), legenda, spazio=10, c="carta"), (self.vista_registro(),), self.comandi(), spazio=12)
        p.set_border_width(16)
        return p

    def vista_registro(self):
        v = classi(Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12, right_margin=12, top_margin=8, bottom_margin=8), "registro")
        v.get_buffer().set_text("\n".join(self.corsa["registro"]))
        v.connect("size-allocate", lambda w, _: w.scroll_to_iter(w.get_buffer().get_end_iter(), 0, False, 0, 0))
        return scorri(v, "s-reg")

    def pagina_esito(self, dove):
        c, f = self.corsa, self.corsa["fine"]
        figli = [dove]
        if c["stato"] == "fatta":
            figli.append(testo({"crea": t("Immagine creata", "Image created")}.get(self.op, t("Il clone è pronto", "The clone is ready")), "grande"))
            s = t(f"Copiati {grande(f['copiati'])} in {durata(f['secondi'])}.", f"Copied {grande(f['copiati'])} in {durata(f['secondi'])}.")
            if f["verificato"]:
                s += " " + t("I dati copiati sono stati riletti: corrispondono all'origine.", "The copied data was read back: it matches the source.")
            if f["avvio"]:
                s += " " + t("Avvio sistemato per: ", "Boot fixed for: ") + ", ".join(dict.fromkeys(f["avvio"])) + "."
            figli.append(testo(s))
            if f["saltati"]:
                nomi = [n for x in f["file"].values() for n in x]
                figli.append(testo(t(f"{f['saltati']} settori illeggibili sono stati saltati.", f"{f['saltati']} unreadable sectors were skipped.") + " " +
                                   (t("Questi file sono rovinati nella copia:", "These files are damaged in the copy:") if nomi else t("Non risultano file colpiti tra quelli riconoscibili.", "No affected files were identified.")), "guasto"))
                if nomi:
                    lista = scorri(testo("\n".join(nomi)), "s-f")
                    lista.set_size_request(-1, min(20 * len(nomi) + 6, 170))
                    figli.append(pila(lista, c="carta"))
        elif c["stato"] == "ferma":
            figli += [testo(t("Copia interrotta", "Copy stopped"), "grande"), testo(t("La destinazione è incompleta e non si può usare. L'origine non è cambiata.", "The destination is incomplete and cannot be used. The source has not changed."))]
        else:
            figli += [testo(t("La copia non è riuscita", "The copy failed"), "grande"), testo(c.get("errore") or t("Il motore di copia si è fermato senza spiegazioni.", "The copy engine stopped without an explanation."), "pericolo"),
                      testo(t("L'origine non è cambiata. Salva il rapporto e invialo a support@wolmuti.com.", "The source has not changed. Save the report and send it to support@wolmuti.com."))]
        figli += [fila(icona("avviso", self.colore("giallo_testo"), 18), (testo(a),), spazio=9, c="guasto") for a in c["avvisi"]]
        figli += [(self.vista_registro(),) if self.vista == "av" else "molla", self.comandi()]
        p = pila(*figli, spazio=14)
        p.set_border_width(26)
        return p

    def pausa(self):
        c = self.corsa
        corre = c["stato"] == "corre"
        try:
            os.killpg(c["proc"].pid, signal.SIGSTOP if corre else signal.SIGCONT)
        except ProcessLookupError:
            return
        c["stato"], c["punti"] = "pausa" if corre else "corre", []
        self.ridisegna()

    def chiedi_ferma(self):
        self.mostra(t("Interrompere la copia?", "Stop the copy?"), [testo(t("Il disco di destinazione resterà incompleto: dovrai rifare la copia da capo.", "The destination disk will be incomplete: you will have to copy again from the start."))],
                    [(t("Continua a copiare", "Keep copying"), self.chiudi, ""), (t("Interrompi", "Stop"), self.ferma, "rosso")])

    def ferma(self):
        self.chiudi()
        c = self.corsa
        if c["stato"] not in ("corre", "pausa"):
            return
        c["fermata"] = True
        try:
            os.killpg(c["proc"].pid, signal.SIGCONT)
            # Prima il motore, che così smonta tutto da solo; ddrescue si ferma con lui.
            os.kill(c["proc"].pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def nuova(self):
        self.corsa = None
        self.cerca_dischi()
        self.ridisegna()

    def rapporto(self):
        c = self.corsa
        r = [f"Universal Clone by wolmuti, {VERSIONE}", c["inizio"], ""] + c["registro"]
        if c["fine"]:
            r += ["", json.dumps(c["fine"], ensure_ascii=False, indent=1)]
        return "\n".join(r) + "\n"

    def chiedi_rapporto(self):
        def arriva(r):
            if r["tipo"] == "luoghi":
                if not r["luoghi"]:
                    self.mostra(t("Salva il rapporto", "Save the report"), [testo(t("Collega una chiavetta formattata e riprova.", "Plug in a formatted USB stick and try again."))], [(t("Chiudi", "Close"), self.chiudi, "")])
                    return
                lista = pila(*[bottone("", lambda l=l: salva(l), nome="rap-" + l["dev"], figlio=testo(f"{l['nome'] or l['dev']}, {nome_fs(l['fs'])}, " + t(f"{grande(l['liberi'])} liberi", f"{grande(l['liberi'])} free"))) for l in r["luoghi"][:7]], spazio=6)
                self.mostra(t("Dove salvo il rapporto?", "Where should I save the report?"), [lista], [(t("Annulla", "Cancel"), self.chiudi, "")])

        def salva(l):
            def fatto(r):
                self.mostra(t("Salva il rapporto", "Save the report"), [testo(r["testo"])], [(t("Chiudi", "Close"), self.chiudi, "primo")])
            self.motore(["rapporto", l["dev"]], fatto, ingresso=self.rapporto())
        self.motore(["luoghi"], arriva)


if __name__ == "__main__":
    a = App()
    if os.environ.get("UCLONE_FINESTRA"):
        a.set_default_size(*map(int, os.environ["UCLONE_FINESTRA"].split("x")))
    else:
        a.fullscreen()
    a.show_all()
    Gtk.main()
