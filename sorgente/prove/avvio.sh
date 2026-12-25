#!/bin/bash
# Avvia un disco clonato come unico disco NVMe e aspetta la richiesta di accesso. Uso: avvio.sh bios|uefi DISCO
L=${LAVORO:-/var/tmp/uc-iso}; O=$L/avvio-$1-$(basename $2).txt; : > $O; F=""
[ $1 = uefi ] && { cp /usr/share/OVMF/OVMF_VARS_4M.fd $L/vars.fd; F="-drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=$L/vars.fd"; }
timeout ${LIMITE:-240} qemu-system-x86_64 -m 1500 -smp 2 -cpu max -nographic -monitor none -snapshot $F -serial file:$O -drive file=$2,format=raw,if=none,id=n -device ${BUS:-nvme,serial=CLONE},drive=n,bootindex=1 >/dev/null 2>&1 &
Q=$!; for i in $(seq ${LIMITE:-240}); do sleep 1; grep -qE 'login:|Reached target.*getty.target' $O && { echo "  ok   il clone si avvia ($1, ${BUS:-nvme}) in $i s"; kill $Q; exit 0; }; kill -0 $Q 2>/dev/null || break; done
echo "  NO   avvio $1"; tail -c 600 $O; exit 1
