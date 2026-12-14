<?php
// index.php - catalogo local reutilizable para directorios de proyecto.
// Escanea los archivos reales del directorio y usa catalogo.cat solo como
// diccionario de titulos traducidos. Si falta catalogo.cat, funciona con
// nombres limpios derivados de los archivos.

$idiomas_soportados = ['es', 'en', 'fr', 'it', 'pt', 'de', 'ar', 'jp', 'ru', 'ch'];
$idioma_get = isset($_GET['idioma']) ? strtolower(trim($_GET['idioma'])) : '';
$idioma_nav = strtolower(substr($_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? 'es', 0, 2));
$idioma = $idioma_get !== '' ? $idioma_get : $idioma_nav;

if (strpos($idioma, 'es') === 0) {
    $idioma = 'es';
}
if (!in_array($idioma, $idiomas_soportados, true)) {
    $idioma = 'en';
}

$dir = __DIR__;
$project_name = basename($dir);

function h($value) {
    return htmlspecialchars((string)$value, ENT_QUOTES, 'UTF-8');
}

function clean_title_from_slug($slug) {
    $slug = preg_replace('/[_-]+/', ' ', $slug);
    $slug = trim($slug);
    return mb_convert_case($slug, MB_CASE_TITLE, 'UTF-8');
}

function clean_title_from_filename($filename) {
    $stem = pathinfo($filename, PATHINFO_FILENAME);
    $stem = preg_replace('/^[A-Za-z]{2}_/', '', $stem);
    $stem = preg_replace('/^\d+[_\-\s]*/', '', $stem);
    if ($stem === '') {
        $stem = pathinfo($filename, PATHINFO_FILENAME);
    }
    return clean_title_from_slug($stem);
}

function clean_title_from_unprefixed_filename($filename) {
    $stem = pathinfo($filename, PATHINFO_FILENAME);
    return clean_title_from_slug($stem);
}

function normalize_lang($lang) {
    $lang = strtolower(trim((string)$lang));
    if (strpos($lang, 'es') === 0) return 'es';
    return substr($lang, 0, 2);
}

function read_catalog_cat($path) {
    if (!is_file($path)) {
        return ['headers' => [], 'rows' => []];
    }

    $fh = fopen($path, 'r');
    if (!$fh) {
        return ['headers' => [], 'rows' => []];
    }

    $headers = [];
    $rows = [];
    $line_no = 0;

    while (($data = fgetcsv($fh, 0, ';')) !== false) {
        $line_no++;
        if ($line_no === 1) {
            $headers = array_map(function ($item) {
                return strtolower(trim((string)$item));
            }, $data);
            continue;
        }

        if (!$headers || count($data) === 0) continue;
        $row = [];
        foreach ($headers as $i => $key) {
            $row[$key] = isset($data[$i]) ? trim((string)$data[$i]) : '';
        }
        $id = $row['id'] ?? '';
        if ($id !== '') {
            $rows[$id] = $row;
        }
    }

    fclose($fh);
    return ['headers' => $headers, 'rows' => $rows];
}

function read_menu_csv($path) {
    $fallback = [
        'title' => ['es' => 'Catalogo del proyecto', 'en' => 'Project catalog'],
        'open' => ['es' => 'Abrir documento', 'en' => 'Open document'],
        'request' => ['es' => 'Pedir traduccion', 'en' => 'Request translation'],
        'home' => ['es' => 'Inicio', 'en' => 'Home'],
        'projects' => ['es' => 'Proyectos', 'en' => 'Projects'],
        'catalog' => ['es' => 'Catalogo general', 'en' => 'Main catalog'],
        'top' => ['es' => 'Arriba', 'en' => 'Top'],
    ];

    if (!is_file($path)) {
        return $fallback;
    }

    $fh = fopen($path, 'r');
    if (!$fh) {
        return $fallback;
    }

    $headers = [];
    $rows = $fallback;
    $line_no = 0;

    while (($data = fgetcsv($fh, 0, ';')) !== false) {
        $line_no++;
        if ($line_no === 1) {
            $headers = array_map(function ($item) {
                return strtolower(trim((string)$item));
            }, $data);
            continue;
        }

        if (!$headers || count($data) === 0) continue;
        $key = trim((string)($data[0] ?? ''));
        if ($key === '') continue;
        if (!isset($rows[$key])) $rows[$key] = [];

        foreach ($headers as $i => $lang) {
            if ($i === 0 || $lang === '' || $lang === 'key') continue;
            $value = trim((string)($data[$i] ?? ''));
            if ($value !== '') {
                $rows[$key][$lang] = $value;
            }
        }
    }

    fclose($fh);
    return $rows;
}

