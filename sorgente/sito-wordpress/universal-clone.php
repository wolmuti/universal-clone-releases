<?php
/**
 * Universal Clone su wolmuti.com, nello stile degli altri programmi.
 *
 * Si usa con Code Snippets ("Esegui ovunque") insieme allo snippet «wolmuti Software», che resta invariato.
 * Alla prima apertura della Bacheca, una volta sola:
 *   1. aggiunge la voce «universal-clone» alle impostazioni di Software wolmuti (le altre non si toccano);
 *   2. crea le pagine /it/universal-clone/ e /en/universal-clone-en/, collegate fra loro;
 *   3. aggiunge la scheda del programma nelle due home, dopo Universal Backup.
 * Poi serve solo per lo shortcode [universal_clone_iso lang="it|en"] (download della ISO).
 * Le pubblicazioni successive si fanno da Bacheca > Software wolmuti > Impostazioni.
 */

if (!defined('ABSPATH')) {
	exit;
}

function wolmuti_uc_voce() {
	$v = '0.1.0-beta.1';
	return [
		'nome'     => 'Universal Clone',
		'nome_en'  => 'Universal Clone',
		'versione' => $v,
		'data'     => '2026-12-25',
		'repo'     => 'wolmuti/universal-clone-releases',
		'tag'      => 'v' . $v,
		'pagina'   => home_url('/it/universal-clone/'),
		'youtube_it' => '',
		'youtube_en' => '',
		'descrizione_it' => 'Clona dischi e partizioni avviando il computer da una chiavetta USB, anche se il sistema non parte più. Copia dischi SATA, NVMe, USB e RAID software di Linux con Windows 7 o successivo, Linux e Mac con processore Intel, su un disco più grande o più piccolo, e rende avviabile il disco nuovo. Prima di partire scegli se ignorare i settori danneggiati e continuare: alla fine vedi quali file sono stati colpiti. Controlla la salute dei dischi, ripara l\'avvio, crea e ripristina immagini su disco USB o cartella di rete. Ti ferma se stai per copiare un disco vuoto su uno pieno. In italiano e inglese.',
		'descrizione_en' => 'Clone disks and partitions by starting the computer from a USB stick, even if the system no longer boots. It copies SATA, NVMe and USB disks and Linux software RAID, with Windows 7 or later, Linux and Intel Macs, to a larger or smaller disk, and makes the new disk bootable. Before starting, choose whether to ignore bad sectors and continue: at the end you see which files were affected. It checks disk health, fixes boot, and creates and restores images on a USB disk or network folder. It stops you if you are about to copy an empty disk onto a full one. In Italian and English.',
		'file' => [
			['os' => 'manuale', 'lingua' => 'it', 'nome' => "UniversalClone_{$v}_Manuale_IT.pdf", 'it' => 'Manuale d\'uso in italiano (PDF)', 'en' => 'User guide in Italian (PDF)'],
			['os' => 'manuale', 'lingua' => 'en', 'nome' => "UniversalClone_{$v}_Manual_EN.pdf", 'it' => 'Manuale d\'uso in inglese (PDF)', 'en' => 'User guide in English (PDF)'],
		],
		// Aggiornati da sito-wordpress/impronte.py
		'iso' => ['nome' => "UniversalClone_{$v}.iso", 'ramo' => 'iso', 'byte' => 330985472, 'sha256' => [
			'7cb23cadc9e697d410dfb95e2659442c7514fd3b3ff72eaf6b58a3ac189b60ab',
			'ed6b16c9b1b07fa55fdb6fe4553f3aa5a9f4bef0a11dc3222f5c60154b477b8e',
			'8637b3866641604fe85cd62cfd3d9db4dedf6c04391730ac19bbe4fd38cf4c4f',
			'4b5dfbc055505458e96ab667330fbdc954a0639c64f4f55c82070cd569af2387',
			]],
	];
}

/* ------------------------------------------------------------------ */
/* Pubblicazione, una volta sola                                       */
/* ------------------------------------------------------------------ */

