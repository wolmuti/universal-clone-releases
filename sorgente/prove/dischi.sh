#!/bin/bash
# Prove del motore su dischi finti (loop). Da root. Uso: dischi.sh [caso...]
set -u
QUI=$(cd "$(dirname "$0")" && pwd); M="$QUI/../motore/uclone.py"; export UCLONE_PROVE=1
T=$(mktemp -d ${TMPDIR:-/var/tmp}/uc-prove.XXXX); LOOPS=(); ESITO=0
pulisci() { for l in "${LOOPS[@]}"; do losetup -d "$l" 2>/dev/null; done; rm -rf "$T"; }
trap pulisci EXIT
command -v sfdisk mkntfs partclone.ntfs ddrescue >/dev/null || { echo "mancano dei programmi"; exit 2; }
tabella() { sfdisk -q "$1"; sync; partx -u "$1" 2>/dev/null; udevadm settle; sleep 1; }
crea() { truncate -s "$2" "$T/$1"; L=$(losetup -fP --show "$T/$1"); LOOPS+=("$L"); }
ok() { if "${@:2}" >/dev/null 2>&1; then echo "  ok   $1"; else echo "  NO   $1"; ESITO=1; fi; }
riempi() { mkdir -p "$T/m"; mount $3 "$1" "$T/m" && { head -c "$2" /dev/urandom > "$T/m/dati.bin"; mkdir -p "$T/m/cartella è"; echo ciao > "$T/m/cartella è/nota.txt"; (cd "$T/m" && sha256sum dati.bin) > "$T/$(basename "$1").sha"; umount "$T/m"; }; }
uguale() { mount -o ro $3 "$1" "$T/m" && (cd "$T/m" && sha256sum -c "$T/$(basename "$2").sha" && grep -q ciao "cartella è/nota.txt"); local r=$?; umount "$T/m"; return $r; }
byte() { blockdev --getsize64 "$1"; }

gpt() { echo "== GPT con EFI, NTFS, ext4, xfs, btrfs, swap verso un disco più grande"
  crea a 1500M; A=$L; crea b 2G; B=$L
  tabella "$A" <<X
label: gpt
size=64M, type=uefi, name="EFI"
size=330M, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Dati Windows"
size=300M, type=linux
size=310M, type=linux
size=300M, type=linux
size=60M, type=swap
size=60M, type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC, name="Recovery", attrs="RequiredPartition GUID:63"
X
  mkfs.vfat -F32 "${A}p1" >/dev/null; mkntfs -qQ "${A}p2" >/dev/null; mkfs.ext4 -q "${A}p3"; mkfs.xfs -q "${A}p4"; mkfs.btrfs -q "${A}p5"; mkswap "${A}p6" >/dev/null; mkntfs -qQ "${A}p7" >/dev/null
  riempi "${A}p1" 5M ""; riempi "${A}p2" 90M "-t ntfs-3g"; riempi "${A}p3" 60M ""; riempi "${A}p4" 30M ""; riempi "${A}p5" 30M ""; riempi "${A}p7" 5M "-t ntfs-3g"
  P=$(sha256sum < "$T/a"); python3 "$M" clona "$A" "$B" --conferma > "$T/log"; ok "clonazione riuscita" test $? = 0
  grep -vE '"avanzamento"|"passo"' "$T/log"
  ok "origine non toccata" test "$(sha256sum < "$T/a")" = "$P"
  ok "FAT" uguale "${B}p1" "${A}p1" ""; ok "NTFS" uguale "${B}p2" "${A}p2" "-t ntfs-3g"; ok "ext4" uguale "${B}p3" "${A}p3" ""
  ok "xfs" uguale "${B}p4" "${A}p4" "-o nouuid"; ok "NTFS di ripristino spostata" uguale "${B}p7" "${A}p7" "-t ntfs-3g"
  ok "NTFS origine integra" ntfsfix -n "${A}p2"; losetup -d "$A"; ok "btrfs" uguale "${B}p5" "${A}p5" ""
  ok "NTFS allargata" test "$(byte "${B}p2")" -gt 700000000; ok "tabella valida" sgdisk -v "$B"
  ntfsfix -n "${B}p2" | tail -4; ok "chkdsk di ntfs" ntfsfix -n "${B}p2"; ok "e2fsck" e2fsck -fn "${B}p3"; ok "fsck.vfat" fsck.vfat -n "${B}p1"
  ok "NTFS spostata integra, con la copia del settore di avvio" ntfsfix -n "${B}p7"
  ok "inizio scritto in NTFS spostata" test "$(od -An -tu4 -j28 -N4 "${B}p7" | tr -d ' ')" = "$(cat /sys/class/block/$(basename "$B")p7/start)"; }