function menu_text($menu, $key, $lang) {
    if (isset($menu[$key][$lang]) && $menu[$key][$lang] !== '') {
        return $menu[$key][$lang];
    }
    if (isset($menu[$key]['en']) && $menu[$key]['en'] !== '') {
        return $menu[$key]['en'];
    }
    if (isset($menu[$key]['es']) && $menu[$key]['es'] !== '') {
        return $menu[$key]['es'];
    }
    return $key;
}

function parse_project_file($filename) {
    if (preg_match('/^([A-Za-z]{2})_(\d+)(?:_|-|\s)?(.*?)\.(pdf|html|htm|mp3|wav)$/i', $filename, $m)) {
        return [
            'lang' => normalize_lang($m[1]),
            'id' => (string)intval($m[2]),
            'slug' => trim($m[3], "_- \t\n\r\0\x0B"),
            'ext' => strtolower($m[4]),
            'file' => $filename,
            'prefixed' => true,
        ];
    }

    if (preg_match('/^(\d+)(?:_|-|\s)?(.*?)\.(pdf|html|htm|mp3|wav)$/i', $filename, $m)) {
        return [
            'lang' => 'generic',
            'id' => (string)intval($m[1]),
            'slug' => trim($m[2], "_- \t\n\r\0\x0B"),
            'ext' => strtolower($m[3]),
            'file' => $filename,
            'prefixed' => false,
        ];
    }

    return null;
}

function best_lang_for_doc($doc, $preferred) {
    if (isset($doc['files'][$preferred]['pdf'])) return $preferred;
    if (isset($doc['files']['en']['pdf'])) return 'en';
    if (isset($doc['files']['es']['pdf'])) return 'es';
    return null;
}

function title_for_doc($doc, $cat_rows, $preferred) {
    $id = $doc['id'];
    $row = $cat_rows[$id] ?? [];
    $candidates = [$preferred, 'en', 'es'];

    foreach ($candidates as $lang) {
        $value = $row[$lang] ?? '';
        if ($value !== '') return $value;
    }

    if (isset($doc['files']['es']['pdf'])) {
        return clean_title_from_filename($doc['files']['es']['pdf']);
    }

    if (isset($doc['base_file'])) {
        return clean_title_from_filename($doc['base_file']);
    }

    if (isset($doc['generic_file'])) {
        return clean_title_from_unprefixed_filename($doc['generic_file']);
    }

    return clean_title_from_slug('Documento ' . $id);
}

$cat = read_catalog_cat($dir . DIRECTORY_SEPARATOR . 'catalogo.cat');
$menu = read_menu_csv($dir . DIRECTORY_SEPARATOR . 'index.csv');
$docs = [];

foreach (scandir($dir) as $file) {
    if ($file === '.' || $file === '..') continue;
    $parsed = parse_project_file($file);
    if (!$parsed) continue;

    $id = $parsed['id'];
    if (!isset($docs[$id])) {
        $docs[$id] = [
            'id' => $id,
            'slug' => $parsed['slug'],
            'files' => [],
        ];
    }

    if ($docs[$id]['slug'] === '' && $parsed['slug'] !== '') {
        $docs[$id]['slug'] = $parsed['slug'];
    }

    $docs[$id]['files'][$parsed['lang']][$parsed['ext']] = $parsed['file'];

    if ($parsed['prefixed'] && !isset($docs[$id]['base_file'])) {
        $docs[$id]['base_file'] = $parsed['file'];
    }
    if (!$parsed['prefixed'] && !isset($docs[$id]['generic_file'])) {
        $docs[$id]['generic_file'] = $parsed['file'];
    }
}

