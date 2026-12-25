#!/usr/bin/env python3
"""Finto motore con dischi d'esempio, per vedere l'interfaccia (e fare le figure del manuale) senza dischi veri."""
import json, os, sys, tempfile, time
G = 10 ** 9
def e(tipo, **d): print(json.dumps({"tipo": tipo, **d}), flush=True)
def parte(dev, n, fs, nome, byte, efi=False): return {"dev": f"{dev}{'p' if dev[-1].isdigit() else ''}{n}", "n": n, "fs": fs, "nome": nome, "byte": int(byte), "efi": efi}
def disco(dev, modello, bus, byte, parti, raid=None, membri=(), **sm):
    s = {"buono": True, "settori": 0, "ore": 4100, "gradi": 34, "usura": None, **sm}
    return {"dev": dev, "modello": modello, "seriale": "ESEMPIO" + dev[-1], "bus": bus, "raid": raid, "membri": list(membri), "byte": int(byte), "settore": 512, "tabella": "gpt" if parti else None, "fs": None,
            "smart": {} if raid else s, "smart_buono": None if raid else s["buono"], "settori_danneggiati": None if raid else s["settori"], "avvio": False, "in_uso": False, "partizioni": parti}
D = [disco("/dev/sda", "TOSHIBA DT01ACA100", "sata", 1000 * G, [parte("/dev/sda", 1, "vfat", None, .1 * G, True), parte("/dev/sda", 2, "ntfs", "Windows", 920 * G), parte("/dev/sda", 3, "ntfs", "Recovery", .75 * G)], settori=48, ore=31250),
     disco("/dev/nvme0n1", "WD Black SN770 1TB", "nvme", 1000 * G, [], usura=1, ore=12), disco("/dev/nvme1n1", "Samsung SSD 980 500GB", "nvme", 500 * G, [parte("/dev/nvme1n1", 1, "vfat", None, .5 * G, True), parte("/dev/nvme1n1", 2, "ext4", None, 499 * G)], usura=4),
     disco("/dev/sdd", "SanDisk Extreme", "usb", 2000 * G, [parte("/dev/sdd", 1, "exfat", "COPIE", 2000 * G)]), disco("/dev/md0", "", None, 2000 * G, [parte("/dev/md0", 1, "LVM2_member", None, 2000 * G)], "raid1", ["/dev/sdb", "/dev/sdc"])]
a = [x for x in sys.argv[1:] if x not in ("--lingua", "it", "en")]; it = "it" in sys.argv[1:3]
if a[0] == "dischi": e("dischi", dischi=D)
elif a[0] == "dettagli":
    for dev, u, s in (("/dev/sda1", .03, None), ("/dev/sda2", 412, "Windows"), ("/dev/sda3", .61, None), ("/dev/nvme1n1p1", .04, None), ("/dev/nvme1n1p2", 96, "Ubuntu 24.04 LTS"), ("/dev/sdd1", 310, None)):
        if dev.startswith(a[1]): e("dettaglio", dev=dev, usati=int(u * G), sistema=s)
elif a[0] == "luoghi": e("luoghi", luoghi=[{"dev": "/dev/sdd1", "nome": "COPIE", "fs": "exfat", "byte": 2000 * G, "liberi": 1690 * G, "immagini": [{"file": "PC ufficio 2026-12-20.qcow2", "byte": 500 * G, "occupa": 88 * G}]}])
elif a[0] == "rapporto": e("salvato", testo="UniversalClone-20261225.txt")
elif a[0] == "ripara": e("avvio", trovati=["EFI", "Windows"])
else:
    T = tempfile.mkdtemp(); tot = 412 * G; B = 920 * G; F = float(os.environ.get("FINTO", ".63"))
    P = (lambda i, n: e("passo", testo=i if it else n))
    P("Leggo quali blocchi sono usati", "Reading which blocks are used"); P("Creo le partizioni", "Creating the partitions"); P("Copio la partizione 1 (vfat)", "Copying partition 1 (vfat)"); P("Controllo la partizione 1", "Checking partition 1"); P("Copio la partizione 2 (ntfs)", "Copying partition 2 (ntfs)")
    open(T + "/d", "w").write(f"0 + 1\n0 {int(.55*B)} +\n{int(.55*B)} {int(.25*B)} ?\n{int(.8*B)} {int(.1*B)} +\n{int(.9*B)} {int(.1*B)} ?\n")
    x = int(B * .41); g = int(B * .003); open(T + "/m", "w").write(f"0 + 1\n0 {int(B*.12)} +\n{int(B*.12)} {g} -\n{int(B*.12)+g} {int(B*.15)} +\n{int(B*.27)+g} {g*2} -\n{int(B*.27)+3*g} {x-int(B*.27)} +\n{x+3*g} {B-x-3*g} ?\n")
    for i in range(30):
        e("avanzamento", zona="p2", fatti=int(tot * F) + i * 142 * 10 ** 6, totale=tot, velocita=142000000, mappa=T + "/m", dominio=T + "/d", byte=B, restano=1080, saltati=31); time.sleep(1 if F < 1 else .02)
    e("avviso", testo="Prima di riavviare scollega uno dei due dischi: hanno gli stessi identificativi." if it else "Unplug one of the two disks before restarting: they share the same identifiers.")
    e("fine", copiati=tot, saltati=31, secondi=2950, verificato=True, diversi=0, file={"/dev/nvme0n1p2": ["/Users/Anna/Pictures/mare 2019.jpg", "/Windows/Temp/~df8a.tmp"]}, cresciute=[], avvio=["EFI", "Windows"])
