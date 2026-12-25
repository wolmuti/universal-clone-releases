#!/usr/bin/env python3
"""Universal Clone by wolmuti: motore di clonazione, senza interfaccia.

Uso:  uclone.py dischi
      uclone.py clona ORIGINE DESTINAZIONE [opzioni]
      uclone.py ripara DISCO
Ogni riga stampata è un oggetto JSON: l'interfaccia (grafica o testo) legge quelle righe.
L'origine viene sempre e solo letta.
"""
import argparse, json, mmap, os, re, shutil, signal, struct, subprocess, sys, tempfile, time

MIB = 1024 * 1024
LINGUA = "it"


def t(it, en):
    return it if LINGUA == "it" else en


def emetti(tipo, **dati):
    print(json.dumps({"tipo": tipo, **dati}, ensure_ascii=False), flush=True)


def avviso(it, en):
    emetti("avviso", testo=t(it, en))


def passo(it, en):
    emetti("passo", testo=t(it, en))


class Errore(Exception):
    def __init__(self, it, en):
        super().__init__(t(it, en))


def esegui(*cmd, ok=(0,), ingresso=None):
    """Esegue un programma e restituisce l'uscita; se fallisce solleva Errore con la fine del suo messaggio."""
    r = subprocess.run([str(c) for c in cmd], input=ingresso, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace", env={**os.environ, "LC_ALL": "C.UTF-8"})
    if ok is not None and r.returncode not in ok:
        coda = " ".join(r.stdout.strip().splitlines()[-3:])
        raise Errore(f"{cmd[0]} non è riuscito: {coda}", f"{cmd[0]} failed: {coda}")
    return r.stdout


def prova(*cmd):
    return subprocess.run([str(c) for c in cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


# ---------------------------------------------------------------- dischi

def lsblk(*dev):
    col = "NAME,PATH,TYPE,SIZE,MODEL,SERIAL,TRAN,RO,RM,PTTYPE,FSTYPE,LABEL,UUID,PARTUUID,PARTTYPE,PARTN,START,MOUNTPOINTS,LOG-SEC,PKNAME"
    return json.loads(esegui("lsblk", "-J", "-b", "-o", col, *dev))["blockdevices"]


def montati(nodo):
    trovati = [m for m in nodo.get("mountpoints") or [] if m]
    for f in nodo.get("children", []):
        trovati += montati(f)
    return trovati


def smart(dev):
    """Salute del disco letta con SMART. I campi che il disco non dichiara restano None."""
    v = {"buono": None, "settori": None, "ore": None, "gradi": None, "usura": None}
    if not shutil.which("smartctl"):
        return v
    try:
        r = subprocess.run(["smartctl", "-j", "-H", "-A", dev], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=20)
        d = json.loads(r.stdout)
    except (ValueError, subprocess.TimeoutExpired):
        return v
    v["buono"] = d.get("smart_status", {}).get("passed")
    v["ore"] = d.get("power_on_time", {}).get("hours")
    v["gradi"] = d.get("temperature", {}).get("current")
    for a in d.get("ata_smart_attributes", {}).get("table", []):
        if a["id"] in (5, 197, 198):   # riallocati, in attesa, non correggibili
            v["settori"] = max(v["settori"] or 0, a["raw"]["value"])
    n = d.get("nvme_smart_health_information_log")
    if n:
        v["settori"], v["usura"] = n.get("media_errors"), n.get("percentage_used")
    return v


def disco_di_avvio():
    """Il supporto da cui è partita la ISO: non va mai offerto come destinazione."""
    for punto in ("/cdrom", "/run/live/medium", "/"):
        r = subprocess.run(["findmnt", "-no", "SOURCE", punto], stdout=subprocess.PIPE, text=True)
        s = r.stdout.strip()
        if r.returncode == 0 and s.startswith("/dev/"):
            p = subprocess.run(["lsblk", "-no", "PKNAME", s], stdout=subprocess.PIPE, text=True).stdout.split()
            return "/dev/" + p[0] if p else s
    return None


def dischi():
    """Dischi e insiemi RAID clonabili. I RAID software appaiono come figli dei loro dischi: qui salgono in elenco."""
    avvio, visti, elenco = disco_di_avvio(), set(), []

    def aggiungi(n, dentro):
        if n["path"] in visti:
            return
        visti.add(n["path"])
        salute = smart(n["path"]) if n["type"] == "disk" else {}
        parti = [{"dev": f["path"], "fs": f["fstype"], "nome": f["label"], "byte": int(f["size"]),
              "n": int(re.search(r"(\d+)$", f["path"]).group(1)), "efi": (f["parttype"] or "").startswith("c12a7328")}
                 for f in n.get("children", []) if f["type"] == "part"]
        elenco.append({"dev": n["path"], "modello": (n["model"] or "").strip(), "seriale": n["serial"], "bus": n["tran"],
                       "raid": n["type"] if n["type"].startswith("raid") else None, "membri": dentro,
                       "byte": int(n["size"]), "settore": int(n["log-sec"]), "tabella": n["pttype"], "fs": n["fstype"],
                       "smart_buono": salute.get("buono"), "settori_danneggiati": salute.get("settori"), "smart": salute, "avvio": n["path"] == avvio or n["label"] == "UNIVERSAL_CLONE",
                       "in_uso": bool(montati(n)), "partizioni": parti})

    def scendi(n, sopra):
        if n["type"].startswith("raid"):
            aggiungi(n, sopra)
        for f in n.get("children", []):
            scendi(f, sopra + [n["path"]])

    for n in lsblk():
        if n["type"] not in ("disk", "loop") or n["name"].startswith("nbd") or int(n["size"]) < 8 * MIB or n["name"].startswith(("zram", "ram", "fd")):
            continue
        if n["type"] == "loop" and not os.environ.get("UCLONE_PROVE"):
            continue
        aggiungi(n, [])
        scendi(n, [])
    return elenco


# ---------------------------------------------------------------- tabella delle partizioni

PARTCLONE = {"ntfs": "ntfs", "ext2": "extfs", "ext3": "extfs", "ext4": "extfs", "vfat": "vfat", "exfat": "exfat",
             "xfs": "xfs", "btrfs": "btrfs", "f2fs": "f2fs", "hfsplus": "hfsplus", "apfs": "apfs", "reiser4": "reiser4",
             "minix": "minix"}
CRESCE = {"ntfs", "ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs", "LVM2_member"}
RESTRINGE = {"ntfs", "ext2", "ext3", "ext4", "btrfs"}
ESTESE = {"5", "f", "85"}


def nome_parte(disco, n):
    return f"{disco}p{n}" if disco[-1].isdigit() else f"{disco}{n}"


def leggi_tabella(disco):
    r = subprocess.run(["sfdisk", "--json", disco], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if r.returncode:
        return None
    tab = json.loads(r.stdout)["partitiontable"]
    for p in tab.get("partitions", []):
        p["n"] = int(re.search(r"(\d+)$", p["node"]).group(1))
        p["fs"] = subprocess.run(["blkid", "-p", "-s", "TYPE", "-o", "value", p["node"]],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip() or None
    return tab


def minimo(dev, fs):
    """Byte minimi per un file system da restringere, con un margine del 10% (almeno 256 MiB)."""
    try:
        if fs == "ntfs":
            m = re.search(r"resize at (\d+) bytes", esegui("ntfsresize", "-f", "-i", "-P", dev))
            b = int(m.group(1))
        elif fs.startswith("ext"):
            blocco = int(re.search(r"Block size:\s+(\d+)", esegui("dumpe2fs", "-h", dev)).group(1))
            b = int(re.search(r"size of the filesystem: (\d+)", esegui("resize2fs", "-P", dev, ok=None)).group(1)) * blocco
        elif fs == "btrfs":
            b = int(re.search(r"bytes_used\s+(\d+)", esegui("btrfs", "inspect-internal", "dump-super", dev)).group(1)) * 5 // 4
        else:
            return None
    except (Errore, AttributeError):
        return None
    return b + max(b // 10, 256 * MIB)


def pianifica(tab, settori_dest, settore, adatta):
    """Nuova disposizione. Le partizioni fino alla principale non si spostano, quelle dopo scorrono con lei."""
    parti = sorted((dict(p) for p in tab.get("partitions", [])), key=lambda p: p["start"])
    passo_ = MIB // settore
    gpt = tab["label"] == "gpt"
    fine = settori_dest - (34 if gpt else 0)
    if not gpt:
        fine = min(fine, 2 ** 32 - 1)   # limite dell'MBR: 2 TiB
    fine = fine // passo_ * passo_
    for p in parti:
        p["nuovo_start"], p["nuovo_size"] = p["start"], p["size"]
    if not parti:
        return parti
    ultimo = max(p["start"] + p["size"] for p in parti)
    if ultimo <= fine and not adatta:
        return parti
    vere = [p for p in parti if p["type"] not in ESTESE]
    estesa = next((p for p in parti if p["type"] in ESTESE), None)
    delta = fine - -(-ultimo // passo_) * passo_
    ammessi = CRESCE if delta >= 0 else RESTRINGE
    candidati = sorted((p for p in vere if p["fs"] in ammessi), key=lambda p: -p["size"])
    if delta == 0 or (delta > 0 and not candidati):
        return parti
    if not candidati:
        raise Errore("Il nuovo disco è più piccolo e nessuna partizione si può restringere.",
                     "The new disk is smaller and no partition can be shrunk.")
    if estesa:
        # Con le partizioni logiche si tocca solo l'ultima, che non fa scorrere le altre.
        candidati = [p for p in candidati if p["start"] == max(v["start"] for v in vere)]
        if not candidati:
            if delta > 0:
                return parti
            raise Errore("Con le partizioni logiche si può restringere solo l'ultima.",
                         "With logical partitions only the last one can be shrunk.")
    p = candidati[0]
    p["nuovo_size"] = (p["size"] + delta) // passo_ * passo_
    if delta < 0:
        serve = minimo(p["node"], p["fs"])
        if serve is None or p["nuovo_size"] * settore < serve:
            raise Errore("I dati non entrano nel nuovo disco." if serve else f"Non riesco a restringere {p['node']}: il file system va prima controllato.",
                         "The data does not fit on the new disk." if serve else f"Cannot shrink {p['node']}: its file system needs a check first.")
    for q in parti:
        if q is estesa and p["n"] >= 5:
            q["nuovo_size"] = p["nuovo_start"] + p["nuovo_size"] - q["start"]
        elif q["start"] > p["start"]:
            q["nuovo_start"] = q["start"] + (delta if delta % passo_ == 0 else delta // passo_ * passo_)
    return parti


def scrivi_tabella(tab, parti, dest, nuovi_id):
    righe = [f"label: {tab['label']}", "unit: sectors"]
    if not nuovi_id:
        righe.append(f"label-id: {tab['id']}")
    if tab["label"] == "gpt":
        righe.append("first-lba: 34")
    for p in parti:
        c = [f"start={p['nuovo_start']}", f"size={p['nuovo_size']}", f"type={p['type']}"]
        if tab["label"] == "gpt":
            if not nuovi_id and p.get("uuid"):
                c.append(f"uuid={p['uuid']}")
            if p.get("name"):
                c.append('name="' + p["name"].replace('"', "'") + '"')
            if p.get("attrs"):
                c.append(f'attrs="{p["attrs"]}"')
        elif p.get("bootable"):
            c.append("bootable")
        righe.append(f"{p['n']} : " + ", ".join(c))
    esegui("wipefs", "-a", "-f", dest)
    esegui("sfdisk", "--force", "--wipe", "always", "--wipe-partitions", "always", "--no-tell-kernel", dest,
           ingresso="\n".join(righe) + "\n")
    rileggi(dest)
    for p in parti:
        p["dest"] = nome_parte(dest, p["n"])
        for _ in range(50):
            if os.path.exists(p["dest"]):
                break
            time.sleep(0.1)
        else:
            raise Errore(f"La partizione {p['dest']} non è comparsa.", f"Partition {p['dest']} did not appear.")


def rileggi(disco):
    esegui("sync")
    if not prova("blockdev", "--rereadpt", disco):
        prova("partx", "-u", disco)
    prova("udevadm", "settle", "--timeout=10")


# ---------------------------------------------------------------- copia

def leggi_mappa(file):
    """Mappa di ddrescue: elenco di (inizio, lunghezza, stato)."""
    zone, primo = [], True
    try:
        for r in open(file):
            if r.startswith("#") or not r.strip():
                continue
            if primo:
                primo = False
                continue
            a, b, s = r.split()[:3]
            zone.append((int(a, 0), int(b, 0), s))
    except (OSError, ValueError):
        pass
    return zone


def dominio(dev, fs, lavoro, nome):
    """Mappa dei blocchi usati, letta dal file system. None: va copiata tutta la partizione."""
    if fs not in PARTCLONE:
        return None
    prog, f = f"partclone.{PARTCLONE[fs]}", os.path.join(lavoro, nome + ".dominio")
    for extra in ([], ["-I"] if fs in ("ntfs", "ext2", "ext3", "ext4", "xfs") else None):
        if extra is None:
            continue
        if shutil.which(prog) and prova(prog, "-D", *extra, "-q", "-L", os.path.join(lavoro, "partclone.log"), "-s", dev, "-O", f):
            if any(s == "+" for _, _, s in leggi_mappa(f)):
                return f
    avviso(f"{dev}: non riesco a leggere quali blocchi sono usati, la copio per intero.",
           f"{dev}: cannot read which blocks are used, copying all of it.")
    return None


class Copia:
    """Avanzamento complessivo e copia di una zona con ddrescue."""

    def __init__(self, opz, lavoro):
        self.opz, self.lavoro = opz, lavoro
        self.totale = self.fatti = self.saltati = 0
        self.inizio = time.time()

    def zona(self, da, a, nome, byte, dom=None, limite=None):
        self.dom, self.grande = dom, limite or dimensione(da)
        mappa = os.path.join(self.lavoro, nome + ".mappa")
        cmd = ["ddrescue", "-f", "-q", "-d", "--mapfile-interval=1,5", "-b", str(self.opz.settore)]
        if dom:
            cmd += ["-m", dom]
        if limite:
            cmd += ["-s", str(limite)]
        if self.opz.errori == "riprova":
            cmd += ["-r", "3"]
        elif self.opz.errori == "fermati":
            cmd += ["-n", "-N", "-X", "1"]
        p = subprocess.Popen(cmd + [da, a, mappa], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        ultimo = 0
        while True:
            try:
                p.wait(1)
                break
            except subprocess.TimeoutExpired:
                fatti = sum(n for _, n, s in leggi_mappa(mappa) if s == "+")
                if fatti >= ultimo:
                    ultimo = fatti
                self._stato(nome, ultimo, mappa)
        zone = leggi_mappa(mappa)
        male = [(i, n) for i, n, s in zone if s in "-*/"]
        if self.opz.errori == "fermati" and (male or p.returncode):
            raise Errore(f"Settore illeggibile su {da}: copia fermata, come richiesto.",
                         f"Unreadable sector on {da}: copy stopped, as requested.")
        if p.returncode not in (0, 1) or not zone:
            raise Errore(f"La copia di {da} si è interrotta: {p.stderr.read().strip()[-300:]}",
                         f"Copying {da} was interrupted: {p.stderr.read().strip()[-300:]}")
        self.fatti += byte
        self.saltati += sum(-(-n // self.opz.settore) for _, n in male)
        self._stato(nome, 0, mappa)
        return mappa, male

    def _stato(self, nome, parziale, mappa):
        fatti = min(self.fatti + parziale, self.totale)
        sec = max(time.time() - self.inizio, 0.1)
        vel = fatti / sec
        emetti("avanzamento", zona=nome, fatti=fatti, totale=self.totale, velocita=int(vel), mappa=mappa, dominio=self.dom, byte=self.grande,
               restano=int((self.totale - fatti) / vel) if vel else None, saltati=self.saltati)


def confronta(da, a, mappa, dom, limite=None):
    """Rilegge e confronta solo ciò che è stato copiato. Restituisce i byte diversi."""
    buone = [(i, n) for i, n, s in leggi_mappa(mappa) if s == "+"]
    if dom:
        usate, taglio, j = [(i, n) for i, n, s in leggi_mappa(dom) if s == "+"], [], 0
        for i, n in buone:
            while j < len(usate) and usate[j][0] + usate[j][1] <= i:
                j += 1
            k = j
            while k < len(usate) and usate[k][0] < i + n:
                x, y = max(i, usate[k][0]), min(i + n, usate[k][0] + usate[k][1])
                taglio.append((x, y - x))
                k += 1
        buone = taglio
    # Lettura diretta: la memoria cache nasconderebbe errori di scrittura e, vicino ai settori guasti,
    # la lettura anticipata del sistema toccherebbe anche quelli.
    blocchi = []   # letture fino a 4 MiB, ognuna con i tratti da confrontare al suo interno
    for i, n in buone:
        fine = min(i + n, limite) if limite else i + n
        while i < fine:
            u = blocchi[-1] if blocchi else None
            if u and i - u[1] <= MIB and i - u[0] < 4 * MIB:
                q = min(fine, u[0] + 4 * MIB)
                u[2].append((i, q))
                u[1] = q
            else:
                q = min(fine, i + 4 * MIB)
                blocchi.append([i, q, [(i, q)]])
            i = q
    diversi = illeggibili = 0
    x, y = memoryview(mmap.mmap(-1, 4 * MIB)), memoryview(mmap.mmap(-1, 4 * MIB))
    f, g = os.open(da, os.O_RDONLY | os.O_DIRECT), os.open(a, os.O_RDONLY | os.O_DIRECT)

    def leggi(fd, memoria, inizio, fine):
        return os.preadv(fd, [memoria[:fine - inizio]], inizio) == fine - inizio

    totale, fatti, detto = sum(q - i for _, _, t_ in blocchi for i, q in t_), 0, time.time()
    try:
        for inizio, fine, tratti in blocchi:
            try:
                pezzi = [(inizio, fine, tratti)] if leggi(f, x, inizio, fine) else None
            except OSError:
                pezzi = None
            for i0, i1, dentro in pezzi or [(i, q, [(i, q)]) for i, q in tratti]:
                try:
                    if not pezzi and not leggi(f, x, i0, i1):
                        raise OSError
                except OSError:
                    illeggibili += i1 - i0
                    continue
                try:
                    arrivati = leggi(g, y, i0, i1)
                except OSError:
                    arrivati = False
                diversi += sum(q - i for i, q in dentro if not arrivati or x[i - i0:q - i0] != y[i - i0:q - i0])
            fatti += sum(q - i for i, q in tratti)
            if time.time() - detto > 1:
                detto = time.time()
                emetti("controllo", fatti=fatti, totale=totale)
    finally:
        os.close(f)
        os.close(g)
    if illeggibili:
        avviso(f"{da}: {illeggibili // 1024} KiB copiati non si rileggono più dall'origine e non sono stati controllati.",
               f"{da}: {illeggibili // 1024} KiB that were copied can no longer be read from the source and were not checked.")
    return diversi


# ---------------------------------------------------------------- dopo la copia

def monta(dev, punto, *opz):
    return prova("mount", *opz, dev, punto)


class Montata:
    """Monta una partizione in una cartella temporanea per la durata del blocco; None se non ci riesce."""

    def __init__(self, dev, fs, scrivi=True):
        self.dev, self.fs, self.scrivi = dev, fs, scrivi

    def __enter__(self):
        self.punto = tempfile.mkdtemp(prefix="uclone-")
        o = "rw" if self.scrivi else "ro"
        if not self.scrivi:   # nemmeno il giornale va riletto: l'origine non deve cambiare
            o += {"ext3": ",noload", "ext4": ",noload", "xfs": ",norecovery", "btrfs": ",rescue=nologreplay"}.get(self.fs, "")
        if self.fs == "ntfs":
            fatto = prova("ntfs-3g", "-o", o, self.dev, self.punto) and (not self.scrivi or os.access(self.punto, os.W_OK))
        else:
            fatto = monta(self.dev, self.punto, "-o", o + (",nouuid" if self.fs == "xfs" else ""))
        return self.punto if fatto else None

    def __exit__(self, *_):
        prova("umount", self.punto) or prova("umount", "-l", self.punto)
        try:
            os.rmdir(self.punto)
        except OSError:
            pass


def ridimensiona(dev, fs, byte=None):
    """Porta il file system a `byte`, oppure a riempire la partizione."""
    if fs == "ntfs":
        esegui("ntfsresize", "-f", "-f", "-P", *(["-s", byte] if byte else []), dev, ingresso="y\n")
    elif fs.startswith("ext"):
        esegui("e2fsck", "-f", "-y", dev, ok=(0, 1, 2))
        esegui("resize2fs", dev, *([f"{byte // 1024}K"] if byte else []))
    elif fs == "f2fs":
        esegui("resize.f2fs", dev)
    elif fs == "LVM2_member":
        esegui("pvresize", "--config", 'devices{filter=["a|^%s$|","r|.*|"]}' % dev, dev)
    elif fs in ("btrfs", "xfs"):
        with Montata(dev, fs) as m:
            if not m:
                raise Errore(f"{dev} non si monta.", f"{dev} does not mount.")
            if fs == "btrfs":
                esegui("btrfs", "filesystem", "resize", str(byte) if byte else "max", m)
            else:
                esegui("xfs_growfs", m)


def restringi(p, opz, lavoro):
    """Restringe senza scrivere sull'origine: la testa sta già sul nuovo disco, la coda è una fotografia dell'origine.
    Il programma di ridimensionamento sposta i dati dalla coda alla testa, cioè sul nuovo disco."""
    s = opz.settore // 512
    testa, tutto = p["nuovo_size"] * s, p["size"] * s
    coda = tutto - testa
    cow = os.path.join(lavoro, "coda.cow")
    with open(cow, "wb") as f:
        f.truncate(max(64 * MIB, min(coda * 512 // 20, 1024 * MIB)))
    giro = esegui("losetup", "-f", "--show", cow).strip()
    nomi = []

    def dm(nome, tabella):
        esegui("dmsetup", "create", nome, ingresso=tabella)
        nomi.append(nome)

    try:
        dm("uclone-coda", f"0 {coda} linear {p['node']} {testa}\n")
        dm("uclone-foto", f"0 {coda} snapshot /dev/mapper/uclone-coda {giro} N 8\n")
        dm("uclone-unione", f"0 {testa} linear {p['dest']} 0\n{testa} {coda} linear /dev/mapper/uclone-foto 0\n")
        ridimensiona("/dev/mapper/uclone-unione", p["fs"], testa * 512)
        esegui("sync")
    finally:
        for n in reversed(nomi):
            for _ in range(20):
                if prova("dmsetup", "remove", n):
                    break
                time.sleep(0.2)
        prova("losetup", "-d", giro)
        os.unlink(cow)


def copia_ultimo_settore(da, a, byte, settore):
    """NTFS tiene in fondo alla partizione, fuori dal file system, la copia del settore di avvio."""
    try:
        with open(da, "rb", buffering=0) as f, open(a, "r+b", buffering=0) as g:
            f.seek(byte - settore)
            g.seek(byte - settore)
            g.write(f.read(settore))
    except OSError:
        avviso(f"{da}: la copia di riserva del settore di avvio non si legge.", f"{da}: the backup boot sector is not readable.")


def correggi_inizio(dev, fs, settore_inizio):
    """NTFS, FAT ed exFAT tengono scritto dove comincia la partizione: se è cambiato, l'avvio non la trova."""
    with open(dev, "r+b", buffering=0) as f:
        b = bytearray(f.read(4096))
        if fs in ("ntfs", "vfat"):
            struct.pack_into("<I", b, 0x1C, settore_inizio & 0xFFFFFFFF)
            f.seek(0)
            f.write(b)
            if fs == "ntfs":   # la copia di riserva, dopo l'ultimo settore del file system, dev'essere uguale
                largo = struct.unpack_from("<H", b, 11)[0]
                f.seek(struct.unpack_from("<Q", b, 0x28)[0] * largo)
                f.write(b[:largo])
            copia = struct.unpack_from("<H", b, 0x32)[0] if fs == "vfat" and b[0x52:0x57] == b"FAT32" else 0
            if copia not in (0, 0xFFFF):
                off = copia * struct.unpack_from("<H", b, 11)[0] // 4096 * 4096
                f.seek(off)
                c = bytearray(f.read(4096))
                struct.pack_into("<I", c, copia * struct.unpack_from("<H", b, 11)[0] - off + 0x1C, settore_inizio & 0xFFFFFFFF)
                f.seek(off)
                f.write(c)


def file_colpiti(dev, fs, male, settore, massimo=200):
    """Nomi dei file che contengono i settori illeggibili, dove il file system permette di risalirci."""
    nomi = set()
    if fs == "ntfs" and shutil.which("ntfscluster"):
        for i, n in male[:200]:
            u = esegui("ntfscluster", "-f", "-s", f"{i // 512}-{(i + n - 1) // 512}", dev, ok=None)
            nomi |= {m.group(1) for m in re.finditer(r"^Inode \d+ (/.*?)(?:/\$[A-Z_]+.*)?$", u, re.M)}
    elif fs and fs.startswith("ext"):
        blocco = int(re.search(r"Block size:\s+(\d+)", esegui("dumpe2fs", "-h", dev)).group(1))
        b = sorted({x for i, n in male for x in range(i // blocco, (i + n - 1) // blocco + 1)})[:2000]
        u = esegui("debugfs", "-R", "icheck " + " ".join(map(str, b)), dev, ok=None)
        ino = {r.split("\t")[1] for r in u.splitlines() if re.match(r"^\d+\t\d+$", r)}
        if ino:
            u = esegui("debugfs", "-R", "ncheck " + " ".join(sorted(ino)), dev, ok=None)
            nomi |= {re.sub("^/+", "/", r.split("\t", 1)[1]) for r in u.splitlines() if re.match(r"^\d+\t/", r)}
    return sorted(nomi)[:massimo]


# ---------------------------------------------------------------- avvio

def _cerca(radice, *parti):
    """Percorso senza badare a maiuscole e minuscole."""
    for p in parti:
        try:
            radice = os.path.join(radice, next(v for v in os.listdir(radice) if v.lower() == p.lower()))
        except (StopIteration, OSError):
            return None
    return radice


def ripara_efi(punto):
    """Mette un avvio nel percorso standard, quello che ogni PC prova anche se non conosce il disco."""
    efi = _cerca(punto, "EFI")
    if not efi:
        return False
    if _cerca(efi, "BOOT", "BOOTX64.EFI"):
        return True
    cartella = os.path.join(efi, "BOOT")
    win = _cerca(efi, "Microsoft", "Boot", "bootmgfw.efi")
    for d in os.listdir(efi):
        shim, grub = _cerca(efi, d, "shimx64.efi"), _cerca(efi, d, "grubx64.efi")
        if win or shim or grub:
            os.makedirs(cartella, exist_ok=True)
            shutil.copyfile(win or shim or grub, os.path.join(cartella, "BOOTX64.EFI"))
            if not win and shim and grub:
                shutil.copyfile(grub, os.path.join(cartella, "grubx64.efi"))
            return True
    return False


# Driver dei dischi già presenti in Windows: vanno caricati all'avvio anche se il vecchio PC non li usava.
DRIVER_WINDOWS = ("stornvme", "storahci", "msahci", "pciide", "intelide", "iaStorV", "iaStorAVC", "amdsata", "LSI_SAS", "vmd")


def ripara_windows(punto):
    ramo = _cerca(punto, "Windows", "System32", "config", "SYSTEM")
    if not ramo:
        return False
    import hivex
    h = hivex.Hivex(ramo, write=True)
    toccati = []
    for serie in h.node_children(h.root()):
        if not h.node_name(serie).lower().startswith("controlset"):
            continue
        servizi = h.node_get_child(serie, "Services")
        if not servizi:
            continue
        for nome in DRIVER_WINDOWS:
            n = h.node_get_child(servizi, nome)
            if not n:
                continue
            h.node_set_value(n, {"key": "Start", "t": 4, "value": struct.pack("<I", 0)})
            so = h.node_get_child(n, "StartOverride")
            if so:
                h.node_delete_child(so)
            toccati.append(nome)
    h.commit(None)
    if not {"stornvme"} & set(toccati):
        avviso("Questo Windows non ha il driver NVMe (tipico di Windows 7): da un disco NVMe non partirà finché non lo installi.",
               "This Windows has no NVMe driver (typical of Windows 7): it will not start from an NVMe disk until you install it.")
    return True


def ripara_linux(punto, parti, vecchio):
    # Con btrfs la radice sta spesso in un sottovolume: "@" (Ubuntu, SUSE) o "root" (Fedora).
    radici = [r for r in (punto, os.path.join(punto, "@"), os.path.join(punto, "root")) if os.path.isfile(os.path.join(r, "etc/fstab"))]
    if not radici:
        return False
    fstab = os.path.join(radici[0], "etc/fstab")
    if parti[0]["dest"].startswith("/dev/nvme") and not (vecchio or "/dev/nvme").startswith("/dev/nvme") \
            and os.path.isdir(os.path.join(radici[0], "etc/dracut.conf.d")):
        avviso("Passi a un disco NVMe: se questo Linux non parte, scegli la voce «rescue» nel suo menu e rigenera l'avvio con: dracut -f --regenerate-all",
               "You are moving to an NVMe disk: if this Linux does not start, pick its \"rescue\" menu entry and rebuild with: dracut -f --regenerate-all")
    testo = nuovo = open(fstab, errors="surrogateescape").read()
    for p in parti:
        u = subprocess.run(["blkid", "-p", "-s", "UUID", "-o", "value", p["dest"]], stdout=subprocess.PIPE, text=True).stdout.strip()
        if u and vecchio:
            nuovo = re.sub(rf"(?m)^{re.escape(nome_parte(vecchio, p['n']))}(?=\s)", "UUID=" + u, nuovo)
    if nuovo != testo:
        shutil.copy2(fstab, fstab + ".uclone")
        open(fstab, "w", errors="surrogateescape").write(nuovo)
        avviso("In /etc/fstab ho sostituito i nomi dei dischi con gli UUID.", "Replaced disk names with UUIDs in /etc/fstab.")
    return True


def ripara_avvio(disco, parti, vecchio=None):
    trovati = []
    for p in parti:
        fs = p["fs"]
        if fs not in ("ntfs", "vfat", "ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs"):
            continue
        with Montata(p["dest"], fs) as m:
            if not m:
                if fs == "ntfs":
                    avviso(f"{p['dest']}: NTFS non scrivibile, forse Windows è ibernato o ha l'avvio rapido attivo. I driver di avvio non sono stati sistemati.",
                           f"{p['dest']}: NTFS is not writable, Windows may be hibernated or have fast startup on. Boot drivers were not adjusted.")
                continue
            if fs == "vfat" and ripara_efi(m):
                trovati.append("EFI")
            elif fs == "ntfs" and ripara_windows(m):
                trovati.append("Windows")
            elif fs not in ("ntfs", "vfat") and ripara_linux(m, parti, vecchio):
                trovati.append("Linux")
    esegui("sync")
    emetti("avvio", trovati=trovati)
    return trovati


# ---------------------------------------------------------------- clonazione

def dimensione(dev):
    return int(esegui("blockdev", "--getsize64", dev))


def controlla(orig, dest, opz):
    for d in (orig, dest):
        if not os.path.exists(d):
            raise Errore(f"{d} non esiste.", f"{d} does not exist.")
    if os.path.realpath(orig) == os.path.realpath(dest):
        raise Errore("Origine e destinazione sono lo stesso disco.", "Source and destination are the same disk.")
    if os.path.realpath(dest) == disco_di_avvio():
        raise Errore("La destinazione è il supporto da cui è partito Universal Clone.", "The destination is the medium Universal Clone started from.")
    no, nd = lsblk(orig)[0], lsblk(dest)[0]
    if no["type"] == "part" or nd["type"] == "part":
        if no["type"] != nd["type"]:
            raise Errore("Scegli due dischi oppure due partizioni.", "Choose two disks or two partitions.")
        if no["pkname"] == nd["pkname"] and no["path"] == nd["path"]:
            raise Errore("Origine e destinazione coincidono.", "Source and destination are the same.")
    for n in (no, nd):
        if montati(n):
            raise Errore(f"{n['path']} è in uso: smonta prima le sue partizioni.", f"{n['path']} is in use: unmount its partitions first.")
    if nd["ro"]:
        raise Errore("La destinazione è protetta da scrittura.", "The destination is write-protected.")
    so, sd = int(no["log-sec"]), int(nd["log-sec"])
    if so != sd:
        raise Errore(f"I due dischi usano settori diversi ({so} e {sd} byte): il clone non si avvierebbe.",
                     f"The two disks use different sector sizes ({so} and {sd} bytes): the clone would not boot.")
    opz.settore = so
    figli = [f["path"] for f in nd.get("children", []) if f["type"] != "part"] + \
            [g["path"] for f in nd.get("children", []) for g in f.get("children", [])]
    if figli:
        raise Errore(f"La destinazione fa parte di un RAID o di un volume attivo ({', '.join(figli)}).",
                     f"The destination belongs to an active RAID or volume ({', '.join(figli)}).")
    return no["type"] == "part"


def ha_contenuto(dev):
    """Un file system, o una partizione, riconoscibili: senza, il disco risulta vuoto."""
    d = lsblk(dev)[0]
    return bool(d["fstype"] or [p for p in d.get("children", []) if p["type"] == "part"])


def clona(orig, dest, opz):
    partizione = controlla(orig, dest, opz)
    if not opz.anche_vuoto and not ha_contenuto(orig) and ha_contenuto(dest):
        raise Errore("L'origine è vuota e la destinazione contiene dati: forse sono scambiate. Se è quello che vuoi, aggiungi --anche-vuoto.",
                     "The source is empty and the destination contains data: they may be swapped. If this is what you want, add --anche-vuoto.")
    if not opz.conferma:
        raise Errore("Manca la conferma: tutto ciò che c'è sulla destinazione verrà cancellato. Aggiungi --conferma.",
                     "Confirmation missing: everything on the destination will be erased. Add --conferma.")
    lavoro = tempfile.mkdtemp(prefix="uclone-lavoro-")
    c = Copia(opz, lavoro)
    grande_o, grande_d = dimensione(orig), dimensione(dest)
    esito = {"diversi": 0, "file": {}, "cresciute": [], "avvio": []}
    tab = None if partizione else leggi_tabella(orig)

    if partizione or (opz.modo == "settori" and not opz.solo) or not tab or not tab.get("partitions"):
        if grande_d < grande_o:
            raise Errore("La destinazione è più piccola: per questa copia deve essere almeno uguale.",
                         "The destination is smaller: this copy needs it at least as large.")
        fs = lsblk(orig)[0]["fstype"]
        passo("Leggo l'origine", "Reading the source")
        dom = dominio(orig, fs, lavoro, "tutto") if opz.modo != "settori" and (partizione or not tab) else None
        c.totale = sum(n for _, n, s in leggi_mappa(dom) if s == "+") if dom else grande_o
        passo("Copio tutto", "Copying everything")
        esegui("wipefs", "-a", "-f", dest)
        mappa, male = c.zona(orig, dest, "tutto", c.totale, dom)
        esegui("sync")
        if opz.verifica:
            passo("Controllo la copia", "Checking the copy")
            esito["diversi"] = confronta(orig, dest, mappa, dom)
        if not partizione:
            if tab and tab["label"] == "gpt" and grande_d > grande_o:
                esegui("sgdisk", "-e", dest, ok=None)
            rileggi(dest)
            nuova = leggi_tabella(dest) or {}
            parti = [{**p, "dest": p["node"]} for p in nuova.get("partitions", [])]
            for p in parti:
                a, b = p["start"] * opz.settore, (p["start"] + p["size"]) * opz.settore
                suoi = [(max(i, a) - a, min(i + n, b) - max(i, a)) for i, n in male if i < b and i + n > a]
                if suoi:
                    esito["file"][p["dest"]] = file_colpiti(p["dest"], p["fs"], suoi, opz.settore)
            if opz.avviabile:
                passo("Sistemo l'avvio", "Fixing the boot")
                esito["avvio"] = ripara_avvio(dest, parti, orig)
        elif male:
            esito["file"][dest] = file_colpiti(dest, fs, male, opz.settore)
        elif opz.adatta and grande_d > grande_o and fs in CRESCE:
            passo("Allargo il file system", "Growing the file system")
            ridimensiona(dest, fs)
    else:
        if opz.solo:
            volute = {int(n) for n in opz.solo.split(",")}
            logiche = any(n >= 5 for n in volute) and tab["label"] == "dos"
            tab["partitions"] = [p for p in tab["partitions"] if p["n"] in volute or (logiche and p["type"] in ESTESE)]
            if not tab["partitions"]:
                raise Errore("Nessuna partizione scelta.", "No partition chosen.")
        parti = pianifica(tab, grande_d // opz.settore, opz.settore, opz.adatta)
        lavori = [p for p in parti if p["type"] not in ESTESE]
        if len(lavori) and max(p["nuovo_start"] + p["nuovo_size"] for p in lavori) * opz.settore > grande_d:
            raise Errore("Le partizioni non entrano nel nuovo disco: attiva «Adatta le partizioni».",
                         "The partitions do not fit on the new disk: turn on \"Fit partitions\".")
        passo("Leggo quali blocchi sono usati", "Reading which blocks are used")
        for p in lavori:
            p["dom"] = dominio(p["node"], p["fs"], lavoro, f"p{p['n']}") if p["fs"] != "swap" and opz.modo == "usato" else None
            tutti = p["size"] * opz.settore
            p["taglio"] = min(p["size"], p["nuovo_size"]) * opz.settore
            p["byte"] = 0 if p["fs"] == "swap" else \
                sum(min(n, max(p["taglio"] - i, 0)) for i, n, s in leggi_mappa(p["dom"]) if s == "+") if p["dom"] else min(tutti, p["taglio"])
        c.totale = sum(p["byte"] for p in lavori)
        passo("Creo le partizioni", "Creating the partitions")
        scrivi_tabella(tab, parti, dest, opz.nuovi_id)
        # Codice di avvio: 440 byte dell'MBR e, senza GPT, lo spazio prima della prima partizione (GRUB lo usa).
        # Un settore illeggibile qui non deve fermare tutto.
        with open(orig, "rb", buffering=0) as f, open(dest, "r+b", buffering=0) as g:
            try:
                testa, vecchia = f.read(4096), g.read(4096)
                g.seek(0)
                g.write(testa[:440] + vecchia[440:512] + (testa[512:] if tab["label"] == "dos" else vecchia[512:]))
                if tab["label"] == "dos":
                    fine = min(min(p["start"] for p in parti) * opz.settore, 2 * MIB)
                    g.write(f.read(fine - 4096)) if fine > 4096 else None
            except OSError:
                avviso("Il codice di avvio del disco non si legge del tutto.", "The disk boot code is not fully readable.")
        for p in lavori:
            nome = f"p{p['n']}"
            if p["fs"] == "swap":
                u = lsblk(p["node"])[0]
                esegui("mkswap", *(["-U", u["uuid"]] if u["uuid"] else []), *(["-L", u["label"]] if u["label"] else []), p["dest"])
                continue
            passo(f"Copio la partizione {p['n']} ({p['fs'] or '?'})", f"Copying partition {p['n']} ({p['fs'] or '?'})")
            limite = p["taglio"] if p["nuovo_size"] < p["size"] else None
            p["mappa"], p["male"] = c.zona(p["node"], p["dest"], nome, p["byte"], p["dom"], limite)
            esegui("sync")
            if p["fs"] == "ntfs" and not limite:
                copia_ultimo_settore(p["node"], p["dest"], p["size"] * opz.settore, opz.settore)
            if opz.verifica:
                passo(f"Controllo la partizione {p['n']}", f"Checking partition {p['n']}")
                esito["diversi"] += confronta(p["node"], p["dest"], p["mappa"], p["dom"], limite)
            if limite:
                passo(f"Restringo la partizione {p['n']}", f"Shrinking partition {p['n']}")
                restringi(p, opz, lavoro)
            if p["male"] and not limite:
                esito["file"][p["dest"]] = file_colpiti(p["dest"], p["fs"], p["male"], opz.settore)
            if p["nuovo_size"] > p["size"]:
                passo(f"Allargo la partizione {p['n']}", f"Growing partition {p['n']}")
                try:
                    ridimensiona(p["dest"], p["fs"])
                    esito["cresciute"].append(p["dest"])
                except Errore as e:
                    avviso(f"{p['dest']}: copiata, ma il file system resta della misura originale ({e}).",
                           f"{p['dest']}: copied, but its file system keeps the original size ({e}).")
            if p["nuovo_start"] != p["start"] and p["fs"] in ("ntfs", "vfat"):
                correggi_inizio(p["dest"], p["fs"], p["nuovo_start"])
        esegui("sync")
        if opz.avviabile:
            passo("Sistemo l'avvio", "Fixing the boot")
            esito["avvio"] = ripara_avvio(dest, lavori, orig)
    esegui("sync")
    shutil.rmtree(lavoro, ignore_errors=True)
    if opz.verifica and esito["diversi"]:
        raise Errore(f"Controllo fallito: {esito['diversi']} byte diversi dall'origine. Non usare il clone.",
                     f"Check failed: {esito['diversi']} bytes differ from the source. Do not use the clone.")
    if not opz.nuovi_id and not opz.immagine:
        avviso("Prima di riavviare scollega uno dei due dischi: hanno gli stessi identificativi.",
               "Unplug one of the two disks before restarting: they share the same identifiers.")
    emetti("fine", copiati=c.fatti, saltati=c.saltati, secondi=int(time.time() - c.inizio), verificato=opz.verifica, **esito)


# ---------------------------------------------------------------- immagini, luoghi e dettagli

SCRIVIBILI = ("ntfs", "exfat", "ext2", "ext3", "ext4", "btrfs", "xfs", "vfat")


class Luogo:
    """Una partizione (/dev/...) o una cartella di rete (//server/cartella) montata per la durata del blocco."""

    def __init__(self, dove, scrivi):
        self.dove, self.scrivi = dove, scrivi

    def __enter__(self):
        if self.dove.startswith("/dev/"):
            fs = lsblk(self.dove)[0]["fstype"]
            self.m = Montata(self.dove, fs, self.scrivi)
            punto = self.m.__enter__() if fs in SCRIVIBILI else None
        else:
            collega_rete()
            self.m = Montata(self.dove, "cifs", self.scrivi)
            self.m.punto = punto = tempfile.mkdtemp(prefix="uclone-")
            chiavi = tempfile.NamedTemporaryFile("w", delete=False)
            with chiavi:   # la password passa da un file leggibile solo da root, mai dalla riga di comando
                chiavi.write(f"username={os.environ.get('UCLONE_UTENTE') or 'guest'}\npassword={os.environ.get('UCLONE_PASSWORD', '')}\n")
            try:
                if not prova("mount", "-t", "cifs", "-o", f"credentials={chiavi.name}," + ("rw" if self.scrivi else "ro"), self.dove, punto):
                    punto = None
            finally:
                os.unlink(chiavi.name)
        if not punto:
            self.m.__exit__()
            raise Errore(f"Non riesco ad aprire {self.dove}" + (" in scrittura." if self.scrivi else "."),
                         f"Cannot open {self.dove}" + (" for writing." if self.scrivi else "."))
        return punto

    def __exit__(self, *_):
        self.m.__exit__()


class Immagine:
    """Un file qcow2 visto come un disco vero, /dev/nbdN, per la durata del blocco."""

    def __init__(self, file, scrivi):
        self.file, self.scrivi = file, scrivi

    def __enter__(self):
        prova("modprobe", "nbd", "max_part=63")
        libero = next((n for n in sorted(os.listdir("/sys/block")) if n.startswith("nbd") and not os.path.exists(f"/sys/block/{n}/pid")), None)
        if not libero:
            raise Errore("Il modulo per le immagini non è disponibile.", "The image module is not available.")
        self.dev = "/dev/" + libero
        esegui("qemu-nbd", "-c", self.dev, "-f", "qcow2", *(["--discard=unmap", "--detect-zeroes=unmap"] if self.scrivi else ["-r"]), self.file)
        for _ in range(50):
            if int(open(f"/sys/block/{libero}/size").read()):
                break
            time.sleep(0.1)
        prova("udevadm", "settle", "--timeout=10")
        return self.dev

    def __exit__(self, *_):
        esegui("sync")
        esegui("qemu-nbd", "-d", self.dev, ok=None)


def crea_immagine(orig, luogo, nome, opz):
    if not re.fullmatch(r"[\w .()-]{1,100}", nome) or nome.startswith("."):
        raise Errore("Il nome del file non è valido.", "The file name is not valid.")
    disco = lsblk(orig)[0]
    if luogo.startswith("/dev/") and (lsblk(luogo)[0]["pkname"] or "") == disco["name"]:
        raise Errore("Salva l'immagine su un disco diverso da quello che copi.", "Save the image on a disk other than the one you copy.")
    with Luogo(luogo, True) as punto:
        file = os.path.join(punto, nome if nome.endswith(".qcow2") else nome + ".qcow2")
        if os.path.exists(file):
            raise Errore("Esiste già un file con questo nome.", "A file with this name already exists.")
        opz.adatta = opz.avviabile = opz.nuovi_id = False
        opz.immagine = opz.conferma = True
        try:
            esegui("qemu-img", "create", "-q", "-f", "qcow2", file, dimensione(orig))
            with Immagine(file, True) as dev:
                clona(orig, dev, opz)
        except BaseException:
            if os.path.exists(file):
                os.unlink(file)   # un'immagine a metà sembrerebbe buona
            raise


def ripristina_immagine(luogo, file, dest, opz):
    with Luogo(luogo, False) as punto:
        intero = os.path.realpath(os.path.join(punto, file))
        if not intero.startswith(os.path.realpath(punto) + "/"):
            raise Errore("Il file non è in quella cartella.", "The file is not in that folder.")
        with Immagine(intero, False) as dev:
            opz.immagine = True
            clona(dev, dest, opz)


def luoghi(rete):
    """Dove si può salvare, quanto spazio c'è e quali immagini ci sono già."""
    avvio, elenco = disco_di_avvio(), []
    dove = [rete] if rete else []
    if not rete:
        for d in lsblk():
            if d["type"] != "disk" or d["path"] == avvio or d["name"].startswith("nbd"):
                continue
            for p in [d] + d.get("children", []):
                if p["fstype"] in SCRIVIBILI and int(p["size"]) > 200 * MIB and not montati(p):
                    dove.append(p)
    for p in dove:
        dev = p if rete else p["path"]
        try:
            with Luogo(dev, False) as punto:
                s = os.statvfs(punto)
                immagini = []
                for base, cartelle, file in os.walk(punto):
                    if base[len(punto):].count("/") >= 2:
                        cartelle[:] = []
                    for f in file:
                        if f.endswith(".qcow2"):
                            i = subprocess.run(["qemu-img", "info", "--output=json", os.path.join(base, f)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                            if i.returncode == 0:
                                j = json.loads(i.stdout)
                                immagini.append({"file": os.path.relpath(os.path.join(base, f), punto), "byte": j["virtual-size"], "occupa": j["actual-size"]})
                elenco.append({"dev": dev, "nome": None if rete else p["label"], "fs": "cifs" if rete else p["fstype"],
                               "byte": s.f_blocks * s.f_frsize, "liberi": s.f_bavail * s.f_frsize, "immagini": immagini})
        except Errore:
            if rete:
                raise
    emetti("luoghi", luoghi=elenco)


def salva_rapporto(dove):
    with Luogo(dove, True) as punto:
        nome = time.strftime("UniversalClone-%Y%m%d-%H%M%S.txt")
        with open(os.path.join(punto, nome), "w", encoding="utf-8") as f:
            f.write(sys.stdin.read())
    emetti("salvato", testo=t(f"Rapporto salvato: {nome}", f"Report saved: {nome}"))


def collega_rete():
    """Chiede un indirizzo alla rete via cavo, se il computer non ne ha già uno."""
    if esegui("ip", "-4", "-o", "addr", "show", "scope", "global", ok=None).strip():
        return
    schede = [n for n in os.listdir("/sys/class/net") if n != "lo" and os.path.exists(f"/sys/class/net/{n}/device")]
    for n in schede:
        prova("ip", "link", "set", n, "up")
    if schede:
        prova("timeout", "25", "dhclient", "-1", *schede)


def dettagli(disco):
    """Spazio usato e sistema di ogni partizione, montandola in sola lettura senza toccarla."""
    for p in lsblk(disco)[0].get("children", []):
        if p["type"] != "part" or p["fstype"] not in SCRIVIBILI + ("hfsplus", "f2fs") or montati(p):
            continue
        with Montata(p["path"], p["fstype"], False) as m:
            if not m:
                continue
            s, sistema = os.statvfs(m), None
            if _cerca(m, "Windows", "System32", "config"):
                sistema = "Windows"
            elif _cerca(m, "System", "Library", "CoreServices"):
                sistema = "macOS"
            else:
                for r in ("etc/os-release", "@/etc/os-release", "root/etc/os-release", "usr/lib/os-release"):
                    f = os.path.join(m, r)
                    if os.path.isfile(f) and not os.path.islink(f):
                        g = re.search(r'^PRETTY_NAME="?([^"\n]+)', open(f, errors="replace").read(), re.M)
                        sistema = g.group(1) if g else "Linux"
                        break
                    if os.path.islink(f):
                        sistema = "Linux"
            emetti("dettaglio", dev=p["path"], usati=(s.f_blocks - s.f_bfree) * s.f_frsize, sistema=sistema)


def opzioni_copia(k):
    k.add_argument("--errori", choices=("ignora", "riprova", "fermati"), default="ignora")
    k.add_argument("--modo", choices=("usato", "settori"), default="usato")
    k.add_argument("--no-adatta", dest="adatta", action="store_false")
    k.add_argument("--no-avviabile", dest="avviabile", action="store_false")
    k.add_argument("--no-verifica", dest="verifica", action="store_false")
    k.add_argument("--nuovi-id", action="store_true")
    k.add_argument("--solo", help="numeri delle partizioni da copiare, separati da virgole")
    k.add_argument("--conferma", action="store_true")
    k.add_argument("--anche-vuoto", action="store_true", help="copia un'origine vuota sopra una destinazione con dati")
    k.set_defaults(immagine=False)


def principale():
    global LINGUA
    a = argparse.ArgumentParser(description="Universal Clone by wolmuti (BETA)")
    a.add_argument("--lingua", choices=("it", "en"), default="it")
    s = a.add_subparsers(dest="comando", required=True)
    s.add_parser("dischi")
    k = s.add_parser("clona")
    k.add_argument("origine")
    k.add_argument("destinazione")
    opzioni_copia(k)
    k = s.add_parser("crea", help="copia un disco in un file immagine")
    k.add_argument("origine")
    k.add_argument("luogo")
    k.add_argument("nome")
    opzioni_copia(k)
    k = s.add_parser("ripristina", help="scrive un'immagine su un disco")
    k.add_argument("luogo")
    k.add_argument("file")
    k.add_argument("destinazione")
    opzioni_copia(k)
    k = s.add_parser("luoghi")
    k.add_argument("rete", nargs="?")
    k = s.add_parser("rapporto")
    k.add_argument("luogo")
    s.add_parser("collega", help="chiede un indirizzo alla rete via cavo")
    k = s.add_parser("dettagli")
    k.add_argument("disco")
    r = s.add_parser("ripara")
    r.add_argument("disco")
    o = a.parse_args()
    LINGUA = o.lingua
    if os.geteuid():
        raise Errore("Servono i permessi di amministratore.", "Administrator rights are needed.")
    if o.comando == "dischi":
        emetti("dischi", dischi=dischi())
    elif o.comando == "clona":
        clona(o.origine, o.destinazione, o)
    elif o.comando == "crea":
        crea_immagine(o.origine, o.luogo, o.nome, o)
    elif o.comando == "ripristina":
        ripristina_immagine(o.luogo, o.file, o.destinazione, o)
    elif o.comando == "luoghi":
        luoghi(o.rete)
    elif o.comando == "collega":
        collega_rete()
    elif o.comando == "rapporto":
        salva_rapporto(o.luogo)
    elif o.comando == "dettagli":
        dettagli(o.disco)
    else:
        tab = leggi_tabella(o.disco)
        if not tab:
            raise Errore("Nessuna tabella delle partizioni.", "No partition table.")
        ripara_avvio(o.disco, [{**p, "dest": p["node"]} for p in tab.get("partitions", [])])


if __name__ == "__main__":
    # Chi interrompe la copia manda SIGTERM: i blocchi "with" devono poter smontare tutto.
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        principale()
    except Errore as e:
        emetti("errore", testo=str(e))
        sys.exit(1)
    except OSError as e:
        emetti("errore", testo=t(f"Errore di lettura o scrittura: {e}", f"Read or write error: {e}"))
        sys.exit(1)
    except KeyboardInterrupt:
        emetti("errore", testo=t("Interrotto.", "Interrupted."))
        sys.exit(130)