uksort($docs, function ($a, $b) {
    if (is_numeric($a) && is_numeric($b)) return intval($a) <=> intval($b);
    if (is_numeric($a)) return -1;
    if (is_numeric($b)) return 1;
    return strnatcasecmp((string)$a, (string)$b);
});

$title_text = menu_text($menu, 'title', $idioma);

function current_project_url_path() {
    $script = $_SERVER['SCRIPT_NAME'] ?? '';
    $dir = rtrim(str_replace('\\', '/', dirname($script)), '/');
    return $dir === '' ? '/' : $dir . '/';
}

function project_file_path_for_get($pdf_file) {
    return current_project_url_path() . $pdf_file;
}

function md_exists_for_pdf($dir, $pdf_file) {
    $stem = pathinfo($pdf_file, PATHINFO_FILENAME);
    return is_file($dir . DIRECTORY_SEPARATOR . 'md' . DIRECTORY_SEPARATOR . $stem . '.md');
}

function open_url_for_pdf($dir, $pdf_file) {
    return rawurlencode($pdf_file);
}

function reader_url_for_pdf($pdf_file) {
    return '?doc=' . rawurlencode($pdf_file) . '&idioma=' . rawurlencode($GLOBALS['idioma']);
}

function translation_request_url($lang, $pdf_file) {
    $pdf_path = project_file_path_for_get($pdf_file);
    return '/peticion_traduccion.php?idioma=' . rawurlencode($lang) .
        '&trabajo=' . rawurlencode($pdf_path);
}

function language_button_content($lang) {
    $flag = language_flag_name($lang);
    if ($flag !== '') {
        return '<img class="flag only" src="/teorias/' . h(rawurlencode($flag)) . '" alt="' . h(language_label($lang)) . '" title="' . h(language_label($lang)) . '">';
    }

    return h(strtoupper($lang));
}

function language_has_flag($lang) {
    return language_flag_name($lang) !== '';
}

function language_flag_name($lang) {
    $code = strtoupper($lang);
    $lower = strtolower($lang);
    $candidates = [
        $code . '.png',
        $lower . '.png',
        $code . '.jpeg',
        $lower . '.jpeg',
        $code . '.jpg',
        $lower . '.jpg',
    ];

    foreach ($candidates as $name) {
        $flag_fs = dirname(dirname(__DIR__)) . DIRECTORY_SEPARATOR . $name;
        if (is_file($flag_fs)) {
            return $name;
        }
    }

    return '';
}

function language_label($lang) {
    $labels = [
        'es' => 'Espanol',
        'en' => 'English',
        'fr' => 'Francais',
        'it' => 'Italiano',
        'pt' => 'Portugues',
        'de' => 'Deutsch',
        'ar' => 'Arabic',
        'jp' => 'Japanese',
        'ru' => 'Russian',
        'ch' => 'Chinese',
    ];
    $key = strtolower((string)$lang);
    return $labels[$key] ?? strtoupper($key);
}

function audio_button_content() {
    $candidates = ['AUDIO.png', 'audio.png', 'ALTAVOZ.png', 'altavoz.png', 'SPEAKER.png', 'speaker.png', 'SONIDO.png', 'sonido.png'];
    foreach ($candidates as $name) {
        $fs = dirname(dirname(__DIR__)) . DIRECTORY_SEPARATOR . $name;
        if (is_file($fs)) {
            return '<img class="audio-icon" src="/teorias/' . h(rawurlencode($name)) . '" alt="Audio" title="Audio">';
        }
    }
    return '&#128266;';
}

