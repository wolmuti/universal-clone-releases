"""Divide la ISO in parti da 90 MB (GitHub accetta file fino a 100 MB), ne scrive le impronte in universal-clone.php e rigenera il file da importare in Code Snippets.
Uso: impronte.py ISO CARTELLA_PARTI"""
import hashlib, json, os, re, sys, time
Q = os.path.dirname(os.path.realpath(__file__)); iso, dove = sys.argv[1:3]; MB90 = 90 * 1024 * 1024
os.makedirs(dove, exist_ok=True); sha = []
with open(iso, "rb") as f:
    while b := f.read(MB90):
        sha.append(hashlib.sha256(b).hexdigest()); open(f"{dove}/{os.path.basename(iso)}.{len(sha):03d}", "wb").write(b)
p = Q + "/universal-clone.php"; s = open(p).read()
s, n = re.subn(r"'byte' => \d+, 'sha256' => \[.*?\]\]", lambda m: f"'byte' => {os.path.getsize(iso)}, 'sha256' => [\n" + "".join(f"\t\t\t'{x}',\n" for x in sha) + "\t\t\t]]", s, flags=re.S)
assert n == 1; open(p, "w").write(s)
json.dump({"generator": "Code Snippets v4.2.0", "date_created": time.strftime("%Y-%m-%d %H:%M"), "snippets": [{"name": "Universal Clone su wolmuti.com",
    "desc": "Pubblica Universal Clone (voce, pagine italiana e inglese, scheda nelle home) e fornisce il download della ISO. Lasciare attivo.",
    "code": s.removeprefix("<?php\n"), "tags": ["wolmuti"], "scope": "global", "priority": 10}]}, open(Q + "/universal-clone.code-snippets.json", "w"), ensure_ascii=False, indent=1)
