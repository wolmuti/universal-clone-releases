#!/usr/bin/env python3
"""Universal Clone by wolmuti: modalità testo. Funziona su ogni schermo e anche da console seriale."""
import json, os, subprocess, sys

MOTORE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "uclone.py")
IT = True


def t(it, en):
    return it if IT else en


def scegli(domanda, voci, predefinita=1):
    print("\n" + domanda)
    for i, v in enumerate(voci, 1):
        print(f"  {i}) {v}")
    while True:
        r = input(f"[{predefinita}] > ").strip() or str(predefinita)
        if r.isdigit() and 1 <= int(r) <= len(voci):
            return int(r) - 1


def grande(b):
    for u in ("B", "kB", "MB", "GB"):
        if b < 1000:
            return f"{b:.0f} {u}"
        b /= 1000
    return f"{b:.1f} TB"


def descrivi(d):
    s = f"{d['modello'] or d['raid'] or '?'}  {grande(d['byte'])}  {(d['bus'] or d['raid'] or '').upper()}  {d['dev']}"
    fs = ", ".join(sorted({p["fs"] for p in d["partizioni"] if p["fs"]}))
    if fs:
        s += f"  ({fs})"
    if d["settori_danneggiati"]:
        s += "  ! " + t(f"{d['settori_danneggiati']} settori danneggiati", f"{d['settori_danneggiati']} bad sectors")
    if d["smart_buono"] is False:
        s += "  ! " + t("disco in guasto", "disk failing")
    return s


def righe(*args):
    p = subprocess.Popen([sys.executable, MOTORE, "--lingua", "it" if IT else "en", *args], stdout=subprocess.PIPE, text=True)
    for r in p.stdout:
        yield json.loads(r)


def clona():
    dischi = next(r for r in righe("dischi") if r["tipo"] == "dischi")["dischi"]
    dischi = [d for d in dischi if not d["avvio"]]
    if len(dischi) < 2:
        print(t("Servono almeno due dischi collegati.", "At least two connected disks are needed."))
        return
    o = dischi[scegli(t("Quale disco vuoi copiare?", "Which disk do you want to copy?"), [descrivi(d) for d in dischi])]
    altri = [d for d in dischi if d is not o and d["dev"] not in o["membri"]]
    if not altri:
        print(t("Nessun altro disco disponibile.", "No other disk available."))
        return
    d = altri[scegli(t("Su quale disco?", "Onto which disk?"), [descrivi(x) for x in altri])]
    e = ("ignora", "riprova", "fermati")[scegli(t("Se trovo settori danneggiati?", "If I find bad sectors?"), [
        t("Ignora e continua", "Ignore and continue"), t("Riprova 3 volte, poi continua", "Retry 3 times, then continue"),
        t("Fermati al primo errore", "Stop at the first error")])]
    m = ("usato", "settori")[scegli(t("Che cosa copio?", "What should I copy?"), [
        t("Solo lo spazio usato (veloce)", "Used space only (fast)"), t("Settore per settore", "Sector by sector")])]
    v = scegli(t("Controllo la copia alla fine?", "Check the copy at the end?"), [t("Sì", "Yes"), "No"])
    vuoto = lambda x: not x["partizioni"] and not x["fs"]
    if vuoto(o) and not vuoto(d):
        print("\n" + t("FERMO: il disco da copiare è VUOTO e quello di destinazione contiene dati. Forse li hai scambiati.",
                       "STOP: the disk to copy is EMPTY and the destination contains data. You may have swapped them."))
        if scegli(t("Che cosa faccio?", "What should I do?"), [t("Torna al menu", "Back to the menu"), t("Copia lo stesso", "Copy anyway")]) == 0:
            return
    parola = t("CANCELLA", "ERASE")
    print("\n" + t("ATTENZIONE: tutto ciò che c'è su questo disco verrà cancellato:", "WARNING: everything on this disk will be erased:"))
    print("  " + descrivi(d))
    if input(t(f"Scrivi {parola} per partire: ", f"Type {parola} to start: ")).strip() != parola:
        print(t("Annullato.", "Cancelled."))
        return
    args = ["clona", o["dev"], d["dev"], "--errori", e, "--modo", m, "--conferma", "--anche-vuoto"] + (["--no-verifica"] if v else [])
    for r in righe(*args):
        if r["tipo"] == "avanzamento":
            if r["totale"]:
                print(f"\r  {100 * r['fatti'] // r['totale']:3d}%  {grande(r['fatti'])} / {grande(r['totale'])}  {grande(r['velocita'])}/s  "
                      + t("saltati", "skipped") + f" {r['saltati']}   ", end="", flush=True)
        elif r["tipo"] == "controllo":
            print(f"\r  {100 * r['fatti'] // max(r['totale'], 1):3d}%   ", end="", flush=True)
        elif r["tipo"] == "passo":
            print("\n- " + r["testo"])
        elif r["tipo"] in ("avviso", "errore"):
            print("\n! " + r["testo"])
        elif r["tipo"] == "fine":
            print("\n" + t("Clone finito.", "Clone finished.") + (" " + t("Copia controllata: identica.", "Copy checked: identical.") if r["verificato"] else ""))
            if r["saltati"]:
                print(t(f"Settori illeggibili saltati: {r['saltati']}. File colpiti:", f"Unreadable sectors skipped: {r['saltati']}. Affected files:"))
                for dev, nomi in r["file"].items():
                    for n in nomi or [t("nessuno riconosciuto", "none identified")]:
                        print(f"  {dev}: {n}")