function filtra_MD(string $md): string {
    $text = str_replace(["\r\n", "\r"], "\n", $md);
    $text = preg_replace('/```.*?```/s', '', $text);
    $text = preg_replace('/^(?: {4}|\t).*$/m', '', $text);
    $text = preg_replace('/!\[([^\]]*)\]\([^)]+\)/', '$1', $text);
    $text = preg_replace('/\[([^\]]+)\]\([^)]+\)/', '$1', $text);
    $text = preg_replace('/^\s*\[[^\]]+\]:\s*\S+.*$/m', '', $text);
    $text = preg_replace(['/(\*\*\*|___)(.*?)(\*\*\*|___)/s', '/(\*\*|__)(.*?)(\*\*|__)/s', '/(\*|_)(.*?)(\*|_)/s'], '$2', $text);
    $text = preg_replace('/^\s*[-\*\+]\s+/m', '', $text);
    $text = preg_replace('/^\s*\d+\.\s+/m', '', $text);
    $text = preg_replace('/^\s*>\s?/m', '', $text);
    $text = preg_replace('/`([^`]+)`/', '$1', $text);
    $text = strip_tags($text);
    $text = html_entity_decode($text, ENT_QUOTES | ENT_HTML5, 'UTF-8');
    $text = preg_replace('/\[(.*?)\]\[\d+\]/', '$1', $text);
    $text = str_replace(['\\', '*', '_', '`', '~'], '', $text);
    $text = str_replace('#', '. ', $text);
    $text = preg_replace("/[ \t]{2,}/", " ", $text);
    $text = preg_replace("/\n{3,}/", "\n\n", $text);
    return trim($text);
}

function obtenerIdiomaSintesis($codigo_iso) {
    $mapa_idiomas = [
        'es' => 'es-ES', 'en' => 'en-US', 'fr' => 'fr-FR', 'it' => 'it-IT',
        'de' => 'de-DE', 'pt' => 'pt-PT', 'ru' => 'ru-RU', 'jp' => 'ja-JP',
        'ja' => 'ja-JP', 'ch' => 'zh-CN', 'zh' => 'zh-CN', 'ar' => 'ar-SA',
    ];
    return $mapa_idiomas[strtolower((string)$codigo_iso)] ?? 'es-ES';
}

function extract_abstract_section($content, $doc_id) {
    $doc_id = preg_quote((string)$doc_id, '/');
    $pattern = '/^#\s+[A-Za-z]{2}_' . $doc_id . '\s*:[^\n]*\n+(?:^##\s+[^\n]*\n+)?(.*?)(?=^---\s*$|^#\s+[A-Za-z]{2}_\d+\s*:|\z)/msu';
    if (preg_match($pattern, $content, $m)) {
        return trim($m[1]);
    }
    return '';
}

function abstract_for_pdf($dir, $project_name, $pdf_file, $parsed_doc, $chosen_lang) {
    $stem = pathinfo($pdf_file, PATHINFO_FILENAME);
    $doc_id = $parsed_doc['id'] ?? '';
    $langs = array_unique([
        strtoupper((string)($parsed_doc['lang'] ?? '')),
        strtoupper((string)$chosen_lang),
        'EN',
        'ES',
    ]);

    $direct_candidates = [
        $dir . DIRECTORY_SEPARATOR . $stem . '.abstract',
        $dir . DIRECTORY_SEPARATOR . 'md' . DIRECTORY_SEPARATOR . $stem . '.abstract',
    ];

    foreach ($direct_candidates as $candidate) {
        if (is_file($candidate)) {
            $text = trim(file_get_contents($candidate));
            if ($text !== '') return $text;
        }
    }

    if ($doc_id === '' || !is_numeric($doc_id)) {
        return '';
    }

    foreach ($langs as $lang) {
        if ($lang === '') continue;
        $candidate = $dir . DIRECTORY_SEPARATOR . $lang . '_TOT_' . $project_name . '.abstract';
        if (!is_file($candidate)) continue;

        $section = extract_abstract_section(file_get_contents($candidate), $doc_id);
        if ($section !== '') return $section;
    }

    return '';
}

