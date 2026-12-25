#!/bin/bash
# Crea la ISO avviabile di Universal Clone (BIOS, UEFI e Secure Boot). Da root, su Ubuntu.
# Servono: debootstrap squashfs-tools xorriso mtools grub-pc-bin grub-common shim-signed grub-efi-amd64-signed dosfstools
# Uso: crea-iso.sh base | iso
set -euo pipefail
QUI=$(cd "$(dirname "$0")" && pwd); LAVORO=${LAVORO:-/var/tmp/uc-iso}; R=$LAVORO/radice; I=$LAVORO/iso
VERSIONE=$(cat "$QUI/../VERSIONE")
smonta() { for d in dev proc sys; do mountpoint -q "$R/$d" && umount -l "$R/$d" || true; done; }
monta() { smonta; mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"; mount --bind /dev "$R/dev"; }
trap smonta EXIT
dentro() { chroot "$R" env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 http_proxy="${http_proxy:-}" https_proxy="${https_proxy:-}" "$@"; }

base() {
  local M=http://archive.ubuntu.com/ubuntu
  [ -x "$R/bin/bash" ] || debootstrap --variant=minbase --components=main,universe noble "$R" $M
  printf "deb $M noble main universe\ndeb $M noble-updates main universe\ndeb http://security.ubuntu.com/ubuntu noble-security main universe\n" > "$R/etc/apt/sources.list"
  printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
  printf 'path-exclude=/usr/share/doc/*\npath-include=/usr/share/doc/*/copyright\npath-exclude=/usr/share/man/*\n' > "$R/etc/dpkg/dpkg.cfg.d/leggero"
  monta
  dentro apt-get update -q
  dentro apt-get install -yq --no-install-recommends $(grep -v '^#' "$QUI/pacchetti.txt")
  dentro apt-get clean
}

iso() {
  monta
  mkdir -p "$R/opt/universal-clone" "$R/var/crash"; cp -r "$QUI"/../motore/*.py "$QUI/../VERSIONE" "$QUI/../grafica" "$QUI/../legal" "$R/opt/universal-clone/"
  # Preparate ora, le cache accorciano il primo avvio.
  dentro python3 -m compileall -q /opt/universal-clone; dentro fc-cache -f
  sed -i 's/^# *\(it_IT.UTF-8\|en_GB.UTF-8\)/\1/' "$R/etc/locale.gen"; dentro locale-gen > /dev/null
  cp -r "$QUI/file/." "$R/"; chmod 755 "$R"/usr/local/bin/*
  echo universal-clone > "$R/etc/hostname"
  # Mai montare, assemblare in scrittura o attivare da soli i dischi del PC: decide l'utente.
  printf 'AUTO -all\n' > "$R/etc/mdadm/mdadm.conf"
  grep -q auto_activation_volume_list.*\\[\\] "$R/etc/lvm/lvm.conf" || sed -i 's/^activation {/activation {\n\tauto_activation_volume_list = []/' "$R/etc/lvm/lvm.conf"
  sed -i 's/^export HOST=.*/export HOST="universal-clone"/; s/^export USERNAME=.*/export USERNAME="clone"/; s/^# export FLAVOUR=.*/export FLAVOUR="universal-clone"/' "$R/etc/casper.conf"
  dentro systemctl set-default multi-user.target
  dentro systemctl enable uclone.service
  dentro systemctl mask getty@tty1.service apt-daily.timer apt-daily-upgrade.timer casper-md5check.service
  # Passi di casper pensati per il desktop di Ubuntu: qui darebbero solo messaggi d'errore.
  (cd "$R/usr/share/initramfs-tools/scripts/casper-bottom" && rm -f 15autologin 22* 30accessibility 31* 33* 34* 37* 40* 41* 44* 45* 52* 53* 55* 56* 57* 58* 59* 60* 61*)
  dentro systemctl mask nvmf-autoconnect.service e2scrub_reap.service e2scrub_all.timer fstrim.timer motd-news.timer lvm2-monitor.service systemd-rfkill.socket mdmonitor.service grub-common.service 2>/dev/null || true
  # Solo i firmware che servono ai controller dei dischi e alla rete via cavo.
  find "$R/lib/firmware" -mindepth 1 -maxdepth 1 ! -name 'ql2*' ! -name 'aic94xx*' ! -name 'cbfw*' ! -name 'ct*fw*' ! -name 'cxgb*' ! -name 'bnx2*' ! -name 'tigon' ! -name 'rtl_nic' \
    ! -name 'e100' ! -name 'qed' ! -name 'advansys' ! -name 'isci' ! -name 'wd719x*' ! -name '[0-9]*' -exec rm -rf {} +
  # Driver inutili per clonare: audio, video, Wi-Fi, schede grafiche native (basta lo schermo dato dal firmware).
  local K; K=$(ls "$R/lib/modules" | tail -1)
  (cd "$R/lib/modules/$K/kernel" && rm -rf sound drivers/{media,infiniband,iio,staging,isdn,comedi,accel,bluetooth} drivers/net/{wireless,can} \
    drivers/gpu/drm/{amd,nouveau,radeon,i915,xe} net/{bluetooth,wireless,mac80211} ubuntu)
  rm -f "$R"/usr/lib/x86_64-linux-gnu/{libLLVM*,libgallium*}; rm -rf "$R"/usr/lib/x86_64-linux-gnu/dri "$R"/usr/lib/llvm-*
  dentro depmod "$K"
  dentro update-initramfs -u -k "$K"
  : > "$R/etc/machine-id"; rm -rf "$R"/var/lib/apt/lists/* "$R"/var/log/*.log "$R"/var/cache/apt/*.bin
  smonta
  rm -rf "$I"; mkdir -p "$I/casper" "$I/boot/grub/fonts" "$I/EFI/boot"
  cp "$(ls "$R"/boot/vmlinuz-* | tail -1)" "$I/casper/vmlinuz"; cp "$(ls "$R"/boot/initrd.img-* | tail -1)" "$I/casper/initrd"
  mksquashfs "$R" "$I/casper/filesystem.squashfs" ${COMPRESSIONE:--comp xz -Xbcj x86 -b 1M} -noappend -no-progress -e boot -wildcards -e 'usr/share/man/*' 'usr/share/locale/*' > /dev/null
  du -sx --block-size=1 "$R" | cut -f1 > "$I/casper/filesystem.size"
  # Licenze: l'elenco dei componenti con la versione; i testi sono in /usr/share/doc/*/copyright.
  { echo "Componenti di terze parti / Third-party components"
    echo "Ubuntu 24.04 LTS. Sorgenti / Source code: https://launchpad.net/ubuntu/+source/NOME/VERSIONE"
    echo "Licenze / Licences: /usr/share/doc/PACCHETTO/copyright, /usr/share/common-licenses"; echo
    dpkg-query --admindir="$R/var/lib/dpkg" -W -f '${binary:Package}\t${source:Package} ${source:Version}\n'; } > "$I/COMPONENTI.txt"
  avvio
}

avvio() {
  local C="boot=casper noprompt noswap quiet raid=noautodetect" v=""
  voce() { v+="menuentry \"$1\" { linux /casper/vmlinuz $C $2 ---
initrd /casper/initrd }
"; }
  cp "$QUI"/../legal/*.txt "$I/"
  voce "Universal Clone (Italiano)" "uclone.lingua=it"
  voce "Universal Clone (English)" "uclone.lingua=en"
  voce "Tutto in memoria: poi si toglie la chiavetta / Load to RAM" "uclone.lingua=it toram"
  voce "Grafica compatibile / Safe graphics" "uclone.lingua=it nomodeset"
  voce "Solo testo / Text only" "uclone.lingua=it uclone.testo nomodeset"
  { echo 'set timeout=10
set default=0
if loadfont /boot/grub/fonts/unicode.pf2; then set gfxmode=1280x800,1024x768,auto; set gfxpayload=keep; insmod all_video; insmod gfxterm; terminal_output gfxterm; fi
set menu_color_normal=light-gray/black
set menu_color_highlight=black/light-cyan'; echo "$v"; } > "$I/boot/grub/grub.cfg"
  cp /usr/share/grub/unicode.pf2 "$I/boot/grub/fonts/"
  cp /usr/lib/shim/shimx64.efi.signed.latest "$I/EFI/boot/bootx64.efi" 2>/dev/null || cp /usr/lib/shim/shimx64.efi.signed "$I/EFI/boot/bootx64.efi"
  cp /usr/lib/shim/mmx64.efi "$I/EFI/boot/mmx64.efi"; cp /usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed "$I/EFI/boot/grubx64.efi"
  local E=$LAVORO/efi.img; rm -f "$E"; truncate -s 12M "$E"; mkfs.vfat -n UCEFI "$E" > /dev/null
  mmd -i "$E" ::EFI ::EFI/boot; mcopy -i "$E" "$I"/EFI/boot/* ::EFI/boot/
  local M="linux normal configfile iso9660 biosdisk search search_label ls echo test all_video gfxterm font part_gpt part_msdos"
  printf 'search --no-floppy --set=root --label UNIVERSAL_CLONE\nset prefix=($root)/boot/grub\nconfigfile /boot/grub/grub.cfg\n' > "$LAVORO/bios.cfg"
  grub-mkstandalone -O i386-pc -o "$LAVORO/core.img" --install-modules="$M memdisk tar" --modules="$M" --locales="" --fonts="" "boot/grub/grub.cfg=$LAVORO/bios.cfg"
  cat /usr/lib/grub/i386-pc/cdboot.img "$LAVORO/core.img" > "$I/boot/grub/bios.img"
  local out="${USCITA:-$LAVORO}/UniversalClone_$VERSIONE.iso"
  xorriso -as mkisofs -quiet -iso-level 3 -full-iso9660-filenames -volid UNIVERSAL_CLONE \
    -eltorito-boot boot/grub/bios.img -no-emul-boot -boot-load-size 4 -boot-info-table --eltorito-catalog boot/grub/boot.cat \
    --grub2-boot-info --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img \
    -eltorito-alt-boot -e --interval:appended_partition_2:all:: -no-emul-boot -append_partition 2 0xef "$E" -output "$out" "$I"
  (cd "$(dirname "$out")" && sha256sum "$(basename "$out")" > "${out%.iso}-SHA256.txt"); ls -la "$out"
}
"$@"
