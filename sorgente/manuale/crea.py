"""Crea i manuali PDF. Uso: crea.py CARTELLA_FIGURE_IT CARTELLA_FIGURE_EN USCITA  (figure fatte con prove/figure.py; serve Chrome)"""
import base64, os, subprocess, sys, tempfile
Q = os.path.dirname(os.path.realpath(__file__)); V = open(Q + "/../VERSIONE").read().strip()
dati = lambda f: "data:image/png;base64," + base64.b64encode(open(f, "rb").read()).decode()
CHROME = os.environ.get("CHROME", "google-chrome")

IT = [
("Che cosa fa", """<p>Universal Clone si avvia da chiavetta USB o da DVD, al posto del sistema installato, e copia un disco intero o singole partizioni su un altro disco. Il disco nuovo parte come quello vecchio.</p>
<ul><li>Dischi SATA, NVMe, USB e SAS/SCSI. I RAID software di Linux si vedono come un disco solo; quelli Intel (RST, VROC) sono previsti ma non ancora provati; i controller RAID hardware mostrano i loro volumi.</li>
<li>Copia veloce dei soli dati per NTFS, FAT, exFAT, ext2/3/4, XFS, Btrfs, F2FS, HFS+ e altri. Tutto il resto, anche APFS e le partizioni cifrate, si copia settore per settore.</li>
<li>Il disco nuovo può essere più grande e, se i dati ci stanno, anche più piccolo.</li>
<li>Settori danneggiati: scegli prima di partire se ignorarli e continuare. Alla fine vedi quali file sono stati colpiti.</li></ul>
<div class=nota><b>Versione BETA, gratuita e senza garanzie.</b> Finora è stata provata in macchine virtuali. Prima di clonare fai una copia dei dati importanti con un altro strumento e non cancellare il disco vecchio finché non hai controllato che il nuovo funzioni.</div>"""),
("Preparare la chiavetta", """<p>Serve una chiavetta da almeno 1 GB. <b>Il suo contenuto viene cancellato.</b></p>
<table><tr><th>Windows</th><td>Apri Rufus, scegli la chiavetta e il file ISO, premi Avvia. Quando chiede il modo, scegli <b>Scrivi in modalità Immagine DD</b>.</td></tr>
<tr><th>Windows, Mac, Linux</th><td>In alternativa usa balenaEtcher: scegli il file, la chiavetta e premi Flash.</td></tr>
<tr><th>Linux</th><td><code>sudo dd if=UniversalClone_%V.iso of=/dev/sdX bs=4M status=progress conv=fsync</code><br>Al posto di <code>sdX</code> metti la chiavetta, controllandola bene con <code>lsblk</code>.</td></tr></table>
<p>Per controllare che il file sia integro confronta la sua impronta SHA-256 con quella del file <code>UniversalClone_%V-SHA256.txt</code>. In Windows: <code>certutil -hashfile UniversalClone_%V.iso SHA256</code>.</p>"""),
("Avviare il computer", """<ol><li>Spegni il computer e collega la chiavetta e il disco nuovo.</li>
<li>Accendilo e premi subito il tasto del menu di avvio: di solito F12, F11, F9, F8 o Esc.</li>
<li>Scegli la chiavetta. Funziona con BIOS, UEFI e Secure Boot.</li></ol>
<table><tr><th>Universal Clone</th><td>L'avvio normale, in italiano o in inglese.</td></tr>
<tr><th>Tutto in memoria</th><td>Carica tutto nella RAM: poi puoi togliere la chiavetta. Con almeno 4 GB di RAM.</td></tr>
<tr><th>Grafica compatibile</th><td>Se lo schermo resta nero o si vede male.</td></tr>
<tr><th>Solo testo</th><td>Clona e ripara l'avvio con la sola tastiera. Le immagini si usano dalla grafica.</td></tr></table>
<p>Prima di clonare Windows spegnilo del tutto: dal prompt dei comandi <code>shutdown /s /t 0</code>. Se era ibernato il programma ti avvisa.</p><p>Nella prima pagina leggi e accetti le condizioni. Se il computer è in rete via cavo parte una statistica anonima verso wolmuti.com, senza dati tuoi né dei dischi: per non inviarla togli la spunta.</p>"""),
("Clonare un disco", """<img src="{standard}"><ol><li>A sinistra scegli il disco da copiare, a destra quello nuovo.</li>
<li>Controlla le opzioni in basso. Quelle già attive vanno bene quasi sempre.</li>
<li>Premi <b>Avvia la copia</b> e conferma. <b>Il disco di destra viene cancellato.</b> Se il disco da copiare è vuoto e quello di destra contiene dati, il programma si ferma e propone di scambiarli.</li></ol>
<table><tr><th>Ignora e continua</th><td>Salta i settori illeggibili, copia tutto il resto ed elenca i file colpiti.</td></tr>
<tr><th>Fermati</th><td>Si ferma al primo errore di lettura.</td></tr>
<tr><th>Rendi avviabile</th><td>Sistema l'avvio e prepara Windows ai controller SATA e NVMe.</td></tr>
<tr><th>Adatta le partizioni</th><td>Le allarga o le restringe secondo il disco nuovo.</td></tr>
<tr><th>Solo spazio usato</th><td>Copia solo i dati. Toglilo per una copia identica, settore per settore.</td></tr>
<tr><th>Controlla alla fine</th><td>Rilegge i dati copiati e li confronta con l'origine.</td></tr></table>"""),
("Durante la copia e alla fine", """<img src="{copia-avanzata}"><p>Puoi mettere in pausa o interrompere. Se interrompi, il disco nuovo resta incompleto e non va usato; quello vecchio non cambia, perché viene solo letto.</p>
<img src="{esito}"><p><b>Salva il rapporto</b> scrive su un disco USB l'elenco delle operazioni e dei file danneggiati.</p>
<div class=nota><b>Prima di riavviare scollega uno dei due dischi.</b> Hanno gli stessi identificativi e collegati insieme possono confondere il sistema. Al primo avvio controlla che nel BIOS sia scelto il disco nuovo.</div>"""),
("Vista avanzata e tema", """<img src="{avanzata}"><p>Il pulsante <b>Avanzata</b> apre la console tecnica; <b>Standard</b> riporta alla schermata semplice. In più trovi:</p>
<ul><li><b>Partizioni</b>: copia una sola partizione su un'altra.</li><li><b>Riprova 3 volte, poi continua</b>: insiste sui settori difficili. È più lento e affatica il disco.</li>
<li><b>Nuovi identificativi disco</b>: per tenere collegati i due dischi insieme.</li><li><b>Spegni al termine</b>.</li></ul>
<p>Il pulsante con la luna passa dal tema chiaro a quello scuro. All'avvio il tema è sempre chiaro.</p><img src="{avanzata-scura}">"""),
("File immagine", """<img src="{crea}"><p><b>Crea immagine</b> salva il disco in un file, su un disco USB formattato NTFS, exFAT o ext4 oppure in una cartella di rete di Windows o di un NAS (con il cavo di rete). <b>Ripristina</b> rimette il file su un disco, con le stesse opzioni della copia.</p><img src="{ripristina}">"""),
("Ripara avvio e salute dischi", """<p><b>Ripara avvio</b> sistema un disco già clonato che non parte. Non tocca i tuoi file.</p><p><b>Salute dischi</b> legge i dati SMART: ore di lavoro, temperatura e settori danneggiati.</p><img src="{salute}">
<div class=nota>Se il disco fa rumori strani o i dati sono preziosi, non insistere: ogni lettura può peggiorarlo. Rivolgiti prima a un laboratorio di recupero dati.</div>"""),
("Limiti da conoscere", """<table><tr><th>Mac</th><td>I Mac con chip Apple (M1 e successivi) non possono avviare Universal Clone. Sui Mac Intel con chip T2 va consentito l'avvio da dischi esterni, e il disco interno resta cifrato.</td></tr>
<tr><th>Windows 7 su NVMe</th><td>Non ha il driver NVMe: installa prima l'aggiornamento Microsoft KB2990941, poi clona.</td></tr>
<tr><th>Dischi cifrati</th><td>BitLocker, FileVault e LUKS si copiano per intero, senza cambiare dimensione. Tieni pronta la chiave di ripristino.</td></tr>
<tr><th>Settori da 512 e 4096 byte</th><td>Se i due dischi usano settori logici diversi la copia non parte.</td></tr>
<tr><th>RAID di AMD</th><td>I RAID creati dal BIOS AMD (RAIDXpert) non vengono riconosciuti.</td></tr>
<tr><th>LVM</th><td>Si copia per intero; i volumi al suo interno si allargano poi a mano.</td></tr>
<tr><th>Licenze</th><td>Un sistema clonato su un altro computer può chiedere di nuovo l'attivazione.</td></tr></table>"""),
("Se qualcosa non va", """<table><tr><th>Il disco non compare</th><td>Premi Aggiorna. Se è NVMe, nel BIOS prova a passare il controller da RAID/RST ad AHCI. Prima di farlo su un PC con Windows leggi come preparare il sistema, altrimenti potrebbe non partire.</td></tr>
<tr><th>Il clone non parte</th><td>Scollega il disco vecchio, scegli il nuovo nel BIOS e lascia la stessa modalità (UEFI o Legacy) di prima. Poi prova Ripara avvio.</td></tr>
<tr><th>La chiavetta non parte</th><td>Riscrivila in modalità DD, o prova un'altra porta USB.</td></tr></table>
<p>Per assistenza scrivi a <b>support@wolmuti.com</b> e allega il rapporto salvato. Sito: <b>wolmuti.com</b></p>
<p class=pic>Le condizioni complete si leggono all'avvio e nel file CONDIZIONI-IT.txt dentro la ISO. I componenti di terze parti, elencati in COMPONENTI.txt, restano sotto le loro licenze. I marchi appartengono ai rispettivi proprietari.</p>"""),
]
EN = [
("What it does", """<p>Universal Clone starts from a USB stick or DVD, instead of the installed system, and copies a whole disk or single partitions to another disk. The new disk boots like the old one.</p>
<ul><li>SATA, NVMe, USB and SAS/SCSI disks. Linux software RAID shows up as one disk; Intel RAID (RST, VROC) is supported in theory but not tested yet; hardware RAID controllers show their volumes.</li>
<li>Fast, data-only copy for NTFS, FAT, exFAT, ext2/3/4, XFS, Btrfs, F2FS, HFS+ and others. Everything else, including APFS and encrypted partitions, is copied sector by sector.</li>
<li>The new disk can be larger and, if the data fits, smaller too.</li>
<li>Bad sectors: choose before starting whether to ignore them and continue. At the end you see which files were affected.</li></ul>
<div class=nota><b>BETA version, free and without warranty.</b> So far it has been tested in virtual machines. Before cloning, back up important data with another tool, and do not erase the old disk until you have checked that the new one works.</div>"""),
("Prepare the USB stick", """<p>You need a stick of at least 1 GB. <b>Its contents will be erased.</b></p>
<table><tr><th>Windows</th><td>Open Rufus, choose the stick and the ISO file, press Start. When asked for the mode, choose <b>Write in DD Image mode</b>.</td></tr>
<tr><th>Windows, Mac, Linux</th><td>Or use balenaEtcher: choose the file, the stick and press Flash.</td></tr>
<tr><th>Linux</th><td><code>sudo dd if=UniversalClone_%V.iso of=/dev/sdX bs=4M status=progress conv=fsync</code><br>Replace <code>sdX</code> with the stick, checking it carefully with <code>lsblk</code>.</td></tr></table>
<p>To check that the file is intact, compare its SHA-256 with the one in <code>UniversalClone_%V-SHA256.txt</code>. On Windows: <code>certutil -hashfile UniversalClone_%V.iso SHA256</code>.</p>"""),
("Start the computer", """<ol><li>Turn the computer off and connect the stick and the new disk.</li>
<li>Turn it on and immediately press the boot menu key: usually F12, F11, F9, F8 or Esc.</li>
<li>Choose the stick. It works with BIOS, UEFI and Secure Boot.</li></ol>
<table><tr><th>Universal Clone</th><td>Normal start, in Italian or English.</td></tr>
<tr><th>Load to RAM</th><td>Loads everything into memory, so you can remove the stick. Needs at least 4 GB of RAM. Starts in Italian: press EN to switch.</td></tr>
<tr><th>Safe graphics</th><td>If the screen stays black or looks wrong.</td></tr>
<tr><th>Text only</th><td>Clones and fixes boot using only the keyboard. Images are used from the graphical view.</td></tr></table>
<p>Before cloning Windows, shut it down completely: from the command prompt, <code>shutdown /s /t 0</code>. If it was hibernated the program warns you.</p><p>On the first page you read and accept the terms. If the computer is on a wired network an anonymous statistic is sent to wolmuti.com, with nothing about you or your disks: clear the box to turn it off.</p>"""),
("Clone a disk", """<img src="{standard}"><ol><li>Choose the disk to copy on the left and the new one on the right.</li>
<li>Check the options at the bottom. The ones already on are right in most cases.</li>
<li>Press <b>Start copying</b> and confirm. <b>The disk on the right is erased.</b> If the disk to copy is empty and the one on the right contains data, the program stops and offers to swap them.</li></ol>
<table><tr><th>Ignore and continue</th><td>Skips unreadable sectors, copies everything else and lists the affected files.</td></tr>
<tr><th>Stop</th><td>Stops at the first read error.</td></tr>
<tr><th>Make bootable</th><td>Fixes boot and prepares Windows for SATA and NVMe controllers.</td></tr>
<tr><th>Fit partitions</th><td>Grows or shrinks them to suit the new disk.</td></tr>
<tr><th>Used space only</th><td>Copies only the data. Turn it off for an identical, sector-by-sector copy.</td></tr>
<tr><th>Check at the end</th><td>Reads the copied data again and compares it with the source.</td></tr></table>"""),
("During the copy and at the end", """<img src="{copia-avanzata}"><p>You can pause or stop. If you stop, the new disk is incomplete and must not be used; the old one does not change, because it is only read.</p>
<img src="{esito}"><p><b>Save the report</b> writes the list of operations and damaged files to a USB disk.</p>
<div class=nota><b>Unplug one of the two disks before restarting.</b> They share the same identifiers and can confuse the system when connected together. At the first start, check that the new disk is selected in the BIOS.</div>"""),
("Advanced view and theme", """<img src="{avanzata}"><p>The <b>Advanced</b> button opens the technical console; <b>Standard</b> goes back to the simple screen. It adds:</p>
<ul><li><b>Partitions</b>: copies a single partition onto another.</li><li><b>Retry 3 times, then continue</b>: insists on difficult sectors. It is slower and strains the disk.</li>
<li><b>New disk identifiers</b>: to keep both disks connected.</li><li><b>Shut down when done</b>.</li></ul>
<p>The moon button switches between the light and dark theme. The theme is always light at start.</p><img src="{avanzata-scura}">"""),
("Image files", """<img src="{crea}"><p><b>Create image</b> saves the disk to a file, on a USB disk formatted as NTFS, exFAT or ext4 or in a Windows or NAS network folder (with a network cable). <b>Restore</b> writes the file back to a disk, with the same options as the copy.</p><img src="{ripristina}">"""),
("Fix boot and disk health", """<p><b>Fix boot</b> repairs an already cloned disk that does not start. It does not touch your files.</p><p><b>Disk health</b> reads the SMART data: hours of use, temperature and bad sectors.</p><img src="{salute}">
<div class=nota>If the disk makes strange noises or the data is precious, do not insist: every read can make it worse. Contact a data recovery laboratory first.</div>"""),
("Limits to know", """<table><tr><th>Mac</th><td>Macs with Apple chips (M1 and later) cannot start Universal Clone. On Intel Macs with the T2 chip you must allow booting from external disks, and the internal disk stays encrypted.</td></tr>
<tr><th>Windows 7 on NVMe</th><td>It has no NVMe driver: install Microsoft update KB2990941 first, then clone.</td></tr>
<tr><th>Encrypted disks</th><td>BitLocker, FileVault and LUKS are copied in full, without resizing. Keep the recovery key at hand.</td></tr>
<tr><th>512 and 4096 byte sectors</th><td>If the two disks use different logical sectors the copy does not start.</td></tr>
<tr><th>AMD RAID</th><td>RAID sets created in the AMD BIOS (RAIDXpert) are not recognised.</td></tr>
<tr><th>LVM</th><td>It is copied in full; the volumes inside it are then extended by hand.</td></tr>
<tr><th>Licences</th><td>A system cloned to another computer may ask for activation again.</td></tr></table>"""),
("If something goes wrong", """<table><tr><th>The disk is not listed</th><td>Press Refresh. If it is NVMe, try switching the controller from RAID/RST to AHCI in the BIOS. On a PC with Windows, read how to prepare the system first, otherwise it might not start.</td></tr>
<tr><th>The clone does not start</th><td>Unplug the old disk, select the new one in the BIOS and keep the same mode (UEFI or Legacy) as before. Then try Fix boot.</td></tr>
<tr><th>The stick does not start</th><td>Write it again in DD mode, or try another USB port.</td></tr></table>
<p>For help write to <b>support@wolmuti.com</b> and attach the saved report. Website: <b>wolmuti.com</b></p>
<p class=pic>The full terms are shown at start and in the file CONDITIONS-EN.txt inside the ISO. Third-party components, listed in COMPONENTI.txt, stay under their own licences. Trademarks belong to their owners.</p>"""),
]
CSS = """@page{size:A4;margin:16mm 16mm 18mm}*{box-sizing:border-box}body{font:10.5pt/1.5 Inter,sans-serif;color:#0B1F3A;margin:0;-webkit-print-color-adjust:exact}
h1,h2{font-family:Montserrat,sans-serif;font-weight:800}h2{font-size:17pt;margin:0 0 10px;color:#0B1F3A}section{break-before:page}section.segue{break-before:auto;margin-top:26px}
.cop{height:255mm;background:#0B1F3A;color:#fff;border-radius:14px;padding:26mm 18mm;display:flex;flex-direction:column}.cop img{border:0;border-radius:0;margin:0}.cop h1{font-size:38pt;line-height:1.1;margin:12mm 0 6mm}.cop p{font-size:14pt;margin:0 0 8mm;color:#DCE8F5}.cop .b{background:#F2C230;color:#0B1F3A;font:800 11pt Montserrat;border-radius:6px;padding:4px 12px;align-self:flex-start}.cop .f{margin-top:auto;font-size:11pt;color:#DCE8F5}
.cop .vista{width:100%;border-radius:8px}img{display:block;width:100%;max-width:142mm;margin:4px auto 12px;border:1px solid #CBD5E1;border-radius:8px}
table{border-collapse:collapse;width:100%;margin:8px 0 12px}th{width:46mm;text-align:left;vertical-align:top;font-weight:700}th,td{padding:6px 8px 6px 0;border-bottom:1px solid #DDE4EC}tr,.nota,img,li{break-inside:avoid}
.nota{background:#FFF6DC;border:1px solid #F2C230;border-radius:8px;padding:10px 12px;margin:12px 0}code{font:9pt 'DejaVu Sans Mono',monospace;background:#EEF3F8;padding:1px 4px;border-radius:4px;overflow-wrap:anywhere}li{margin:3px 0}.pic{font-size:9pt;color:#475569}"""
SEGUE = {2, 9}