function image_for_doc($dir, $parsed_doc, $chosen_lang) {
    $doc_id = $parsed_doc['id'] ?? '';
    if ($doc_id === '' || !is_numeric($doc_id)) {
        return '';
    }

    $langs = array_unique([
        strtoupper((string)($parsed_doc['lang'] ?? '')),
        strtoupper((string)$chosen_lang),
        'EN',
        'ES',
    ]);

    foreach ($langs as $lang) {
        if ($lang === '') continue;
        $name = $lang . '_' . $doc_id . '.png';
        if (is_file($dir . DIRECTORY_SEPARATOR . 'png' . DIRECTORY_SEPARATOR . $name)) {
            return 'png/' . $name;
        }
        if (is_file($dir . DIRECTORY_SEPARATOR . $name)) {
            return $name;
        }
    }

    return '';
}

function pdf_is_catalogued($docs, $pdf_file) {
    $parsed = parse_project_file($pdf_file);
    if (!$parsed || $parsed['ext'] !== 'pdf') return false;
    $id = $parsed['id'];
    $lang = $parsed['lang'];
    return isset($docs[$id]['files'][$lang]['pdf']) &&
        $docs[$id]['files'][$lang]['pdf'] === $pdf_file;
}

if (isset($_GET['doc'])) {
    $doc_param = rawurldecode((string)$_GET['doc']);
    $pdf_file = basename($doc_param);

    if ($pdf_file !== $doc_param && $doc_param !== rawurlencode($pdf_file)) {
        http_response_code(400);
        exit("Documento no valido");
    }
    if (!preg_match('/\.pdf$/i', $pdf_file)) {
        http_response_code(400);
        exit("Archivo no valido");
    }
    if (!pdf_is_catalogued($docs, $pdf_file)) {
        http_response_code(404);
        exit("Documento no incluido en el catalogo");
    }

    $ruta_pdf = $dir . DIRECTORY_SEPARATOR . $pdf_file;
    if (!is_file($ruta_pdf)) {
        http_response_code(404);
        exit("PDF no encontrado");
    }

    if (isset($_GET['directo']) && $_GET['directo'] === '1') {
        header('Content-Type: application/pdf');
        header('Content-Length: ' . filesize($ruta_pdf));
        readfile($ruta_pdf);
        exit;
    }

    $parsed_doc = parse_project_file($pdf_file);
    $nombre_base = pathinfo($pdf_file, PATHINFO_FILENAME);
    $nombre_md = $nombre_base . '.md';
    $ruta_md = $dir . DIRECTORY_SEPARATOR . 'md' . DIRECTORY_SEPARATOR . $nombre_md;
    $no_md = isset($_GET['no_md']) && $_GET['no_md'] === '1';
    $texto_md = null;
    $idioma_js = obtenerIdiomaSintesis($parsed_doc['lang'] ?? $idioma);

    if (!$no_md && is_file($ruta_md)) {
        $texto_md = filtra_MD(file_get_contents($ruta_md));
    }

    $titulo_doc = title_for_doc($docs[$parsed_doc['id']], $cat['rows'], $idioma);
    $abstract_doc = abstract_for_pdf($dir, $project_name, $pdf_file, $parsed_doc, $idioma);
    $image_doc = image_for_doc($dir, $parsed_doc, $idioma);
    $pdf_directo = '?doc=' . rawurlencode($pdf_file) . '&directo=1';
?>
<!doctype html>
<html lang="<?php echo h($idioma); ?>">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?php echo h($titulo_doc); ?></title>
<link rel="stylesheet" href="/css/ver_trabajo.css">
<?php if ($texto_md): ?>
<script src="/css/ver_trabajo.js"></script>
<?php endif; ?>
<style>
body{margin:0;font-family:Arial,Helvetica,sans-serif;color:#17202a;background:#fff}
.viewer-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:12px 16px;border-bottom:1px solid #d9e1e8;background:#f7f9fb}
.viewer-head a,.viewer-head button{min-height:34px;border:1px solid #d9e1e8;border-radius:6px;background:#fff;color:#0f6674;text-decoration:none;font-weight:700;padding:7px 10px;cursor:pointer}
.voice-controls{display:flex;gap:8px;flex-wrap:wrap}
.viewer-title{font-weight:700}
.doc-image{max-width:980px;margin:14px auto 0}
.doc-image img{width:100%;max-height:360px;object-fit:cover;border-radius:8px;border:1px solid #d9e1e8;display:block}
.abstract-box{max-width:980px;margin:14px auto;padding:14px 16px;border-left:4px solid #0f6674;background:#f7f9fb;line-height:1.55}
.abstract-box h2{font-size:18px;margin:0 0 8px}
.abstract-box p{margin:0}
.pdf-frame{height:calc(100vh - 60px)}
.pdf-frame object{width:100%;height:100%;border:0;display:block}
#transcripcion{padding:14px 16px;border-bottom:1px solid #d9e1e8;background:#fff}
</style>
</head>
<body>
<div class="viewer-head">
    <a href="./?idioma=<?php echo h($idioma); ?>"><?php echo h($project_name); ?></a>
    <div class="viewer-title"><?php echo h($titulo_doc); ?></div>
    <?php if ($texto_md): ?>
    <div class="voice-controls">
        <button id="btnPlay" onclick="leerTexto()">Reproducir</button>
        <button id="btnPause" onclick="pausarReanudarTexto()">Pausar/Reanudar</button>
        <button id="btnStop" onclick="detenerTexto()">Detener</button>
    </div>
    <?php endif; ?>
</div>

<?php if ($image_doc !== ''): ?>
<figure class="doc-image">
    <img src="<?php echo h(str_replace('%2F', '/', rawurlencode($image_doc))); ?>" alt="<?php echo h($titulo_doc); ?>">
</figure>
<?php endif; ?>

<?php if ($abstract_doc !== ''): ?>
<section class="abstract-box">
    <h2><?php echo h(menu_text($menu, 'abstract', $idioma)); ?></h2>
    <p><?php echo nl2br(h($abstract_doc)); ?></p>
</section>
<?php endif; ?>

<?php if ($texto_md): ?>
<div id="transcripcion"></div>
<script>
document.addEventListener("DOMContentLoaded", () => {
    inicializarLectura(<?php echo json_encode($texto_md, JSON_UNESCAPED_UNICODE); ?>, "<?php echo h($idioma_js); ?>");
});
</script>
<?php endif; ?>

<div class="pdf-frame">
    <object data="<?php echo h($pdf_directo); ?>" type="application/pdf">
        <p><a href="<?php echo h($pdf_directo); ?>" target="_blank">Descargar PDF</a></p>
    </object>
</div>
</body>
</html>
<?php
    exit;
}
?>
<!doctype html>
<html lang="<?php echo h($idioma); ?>">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?php echo h($project_name . ' - ' . $title_text); ?></title>
<link rel="stylesheet" href="/css/catalogo.css">
<style>
body{font-family:Arial,Helvetica,sans-serif;margin:0;color:#17202a;background:#fff}
.wrap{max-width:1100px;margin:0 auto;padding:28px 16px 44px}
.topbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;border-bottom:1px solid #d9e1e8;padding-bottom:16px;margin-bottom:18px}
.topbar a,.pill{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:8px 12px;border:1px solid #d9e1e8;border-radius:6px;text-decoration:none;color:#0f6674;background:#fff;font-weight:700}
.pill.flag-pill{width:44px;padding:3px}
.pill.active{background:#0f6674;color:#fff;border-color:#0f6674}
h1{font-size:30px;line-height:1.15;margin:0 0 14px}
.note{background:#fff8ed;border-left:4px solid #8a5a00;padding:12px 14px;margin:16px 0 22px}
.grid{display:grid;gap:12px}
.card{border:1px solid #d9e1e8;border-radius:8px;padding:15px;background:#f7f9fb}
.card h2{font-size:18px;margin:0 0 10px}
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.button{display:inline-flex;align-items:center;min-height:36px;padding:8px 12px;border-radius:6px;background:#0f6674;color:#fff;text-decoration:none;font-weight:700}
.reader-button{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:6px;border:1px solid #0f6674;background:#fff;color:#0f6674;text-decoration:none;font-size:18px;font-weight:700}
.audio-icon{width:20px;height:20px;object-fit:contain;display:block}
.lang{display:inline-flex;align-items:center;min-height:30px;padding:5px 9px;border:1px solid #d9e1e8;border-radius:6px;color:#0f6674;text-decoration:none;background:#fff}
.flag{width:36px;height:25px;object-fit:cover;margin-right:6px;border:1px solid #d9e1e8;border-radius:2px}
.flag.only{margin-right:0}
.muted{color:#60707c}
</style>
</head>
<body id="top">
<main class="wrap">
    <h1><?php echo h($project_name); ?></h1>

    <nav class="topbar" aria-label="Navigation">
        <a href="https://estradad.es"><?php echo h(menu_text($menu, 'home', $idioma)); ?></a>
        <a href="/teorias/pdf/"><?php echo h(menu_text($menu, 'projects', $idioma)); ?></a>
        <a href="/catalogo.php"><?php echo h(menu_text($menu, 'catalog', $idioma)); ?></a>
        <?php foreach ($idiomas_soportados as $lang): ?>
            <?php $lang_has_flag = language_has_flag($lang); ?>
            <a class="pill <?php echo $lang_has_flag ? 'flag-pill ' : ''; ?><?php echo $idioma === $lang ? 'active' : ''; ?>" href="?idioma=<?php echo h($lang); ?>" aria-label="<?php echo h(language_label($lang)); ?>" title="<?php echo h(language_label($lang)); ?>">
                <?php echo language_button_content($lang); ?>
            </a>
        <?php endforeach; ?>
    </nav>

    <section class="grid">
    <?php foreach ($docs as $doc): ?>
        <?php
            $main_lang = best_lang_for_doc($doc, $idioma);
            if ($main_lang === null) {
                continue;
            }
            $main_pdf = $doc['files'][$main_lang]['pdf'];
            $title = title_for_doc($doc, $cat['rows'], $idioma);
            $open_url = open_url_for_pdf($dir, $main_pdf);
            $reader_url = reader_url_for_pdf($main_pdf);
            $has_md = md_exists_for_pdf($dir, $main_pdf);
            $show_request = $idioma !== 'es' && $main_lang !== $idioma;
        ?>
        <article class="card">
            <h2><?php echo h($doc['id'] . ' - ' . $title); ?></h2>
            <div class="actions">
                <?php if ($main_pdf): ?>
                    <?php if ($has_md): ?>
                        <a class="reader-button" href="<?php echo h($reader_url); ?>" aria-label="Audio" title="Audio"><?php echo audio_button_content(); ?></a>
                    <?php endif; ?>
                    <a class="button" href="<?php echo h($open_url); ?>"><?php echo h(menu_text($menu, 'open', $idioma)); ?> <?php echo strtoupper(h($main_lang)); ?></a>
                    <?php if ($show_request): ?>
                        <a class="lang" href="<?php echo h(translation_request_url($idioma, $main_pdf)); ?>"><?php echo h(menu_text($menu, 'request', $idioma)); ?> <?php echo strtoupper(h($idioma)); ?></a>
                    <?php endif; ?>
                <?php endif; ?>
            </div>
        </article>
    <?php endforeach; ?>
    </section>

    <p style="margin-top:24px"><a href="#top"><?php echo h(menu_text($menu, 'top', $idioma)); ?></a></p>
</main>
</body>
</html>