mbr() { echo "== MBR con partizione logica, settore per settore e per spazio usato"
  crea c 310M; A=$L; crea d 600M; B=$L; crea e 600M; C=$L
  printf 'label: dos\nstart=2048,size=100M,type=c,bootable\nsize=200M,type=5\n5 : size=180M,type=83\n' | tabella "$A"
  mkfs.vfat "${A}p1" >/dev/null; mkfs.ext4 -q "${A}p5"; riempi "${A}p1" 9M ""; riempi "${A}p5" 60M ""
  printf CODICEAVVIO | dd of="$A" conv=notrunc 2>/dev/null; printf GRUBCORE | dd of="$A" bs=512 seek=20 conv=notrunc 2>/dev/null
  python3 "$M" clona "$A" "$B" --conferma > "$T/log"; ok "clonazione per spazio usato" test $? = 0; grep -E 'errore|fine' "$T/log"
  python3 "$M" clona "$A" "$C" --conferma --modo settori > "$T/log"; ok "clonazione per settori" test $? = 0; grep -E 'errore|fine' "$T/log"
  for X in "$B" "$C"; do ok "codice di avvio" test "$(head -c 11 "$X")" = CODICEAVVIO; ok "spazio di GRUB" test "$(dd if="$X" bs=512 skip=20 count=1 2>/dev/null | head -c 8)" = GRUBCORE
    ok "FAT" uguale "${X}p1" "${A}p1" ""; ok "ext4 logica" uguale "${X}p5" "${A}p5" ""; done
  ok "stessa firma del disco" test "$(sfdisk --disk-id "$A")" = "$(sfdisk --disk-id "$B")"; ok "logica allargata" test "$(byte "${B}p5")" -gt 400000000; }

altri() { echo "== exFAT, F2FS, HFS+ e rifiuti"
  crea f 700M; A=$L; crea g 800M; B=$L; crea h 100M; C=$L
  printf 'label: gpt\nsize=200M\nsize=200M\nsize=200M\n' | tabella "$A"
  mkfs.exfat -q "${A}p1" >/dev/null; mkfs.f2fs -q "${A}p2" >/dev/null; mkfs.hfsplus "${A}p3" >/dev/null
  python3 "$M" clona "$A" "$B" --conferma > "$T/log"; ok "clonazione" test $? = 0; grep -vE '"avanzamento"|"passo"' "$T/log"
  ok "exFAT" fsck.exfat -n "${B}p1"; ok "F2FS" fsck.f2fs --dry-run "${B}p2"; ok "HFS+" fsck.hfsplus -n "${B}p3"
  python3 "$M" clona "$A" "$A" --conferma | grep -q '"errore"'; ok "rifiuta lo stesso disco" test $? = 0
  python3 "$M" clona "$A" "$C" --conferma | grep -q '"errore"'; ok "rifiuta un disco troppo piccolo" test $? = 0
  python3 "$M" clona "$A" "$B" | grep -q 'conferma'; ok "vuole la conferma" test $? = 0; }

