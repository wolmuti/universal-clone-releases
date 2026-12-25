"""Prova il confronto finale: tratti sparsi, un byte cambiato dentro e uno fuori dai tratti copiati."""
import os, random, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "../motore"))
import uclone
os.chdir(tempfile.mkdtemp(dir="/var/tmp")); random.seed(1)
d = bytearray(os.urandom(40 * uclone.MIB)); open("a", "wb").write(d)
z, i = [], 0
while i < len(d) // 512:
    n = random.choice((1, 8, 64, 300, 3000)); n = min(n, len(d) // 512 - i)
    z.append((i * 512, n * 512, random.choice("+?"))); i += n
open("m", "w").write("0 + 1\n" + "".join(f"{a:#x} {b:#x} {s}\n" for a, b, s in z))
def prova(cambia):
    e = bytearray(d)
    for x in cambia: e[x] ^= 1
    open("b", "wb").write(e); return uclone.confronta("a", "b", "m", None)
uclone.emetti = lambda *a, **k: None
assert prova([]) == 0
assert prova([a for a, b, s in z if s == "?"]) == 0
for a, b, s in z:
    if s == "+": ultimo = a + b - 1
assert prova([ultimo]) > 0 and all(prova([a + b // 2]) > 0 for a, b, s in random.sample([k for k in z if k[2] == "+"], 6))
print("  ok   confronto finale")
