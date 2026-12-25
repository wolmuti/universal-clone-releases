# Universal Clone by wolmuti (BETA): sorgente

ISO avviabile per clonare dischi e partizioni. Italiano e inglese.

- `motore/uclone.py` motore senza interfaccia: ogni riga stampata è un oggetto JSON. L'origine viene solo letta.
- `motore/testo.py` modalità testo, sopra il motore.
- `motore/grafica.py` interfaccia grafica (GTK 3), sopra il motore; stili in `grafica/`, condizioni in `legal/`. `prove/figure.py CARTELLA it|en 1280x800` ne fotografa le pagine con un motore finto.
- `manuale/crea.py FIGURE_IT FIGURE_EN USCITA` crea i manuali PDF.
- `iso/crea-iso.sh base` (una volta) e poi `iso/crea-iso.sh iso` creano la ISO in `/var/tmp/uc-iso`. Per prove veloci: `COMPRESSIONE="-comp zstd -Xcompression-level 3"`.
- `prove/vm.sh NOME "comando"` esegue un comando dentro la ISO in QEMU; `prove/dischi.sh gpt|mbr|altri|piccolo|guasti|immagine|partizione|raid|rete` sono le prove del motore; `prove/avvio.sh bios|uefi DISCO` avvia un clone; `prove/registro.py` prova la correzione del registro di Windows.

## Pubblicazione su wolmuti.com
1. Le versioni stanno in `wolmuti/universal-clone-releases`: manuali e impronte in `v<versione>/`, la ISO nel ramo `iso`, divisa in parti da 90 MB.
2. `sito-wordpress/impronte.py ISO CARTELLA` crea le parti e aggiorna `universal-clone.php` e `universal-clone.code-snippets.json`.
3. Bacheca > Snippets > Importa: si importa il file `.code-snippets.json` e si attiva. Crea la voce in Software wolmuti, le due pagine e le schede nelle home. Le versioni successive si cambiano da Bacheca > Software wolmuti > Impostazioni.
4. Le statistiche (`motore/statistiche.py`) usano `POST /installazione` del modulo Software wolmuti: un messaggio per avvio, perché la ISO non conserva nulla fra un avvio e l'altro.

## Come funziona
- I blocchi usati li elenca partclone; li copia ddrescue, che salta i settori illeggibili e tiene la mappa.
- Disco più piccolo: la testa della partizione si copia sul nuovo disco, la coda resta una fotografia dell'origine (dm-snapshot) e il file system viene ristretto su quell'unione: l'origine non cambia mai.
- Avvio: percorso EFI standard, driver NVMe/SATA nel registro di Windows, fstab, inizio partizione in NTFS e FAT.

## Limiti noti
- LVM, LUKS e BitLocker si copiano per intero; LVM si allarga (`pvresize`), i volumi al suo interno no.
- Settori logici diversi (512 e 4096 byte) fra i due dischi: rifiutato.
- RAID creati dal BIOS AMD (RAIDXpert): non riconosciuti. RAID Intel (IMSM): non ancora provato, nelle prove con i loop il volume non si riesce a creare.
- Non ancora provato con Windows veri, macOS veri né su PC reali.