def ripara():
    dischi = [d for d in next(r for r in righe("dischi") if r["tipo"] == "dischi")["dischi"] if not d["avvio"]]
    if not dischi:
        print(t("Nessun disco trovato.", "No disk found."))
        return
    d = dischi[scegli(t("Su quale disco sistemo l'avvio?", "Which disk needs its boot fixed?"), [descrivi(x) for x in dischi])]
    for r in righe("ripara", d["dev"]):
        print("  " + (r.get("testo") or t("Avvio sistemato: ", "Boot fixed: ") + (", ".join(r["trovati"]) or t("nessun sistema trovato", "no system found"))))


def principale():
    global IT
    if "--lingua" in sys.argv:
        IT = sys.argv[sys.argv.index("--lingua") + 1] == "it"
    print("\nUniversal Clone by wolmuti - BETA")
    print(t("Versione di prova gratuita, senza garanzie. Prima di clonare fai una copia dei dati importanti.",
            "Free test version, without warranty. Back up important data before cloning."))
    while True:
        s = scegli(t("Per continuare devi accettare le condizioni d'uso, comprese le clausole del punto 13.", "To continue you must accept the terms of use, including the clauses in section 13."),
                   [t("Accetto", "I accept"), t("Leggi le condizioni", "Read the terms"), t("English", "Italiano"), t("Spegni", "Shut down")])
        if s == 0:
            break
        if s == 1:
            subprocess.run(["more", next(f for d in ("legal", "../legal") for f in [os.path.join(os.path.dirname(MOTORE), d, t("CONDIZIONI-IT.txt", "CONDITIONS-EN.txt"))] if os.path.exists(f))])
        elif s == 2:
            IT = not IT
        else:
            subprocess.run(["systemctl", "poweroff"])
            return
    while True:
        s = scegli(t("Che cosa vuoi fare?", "What do you want to do?"), [
            t("Clona un disco", "Clone a disk"), t("Ripara l'avvio", "Fix the boot"), t("English", "Italiano"),
            t("Riavvia", "Restart"), t("Spegni", "Shut down")])
        if s == 2:
            IT = not IT
        elif s > 2:
            subprocess.run(["systemctl", "reboot" if s == 3 else "poweroff"])
            return
        else:
            (clona, ripara)[s]()


if __name__ == "__main__":
    try:
        principale()
    except (KeyboardInterrupt, EOFError):
        print()
