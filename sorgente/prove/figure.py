"""Apre l'interfaccia con il finto motore e ne fotografa le pagine. Uso: figure.py CARTELLA [it|en] [LxA]"""
import os, sys
Q = os.path.dirname(os.path.realpath(__file__)); D = sys.argv[1]; L = sys.argv[2]; M = sys.argv[3] if len(sys.argv) > 3 else "1280x800"
os.environ["UCLONE_MOTORE"] = Q + "/motore_finto.py"; os.makedirs(D, exist_ok=True); sys.path.insert(0, Q + "/../motore"); sys.argv = ["x", L]
import grafica; from grafica import Gtk, GLib, Gdk
a = grafica.App(); w, h = map(int, M.split("x")); a.set_default_size(w, h); a.set_size_request(w, h); a.show_all()
def pausa(ms):
    m = GLib.MainLoop(); GLib.timeout_add(ms, m.quit); m.run()
def foto(n):
    pausa(500); g = a.get_window(); print(n, g.get_width(), g.get_height()); Gdk.pixbuf_get_from_window(g, 0, 0, w, h).savev(f"{D}/{n}.png", "png", [], [])
foto("condizioni"); a.accettato = True; a.cerca_dischi(); a.ridisegna(); pausa(1500); foto("vuota")
S = {d["dev"]: d for d in a.dischi}
a.scegli_o(S["/dev/sda"]); a.scegli_d(S["/dev/nvme0n1"]); foto("standard"); a.cambia_vista(); foto("avanzata"); a.cambia_tema(); foto("avanzata-scura"); a.cambia_vista(); foto("standard-scura"); a.cambia_tema()
a.chiedi_conferma(); foto("conferma"); a.chiudi()
a.scegli_o(S["/dev/nvme0n1"]); a.scegli_d(S["/dev/sda"]); a.chiedi_conferma(); foto("scambiati"); a.chiudi()
a.vai("crea"); pausa(700); a.scegli_o(S["/dev/nvme1n1"]); a.scegli_d(a.luoghi[0]); foto("crea"); a.chiedi_rete(); foto("rete"); a.chiudi()
a.vai("ripristina"); a.scegli_o(a.origini()[0]); a.scegli_d(S["/dev/nvme0n1"]); foto("ripristina"); a.vai("salute"); foto("salute"); a.vai("ripara"); foto("ripara")
a.vai("disco"); a.scegli_o(S["/dev/sda"]); a.scegli_d(S["/dev/nvme0n1"]); a.parti(); pausa(4500); foto("copia"); a.cambia_vista(); foto("copia-avanzata"); a.ferma(); pausa(600); foto("interrotta")
a.nuova(); a.cambia_vista(); pausa(900); S = {d["dev"]: d for d in a.dischi}; os.environ["FINTO"] = "1"; a.scegli_o(S["/dev/sda"]); a.scegli_d(S["/dev/nvme0n1"]); a.parti(); pausa(2500); foto("esito")