add_action('admin_init', function () {
	if (get_option('wolmuti_uc_pubblicato') || wp_doing_ajax() || !current_user_can('manage_options')) {
		return;
	}
	if (!function_exists('wolmuti_sw_config')) {
		wolmuti_uc_avviso(['Manca lo snippet «wolmuti Software»: attivalo e ricarica la Bacheca.'], 'error');
		return;
	}
	// Un blocco di un minuto: due pagine della Bacheca aperte insieme non creano doppioni.
	if (!add_option('wolmuti_uc_blocco', time(), '', false)) {
		if ((int) get_option('wolmuti_uc_blocco') > time() - 60) {
			return;
		}
		update_option('wolmuti_uc_blocco', time(), false);
	}
	$fatto = [];

	$cfg = wolmuti_sw_config();
	if (empty($cfg['universal-clone'])) {
		$cfg['universal-clone'] = wolmuti_uc_voce();
		update_option('wolmuti_sw_config', $cfg);
		$fatto[] = 'Voce «universal-clone» aggiunta a Software wolmuti.';
	}

	$pagine = [];
	foreach (['it' => ['universal-clone', 'universal-backup'], 'en' => ['universal-clone-en', 'universal-backup-en']] as $lingua => [$slug, $modello]) {
		$p = get_page_by_path($slug);
		if (!$p) {
			$m = get_page_by_path($modello);
			$id = wp_insert_post([
				'post_type' => 'page', 'post_status' => 'publish', 'post_name' => $slug, 'post_title' => 'Universal Clone BETA',
				'comment_status' => 'closed', 'ping_status' => 'closed',
				'post_content' => wp_slash(wolmuti_uc_pagina($lingua)),
				'post_excerpt' => $lingua === 'it' ? 'ISO gratuita per clonare dischi e partizioni di Windows, Linux e Mac Intel.' : 'Free ISO to clone Windows, Linux and Intel Mac disks and partitions.',
			], true);
			if (is_wp_error($id)) {
				$fatto[] = 'Pagina ' . $slug . ' non creata: ' . $id->get_error_message();
				continue;
			}
			update_post_meta($id, '_wp_page_template', ($m ? get_post_meta($m->ID, '_wp_page_template', true) : '') ?: 'page-no-title');
			if (function_exists('pll_set_post_language')) {
				pll_set_post_language($id, $lingua);
			}
			$fatto[] = 'Pagina ' . get_permalink($id) . ' creata.';
		} else {
			$id = $p->ID;
		}
		$pagine[$lingua] = $id;
	}
	if (count($pagine) === 2 && function_exists('pll_save_post_translations')) {
		pll_save_post_translations($pagine);
	}

	foreach (['it' => 'home', 'en' => 'home-english'] as $lingua => $slug) {
		$home = get_page_by_path($slug);
		if (!$home || empty($pagine[$lingua]) || strpos($home->post_content, 'universal-clone') !== false) {
			continue;
		}
		$nuovo = wolmuti_uc_scheda($home->post_content, $lingua);
		if ($nuovo && !is_wp_error(wp_update_post(['ID' => $home->ID, 'post_content' => wp_slash($nuovo)], true))) {
			$fatto[] = 'Scheda aggiunta nella pagina ' . $slug . '.';
		} else {
			$fatto[] = 'Scheda NON aggiunta nella pagina ' . $slug . ': non ho trovato quella di Universal Backup da cui partire. La pagina non è stata toccata.';
		}
	}

	update_option('wolmuti_uc_pubblicato', '1');
	delete_option('wolmuti_uc_blocco');
	wolmuti_uc_avviso($fatto ?: ['Era già tutto a posto.'], 'success');
});

function wolmuti_uc_avviso($righe, $tipo) {
	add_action('admin_notices', function () use ($righe, $tipo) {
		echo '<div class="notice notice-' . esc_attr($tipo) . '"><p><strong>Universal Clone</strong></p><ul>';
		foreach ($righe as $r) {
			echo '<li>' . esc_html($r) . '</li>';
		}
		echo '</ul></div>';
	});
}