piccolo() { echo "== NTFS e poi ext4 verso un disco più piccolo"
  for F in ntfs ext4; do crea p$F 660M; A=$L; crea q$F 520M; B=$L
  printf 'label: gpt\nsize=64M,type=uefi\nsize=530M\nsize=60M\n' | tabella "$A"
  mkfs.vfat "${A}p1" >/dev/null; mkfs.ext4 -q "${A}p3"; riempi "${A}p3" 5M ""
  if [ $F = ntfs ]; then mkntfs -qQ "${A}p2" >/dev/null; O="-t ntfs-3g"; else mkfs.ext4 -q "${A}p2"; O=""; fi
  # File in fondo: si riempie quasi tutto, si aggiunge il file da ritrovare, si toglie il riempitivo.
  mkdir -p "$T/m"; mount $O "${A}p2" "$T/m"; head -c 380M /dev/zero > "$T/m/riempitivo"; umount "$T/m"
  riempi "${A}p2" 60M "$O"; mount $O "${A}p2" "$T/m"; rm "$T/m/riempitivo"; umount "$T/m"
  P=$(sha256sum < "$T/p$F"); python3 "$M" clona "$A" "$B" --conferma > "$T/log"; ok "$F: clonazione" test $? = 0; grep -vE '"avanzamento"|"passo"' "$T/log"
  ok "$F: origine non toccata" test "$(sha256sum < "$T/p$F")" = "$P"; ok "$F: dati" uguale "${B}p2" "${A}p2" "$O"; ok "$F: partizione dopo" uguale "${B}p3" "${A}p3" ""
  if [ $F = ntfs ]; then ok "ntfsfix" ntfsfix -n "${B}p2"; else ok "e2fsck" e2fsck -fn "${B}p2"; fi; done; }

# Vuole due dischi veri della macchina virtuale: $GUASTO (con settori illeggibili) e $NUOVO.
guasti() { echo "== Settori illeggibili"
  A=$GUASTO; B=$NUOVO
  python3 "$M" clona "$A" "$B" --conferma --errori fermati > "$T/log"; ok "fermati al primo errore: si ferma" test $? = 1; grep '"errore"' "$T/log"
  python3 "$M" clona "$A" "$B" --conferma --errori ignora > "$T/log"; ok "ignora e continua: arriva in fondo" test $? = 0; grep -vE '"avanzamento"|"passo"' "$T/log"
  ok "dice quale file ext4" grep -q '/colpito.bin' "$T/log"; ok "dice quale file NTFS" grep -q 'colpito_ntfs.bin' "$T/log"
  mkdir -p "$T/m"; for n in 1 2; do mount "${B}p$n" "$T/m" -o ro; ok "gli altri file sono interi ($n)" sh -c "cd $T/m && sha256sum -c sano.sha"; umount "$T/m"; done; }

immagine() { echo "== File immagine e ripristino, partizioni scelte"
  crea i 500M; A=$L; crea j 700M; B=$L; crea k 700M; C=$L
  printf 'label: gpt\nsize=64M,type=uefi\nsize=200M\nsize=200M\n' | tabella "$A"
  mkfs.vfat -F32 "${A}p1" >/dev/null; mkntfs -qQ "${A}p2" >/dev/null; mkfs.ext4 -q "${A}p3"; mkfs.exfat -q "$B" >/dev/null
  riempi "${A}p1" 5M ""; riempi "${A}p2" 30M "-t ntfs-3g"; riempi "${A}p3" 30M ""
  python3 "$M" crea "$A" "$B" copia > "$T/log"; ok "crea l'immagine" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  python3 "$M" crea "$A" "$B" copia | grep -q '"errore"'; ok "non sovrascrive un'immagine" test $? = 0
  python3 "$M" ripristina "$B" copia.qcow2 "$C" --conferma > "$T/log"; ok "ripristina" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  ok "FAT" uguale "${C}p1" "${A}p1" ""; ok "NTFS" uguale "${C}p2" "${A}p2" "-t ntfs-3g"; ok "ext4" uguale "${C}p3" "${A}p3" ""
  python3 "$M" clona "$A" "$C" --conferma --solo 1,3 > "$T/log"; ok "solo due partizioni" test $? = 0; grep -E '"(errore|fine)"' "$T/log"
  ok "ext4 scelta" uguale "${C}p3" "${A}p3" ""; ok "la partizione esclusa non c'è" test ! -e "${C}p2"
  python3 "$M" dettagli "$A"; umount "$T/m" 2>/dev/null; ok "nessun nbd rimasto" sh -c '! ls /sys/block/nbd*/pid'; }

vuoto() { echo "== Disco vuoto su uno con dati"
  crea a 100M; A=$L; crea b 200M; B=$L; printf 'label: gpt\nsize=150M\n' | tabella "$B"; mkfs.ext4 -q "${B}p1"; riempi "${B}p1" 5M ""
  python3 "$M" clona "$A" "$B" --conferma | tee "$T/log" | grep errore; ok "si ferma" grep -q '"errore"' "$T/log"; ok "i dati ci sono ancora" uguale "${B}p1" "${B}p1" ""
  python3 "$M" clona "$A" "$B" --conferma --anche-vuoto > "$T/log"; ok "se confermi lo fa" test $? = 0; }

