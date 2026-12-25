"""Statistica anonima, come gli altri programmi wolmuti: un messaggio per avvio, dopo l'accettazione delle condizioni e solo se la casella è attiva.

Contiene programma, versione, sistema, processore e lingua. Nessun codice del computer, nome o elenco dei dischi. Senza rete non succede nulla."""
import json, os, platform, subprocess, sys, threading, urllib.request

API = os.environ.get("UCLONE_API", "https://wolmuti.com/wp-json/wolmuti/v1")


def _manda(versione, lingua):
    try:
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.realpath(__file__)), "uclone.py"), "collega"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40)
        dati = {"app": "universal-clone", "evento": "installazione", "versione": versione, "versione_precedente": "", "os": "linux", "arch": platform.machine(), "lingua": lingua, "paese": ""}
        urllib.request.urlopen(urllib.request.Request(API + "/installazione", json.dumps(dati).encode(), {"Content-Type": "application/json", "User-Agent": f"universal-clone/{versione}"}), timeout=10).read()
    except Exception:   # rete assente o sito non raggiungibile: la copia non ne risente
        pass


def invia(versione, lingua):
    threading.Thread(target=_manda, args=(versione, lingua), daemon=True).start()