function wolmuti_uc_pagina($lingua) {
	return '<!-- wp:group {"align":"full","className":"wm-section","layout":{"type":"constrained","contentSize":"1000px"}} -->' . "\n"
		. '<div class="wp-block-group alignfull wm-section"><!-- wp:shortcode -->' . "\n"
		. '[wolmuti_download app="universal-clone" lang="' . $lingua . '"]' . "\n"
		. '<!-- /wp:shortcode --></div>' . "\n"
		. '<!-- /wp:group -->';
}

/** Copia la scheda di Universal Backup, con i testi di Universal Clone, subito dopo l'originale. */
function wolmuti_uc_scheda($contenuto, $lingua) {
	$testi = $lingua === 'it'
		? ['Dischi · Clonazione', 'Universal Clone BETA', 'Copia un disco su un altro, avviabile come l\'originale, anche se ha settori danneggiati. Parte da chiavetta USB.']
		: ['Disks · Cloning', 'Universal Clone BETA', 'Copy a disk to another one that boots like the original, even with bad sectors. Starts from a USB stick.'];
	// Le schede sono gruppi «wm-card» senza altri gruppi dentro.
	if (!preg_match_all('~<!-- wp:group (?:(?!-->).)*wm-card(?:(?!-->).)*-->(?:(?!<!-- /?wp:group).)*<!-- /wp:group -->~s', $contenuto, $m, PREG_OFFSET_CAPTURE)) {
		return null;
	}
	foreach ($m[0] as [$scheda, $pos]) {
		if (!preg_match('~href="[^"]*/universal-backup(?:-en)?/?"~', $scheda)) {
			continue;
		}
		$n = 0;
		$copia = preg_replace('~/universal-backup(-en)?(?=/?")~', '/universal-clone$1', $scheda);
		$copia = preg_replace_callback('~(<p\b[^>]*>|<h3\b[^>]*>).*?(</p>|</h3>)~s', function ($x) use (&$n, $testi) {
			return isset($testi[$n]) ? $x[1] . $testi[$n++] . $x[2] : $x[0];
		}, $copia);
		if ($n !== 3) {
			return null;
		}
		$fine = $pos + strlen($scheda);
		return substr($contenuto, 0, $fine) . "\n\n" . $copia . substr($contenuto, $fine);
	}
	return null;
}

/* ------------------------------------------------------------------ */
/* Pagina download                                                     */
/* ------------------------------------------------------------------ */

// È una ISO unica per tutti i computer: prende il posto delle schede Windows, macOS e Linux.
add_filter('do_shortcode_tag', function ($html, $tag, $attr) {
	if ($tag !== 'wolmuti_download' || !is_array($attr) || ($attr['app'] ?? '') !== 'universal-clone') {
		return $html;
	}
	$en = ($attr['lang'] ?? 'it') === 'en';
	$iso = do_shortcode('[universal_clone_iso lang="' . ($en ? 'en' : 'it') . '"]');
	$html = preg_replace_callback('~<div class="wd-grid">\s*(?:<div class="wd-card">\s*<h3>[^<]*</h3>\s*</div>\s*)*</div>~', function () use ($iso) {
		return $iso;
	}, $html, 1, $n);
	if (!$n) {
		$html .= $iso;
	}
	// La ISO non si installa e ha l'avvio firmato: la nota lo dice con parole sue.
	return $en
		? preg_replace('~The program is not digitally signed yet:.*?\(can be turned off\)\.~s', 'So far it has been tested in virtual machines, not on real computers. At every start, if there is a wired network, it sends an anonymous message for our internal statistics (can be turned off).', $html)
		: preg_replace('~Il programma non è ancora firmato digitalmente:.*?\(disattivabile\)\.~s', 'Finora è stato provato in macchine virtuali, non su computer reali. A ogni avvio, se c\'è la rete via cavo, invia un messaggio anonimo per le nostre statistiche interne (disattivabile).', $html);
}, 10, 3);

