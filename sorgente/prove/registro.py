"""Prova la correzione dei driver di avvio su un registro di Windows finto. Uso: registro.py HIVE_VUOTO"""
import os, shutil, struct, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "../motore"))
import hivex, uclone
p = tempfile.mkdtemp(); f = p + "/Windows/System32/config"; os.makedirs(f); shutil.copy(sys.argv[1], f + "/SYSTEM")
h = hivex.Hivex(f + "/SYSTEM", write=True)
s = h.node_add_child(h.node_add_child(h.root(), "ControlSet001"), "Services")
for nome, avvio in (("stornvme", 3), ("storahci", 3), ("Spooler", 2)):
    n = h.node_add_child(s, nome); h.node_set_value(n, {"key": "Start", "t": 4, "value": struct.pack("<I", avvio)})
    h.node_set_value(h.node_add_child(n, "StartOverride"), {"key": "0", "t": 4, "value": struct.pack("<I", 3)})
h.commit(None)
assert uclone.ripara_windows(p)
h = hivex.Hivex(f + "/SYSTEM"); s = h.node_get_child(h.node_get_child(h.root(), "ControlSet001"), "Services")
for nome, avvio, resta in (("stornvme", 0, False), ("storahci", 0, False), ("Spooler", 2, True)):
    n = h.node_get_child(s, nome)
    assert h.value_dword(h.node_get_value(n, "Start")) == avvio and bool(h.node_get_child(n, "StartOverride")) == resta, nome
print("  ok   registro di Windows: driver NVMe e SATA attivi all'avvio, il resto intatto")