def crea(lingua, figure, cap, uscita):
    figura = lambda n: dati(f"{figure}/{n}.png")
    corpo = ""
    for i, (titolo, testo) in enumerate(cap):
        for n in ("standard", "copia-avanzata", "esito", "avanzata", "avanzata-scura", "crea", "ripristina", "salute"):
            if "{%s}" % n in testo: testo = testo.replace("{%s}" % n, figura(n))
        corpo += f"<section{' class=segue' if i in SEGUE else ''}><h2>{i + 1}. {titolo}</h2>{testo.replace('%V', V)}</section>"
    it = lingua == "it"
    html = f"""<!doctype html><html lang={lingua}><meta charset=utf-8><title>Universal Clone, {'manuale' if it else 'manual'}</title><style>{CSS}</style>
<div class=cop><img src="{dati(Q + '/../grafica/logo.png')}" style="width:24mm"><h1>Universal Clone</h1><p>{'Manuale d’uso' if it else 'User manual'}</p><span class=b>BETA</span>
<div style="margin-top:14mm"><img class=vista src="{figura('standard')}"></div><div class=f>{'Versione' if it else 'Version'} {V}<br>wolmuti.com, support@wolmuti.com</div></div>{corpo}</html>"""
    with tempfile.TemporaryDirectory() as d:
        open(d + "/m.html", "w").write(html)
        subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={d}/p", f"--print-to-pdf={uscita}", "file://" + d + "/m.html"], check=True, capture_output=True, timeout=60)

if __name__ == "__main__":
    os.makedirs(sys.argv[3], exist_ok=True)
    crea("it", sys.argv[1], IT, sys.argv[3] + "/UniversalClone_Manuale-IT.pdf")
    crea("en", sys.argv[2], EN, sys.argv[3] + "/UniversalClone_Manual-EN.pdf")