/** La ISO supera i 100 MB ammessi per file nel repository: è divisa in parti, che il browser scarica, controlla e riunisce. */
add_shortcode('universal_clone_iso', function ($atts) {
	$a = shortcode_atts(['lang' => 'it'], $atts);
	$cfg = function_exists('wolmuti_sw_config') ? wolmuti_sw_config() : [];
	$c = $cfg['universal-clone'] ?? null;
	if (empty($c['iso']['sha256'])) {
		return '';
	}
	$en = $a['lang'] === 'en';
	$L = function ($it, $e) use ($en) {
		return $en ? $e : $it;
	};
	$dati = [
		'nome' => $c['iso']['nome'],
		'base' => 'https://raw.githubusercontent.com/' . $c['repo'] . '/' . $c['iso']['ramo'] . '/' . $c['tag'] . '/' . $c['iso']['nome'] . '.',
		'sha' => $c['iso']['sha256'],
		'byte' => $c['iso']['byte'],
		'corso' => $L('Scarico la ISO: %s. Lascia aperta questa pagina.', 'Downloading the ISO: %s. Keep this page open.'),
		'fine' => $L('ISO completa e verificata: la trovi tra i download.', 'ISO complete and verified: you will find it in your downloads.'),
		'errore' => $L('Download interrotto. Premi di nuovo il pulsante: riprende da dove era arrivato.', 'Download interrupted. Press the button again: it resumes from where it stopped.'),
	];
	ob_start();
	?>
	<div class="wolmuti-dl">
		<div class="wd-card" style="margin:16px 0">
			<h3><?php echo esc_html($L('ISO avviabile', 'Bootable ISO')); ?></h3>
			<p><?php echo esc_html($L(
				'Una sola ISO per PC a 64 bit e Mac Intel, con BIOS, UEFI e Secure Boot. Scrivila su una chiavetta USB con Rufus (modalità DD) o balenaEtcher e avvia il computer da lì. Non funziona sui Mac con chip Apple. Scaricala da un computer, non dal telefono.',
				'One ISO for 64-bit PCs and Intel Macs, with BIOS, UEFI and Secure Boot. Write it to a USB stick with Rufus (DD mode) or balenaEtcher and start the computer from it. It does not work on Macs with Apple chips. Download it on a computer, not on a phone.'
			)); ?></p>
			<a class="wd-btn" role="button" href="#" id="uc-iso"><?php echo esc_html(sprintf($L('Scarica la ISO (%d MB)', 'Download the ISO (%d MB)'), round($c['iso']['byte'] / 1e6))); ?></a>
			<p id="uc-iso-stato" role="status" aria-live="polite"></p>
		</div>
	</div>
	<script>
	(function () {
		var d = <?php echo wp_json_encode($dati, JSON_HEX_TAG | JSON_HEX_AMP); ?>, b = document.getElementById('uc-iso'), s = document.getElementById('uc-iso-stato');
		var parti = [], attivo = false;
		function esa(x) { return Array.from(new Uint8Array(x), function (n) { return n.toString(16).padStart(2, '0'); }).join(''); }
		async function parte(i, prima) {
			var r = await fetch(d.base + String(i + 1).padStart(3, '0'));
			if (!r.ok) throw new Error(r.status);
			var l = r.body.getReader(), pezzi = [], n = 0, x;
			while (!(x = await l.read()).done) {
				pezzi.push(x.value); n += x.value.length;
				var p = Math.floor((prima + n) * 100 / d.byte) + '%', t = d.corso.replace('%s', p);
				if (s.textContent !== t) s.textContent = t;
			}
			var blob = new Blob(pezzi);
			if (esa(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer())) !== d.sha[i]) throw new Error('sha256');
			return blob;
		}
		b.addEventListener('click', async function (e) {
			e.preventDefault();
			if (attivo) return;
			attivo = true;
			s.textContent = d.corso.replace('%s', '0%');
			try {
				while (parti.length < d.sha.length) {
					parti.push(await parte(parti.length, parti.reduce(function (t, p) { return t + p.size; }, 0)));
				}
				var a = document.createElement('a');
				a.href = URL.createObjectURL(new Blob(parti, { type: 'application/octet-stream' }));
				a.download = d.nome;
				document.body.appendChild(a); a.click(); a.remove();
				s.textContent = d.fine;
			} catch (x) {
				s.textContent = d.errore;
			}
			attivo = false;
		});
	})();
	</script>
	<?php
	return ob_get_clean();
});