partizione() { echo "== Una partizione su un'altra"
  crea a 400M; A=$L; crea b 700M; B=$L
  printf 'label: gpt\nsize=150M\nsize=200M\n' | tabella "$A"; printf 'label: gpt\nsize=100M\nsize=300M\nsize=250M\n' | tabella "$B"
  mkntfs -qQ "${A}p1" >/dev/null; mkfs.ext4 -q "${A}p2"; mkfs.ext4 -q "${B}p1"
  riempi "${A}p1" 30M "-t ntfs-3g"; riempi "${A}p2" 30M ""; riempi "${B}p1" 5M ""
  python3 "$M" clona "${A}p2" "${B}p2" --conferma > "$T/log"; ok "ext4 su una partizione più grande" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  python3 "$M" clona "${A}p1" "${B}p3" --conferma > "$T/log"; ok "NTFS su una partizione più grande" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  ok "ext4" uguale "${B}p2" "${A}p2" ""; ok "NTFS" uguale "${B}p3" "${A}p1" "-t ntfs-3g"; ok "l'altra partizione non è toccata" uguale "${B}p1" "${B}p1" ""
  ok "ext4 allargata" test "$(dumpe2fs -h "${B}p2" 2>/dev/null | awk '/^Block count/{n=$3}/^Block size/{print n*$3}')" -gt 300000000; }

raid() { for tipo in ${TIPI:-1.2 imsm}; do echo "== RAID 1 software ($tipo) verso un disco solo"
  export IMSM_NO_PLATFORM=1 IMSM_DEVNAME_AS_SERIAL=1; crea r1$tipo 400M; A=$L; crea r2$tipo 400M; B=$L; crea r3$tipo 700M; C=$L
  if [ $tipo = imsm ]; then yes | mdadm -C /dev/md/cont -e imsm -n2 "$A" "$B"; yes | mdadm -C /dev/md/vol -l1 -n2 --assume-clean /dev/md/cont; else yes | mdadm -C /dev/md/vol -l1 -n2 --assume-clean -e 1.2 "$A" "$B"; fi 2>&1 | tail -4
  D=$(readlink -f /dev/md/vol); printf 'label: gpt\nsize=200M\n' | sfdisk -q "$D"; udevadm settle; sleep 1; mkfs.ext4 -q "${D}p1"; riempi "${D}p1" 30M ""; O="${D}p1"
  mdadm --stop "$D"; [ $tipo = imsm ] && mdadm --stop /dev/md/cont; udevadm settle
  echo > "$T/md.conf"; mdadm --assemble --scan --readonly --config="$T/md.conf"; udevadm settle; sleep 1; cat /proc/mdstat
  D=$(lsblk -nlo PATH,TYPE | awk '$2=="raid1"{print $1; exit}'); python3 "$M" dischi | tail -1 | cut -c1-1500
  python3 "$M" clona "$D" "$C" --conferma > "$T/log"; ok "clona il RAID" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  ok "ext4" uguale "${C}p1" "$O" ""; mdadm --stop --scan; done; }

rete() { echo "== Immagine in una cartella di rete ($RETE)"
  crea a 300M; A=$L; crea c 500M; C=$L; printf 'label: gpt\nsize=200M\n' | tabella "$A"; mkfs.ext4 -q "${A}p1"; riempi "${A}p1" 30M ""
  UCLONE_PASSWORD=sbagliata python3 "$M" luoghi "$RETE" | tail -1; python3 "$M" luoghi "$RETE" | tail -1 | tee "$T/l"
  P=$(python3 -c 'import json,sys; print([l["dev"] for l in json.load(open(sys.argv[1]))["luoghi"] if l["fs"]=="cifs"][0])' "$T/l")
  python3 "$M" crea "$A" "$P" remota > "$T/log"; ok "crea in rete" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"
  python3 "$M" ripristina "$P" remota.qcow2 "$C" --conferma > "$T/log"; ok "ripristina dalla rete" test $? = 0; grep -E '"(errore|avviso|fine)"' "$T/log"; ok "ext4" uguale "${C}p1" "${A}p1" ""; }

for c in ${@:-gpt mbr altri piccolo immagine}; do "$c"; done; exit $ESITO
