# sprezzature-accessibility

[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%20%C3%A0%203.13-blue.svg)](https://www.python.org/)

🇫🇷 LISEZMOI.md · [🇬🇧 README.md](README.md)

[![logo](assets/logo.png)](https://sprezzature.ai/)

Une page web est accessible quand une personne qui utilise un lecteur d'écran, qui
navigue au clavier seul (sans souris), ou qui a activé le réglage « mouvement réduit »
de son navigateur, peut malgré tout s'en servir. Ce paquet relit le code source HTML
à la recherche des erreurs qui cassent le plus souvent cette expérience, et rédige le
contenu que ces erreurs laissent le plus souvent de côté : une balise `<img>` sans
texte alternatif est aussi invisible pour un lecteur d'écran que si l'image n'existait
pas sur la page.

Laissez une [⭐️](https://github.com/warith-harchaoui/sprezzature-accessibility) sur GitHub si mon aide le mérite.

La moitié audit est un linter statique, qui rend ses constats en texte ou en JSON
(*JavaScript Object Notation*, du texte en champs nommés qu'un script sait lire : une entrée par constat, avec sa règle, sa ligne et son message) : quarante-quatre règles issues des WCAG (*Web Content
Accessibility Guidelines*, la norme du W3C (*World Wide Web Consortium*, l'organisme qui écrit les règles du web, dont le langage HTML) qui définit ce que « accessible » veut
dire pour le web) et de la *Web Accessibility Initiative, Accessible Rich Internet Applications*
(WAI-ARIA : le vocabulaire d'attributs, `role`, `aria-label` et
consorts, qui permet à un composant fait maison de se décrire aux logiciels
d'assistance), chacune décidable à la seule lecture du texte HTML. Aucun navigateur
ne s'ouvre, aucune page ne s'affiche, aucun JavaScript ne s'exécute : il n'y a donc
pas de DOM (*Document Object Model*, l'arbre d'éléments qu'un navigateur construit
en affichant une page) à inspecter. Le lint n'importe que la bibliothèque standard de
Python, et c'est ce qui le rend assez rapide pour un crochet de pré-commit ou une
étape d'intégration continue (CI) : une porte déterministe avant que la moindre
modification n'atteigne la production.

Les règles couvrent les textes alternatifs manquants, les champs de formulaire sans
étiquette, les boutons vides, les `<div>` cliquables qu'un clavier ne peut pas
atteindre, les fenêtres de dialogue sans moyen de les fermer au clavier, l'attribut
`lang` absent (ce qui casse la prononciation du lecteur d'écran), les niveaux de
titre qui sautent au lieu de s'emboîter dans l'ordre, l'état montré par la seule
couleur (un rouge et un vert qu'une personne daltonienne ne distingue pas), les
animations sans garde de mouvement réduit, cinq contrôles sur les médias
temporels (sous-titres, transcriptions, lecture automatique non muette, commandes
au clavier et langue de la piste de sous-titres), et huit contrôles sur la façon
dont un lecteur dyslexique lit le texte courant : l'espacement des lettres
resserré, le texte justifié, les longs paragraphes centrés, les longs passages en
italique ou en capitales, un interligne sous 1,5, les lignes de plus de
80 caractères, et le texte souligné qui n'est pas un lien.

Les *Web Interface Guidelines* de Vercel fournissent les autres, toutes lues dans la source. Elles
relèvent le zoom bloqué par la balise viewport, un contour de focus retiré sans remplaçant, le
collage interdit, un champ personnel sans `autocomplete` ou avec le mauvais `type`, un bouton
réduit à une icône sans nom. Elles relèvent encore un clic inerte au clavier, une étiquette
pointée vers rien, un bouton changeant de page, un texte de droite à gauche sans direction, une
page sans moyen de passer sa navigation. Le dernier groupe couvre une vidéo sans fin ni pause, une
animation CSS sourde au mouvement réduit, un thème sombre sans `color-scheme`, un en-tête collé
par-dessus le focus, du code réécrit par la traduction du navigateur, une image dont l'arrivée
fait sauter le texte.

Six de ces quarante-quatre règles disposent en plus d'une correction automatique mécanique
(`--fix`), pour que la porte répare elle-même ce qu'elle peut réparer sans risque,
au lieu de se contenter de le signaler.

La moitié fabrication rédige le texte alternatif manquant avec un modèle de vision
servi par n'importe quel serveur compatible avec l'API d'OpenAI (`mistral-5-nano`, Mistral 5 Nano, si
vous n'en nommez pas un autre), en suivant l'arbre de décision du W3C sur la
fonction des images. `--fix-alt` le fait sur place, à partir de l'image et du texte
qui l'entoure sur la même page. Avec un serveur sur votre machine, les images ne la
quittent pas. Chaque proposition reste un brouillon : une personne la relit avant
qu'elle ne soit enregistrée.

Ce paquet ne lit que du code source : il ne peut donc pas détecter ce qui n'apparaît
qu'une fois la page affichée dans un navigateur, l'ordre de parcours au clavier, le
minutage des annonces du lecteur d'écran, le contraste des couleurs sur un fond
réel. Associez-le à axe-core, Pa11y ou Lighthouse, qui pilotent un vrai navigateur,
pour cette couche-là. Les deux approches se complètent : celle-ci est la porte
rapide sans navigateur ; les autres sont la passe plus lente mais fidèle au rendu
réel.

## Comment ça marche

![Schéma de flux. En haut, le HTML que vous tenez alimente deux voies. La voie de gauche fabrique : elle lit la page autour d'une image, interroge un modèle de vision local, et réécrit l'attribut alt dans la page. La voie de droite contrôle : elle lit la source sans navigateur, tranche quarante-quatre règles, et rend ses constats en texte ou en JSON, avec le code de sortie 1 dès qu'il y en a un. Les deux voies se rejoignent en un seul résultat, une page qu'un lecteur d'écran lit et qu'un clavier atteint.](https://raw.githubusercontent.com/warith-harchaoui/sprezzature-accessibility/main/assets/comment-ca-marche.svg)

## Fonctionnalités

- 44 règles. Elles couvrent img, a, button, div/span, input, dialog, html, tabindex,
  aria, l'ordre des titres, l'état par couleur seule, les gardes motion-reduce, les
  médias temporels (sous-titres vidéo, transcription audio, lecture automatique non
  muette, commandes au clavier, langue de la piste de sous-titres), la lecture pour
  les lecteurs dyslexiques (section « La lecture pour les lecteurs dyslexiques »).
  Les *Web Interface Guidelines* de Vercel ajoutent le reste : zoom, contour de
  focus, collage, autocomplete, nom des icônes, clavier des clics, mode sombre,
  traduction, taille des images.
- Correction automatique pour 6 règles (`--fix`) : détection et insertion du
  `lang`, suppression d'aria redondant, rétrogradation du tabindex, suppression
  d'aria-hidden, ajout de la garde motion-reduce, suppression du resserrement de
  lettres. Idempotente : un second passage n'applique rien.
- Rédaction de textes alternatifs (`--fix-alt` pour une page entière,
  `sprezzature-accessibility-alt` pour une image) : six fonctions d'image
  (informative, décorative, fonctionnelle, texte, complexe, groupe), le texte de la
  page comme contexte, une sortie plafonnée à 150 caractères, des résultats mis en
  cache sur disque.
- `sprezzature-accessibility-reading` (installée aussi sous son premier nom,
  `sprezzature-accessibility-text-spacing`) : le pendant « fabrication » des
  règles de lecture. Elle génère un préréglage CSS (*Cascading Style Sheets*, les
  règles qui fixent les couleurs, les polices et les espacements d'une page)
  optionnel « lecture confortable » : les minima WCAG 1.4.12 (interligne 1,5,
  espacement des lettres et des mots, espacement des paragraphes), puis des lignes
  bornées à 70 caractères, un texte aligné sur le bord de départ, droit et dans sa
  propre casse. `--spacing-only` n'imprime que le bloc d'espacement, comme en 1.5 ;
  `--measure` règle la longueur de ligne.
- Sortie texte et JSON, composable avec jq ou tout parseur de CI.
- Code de sortie 1 sur tout constat, 0 si la page est propre, 2 sur une erreur
  d'usage, comme un chemin qui n'existe pas, un répertoire sans fichier `.html`,
  `.htm` ni `.xhtml`, ou un identifiant passé à `--ignore` qui n'est pas une
  règle. Un fichier illisible sort aussi en 2, sur une seule ligne `Error:` dans
  stderr, de même qu'un fichier qui n'est pas du texte (une image). Utilisable
  comme porte de pré-commit.
- `--json` imprime une enveloppe, `{"ok": true, "data": {...}, "error": null}`,
  qui range les constats dans `data`. Depuis la 1.8.0, `--format json` est refusé.
- Une page enregistrée en UTF-16 ou en UTF-32 est lue d'après sa marque d'ordre
  des octets (BOM, *byte-order mark*), et une correction la réécrit dans le même
  encodage.
- Python 3.10 ou plus récent. Le chemin du lint n'importe que la bibliothèque standard,
  plus `langdetect` s'il est installé (le correcteur de `html-missing-lang` s'en
  sert pour deviner la langue de la page).

## Installation

Une ligne, et c'est tout : le lint, le rédacteur de textes alternatifs, la
détection de langue, l'API (*Application Programming Interface*, une porte pour d'autres
programmes : un script envoie une page et reçoit les constats en retour) servie en HTTP (*HyperText Transfer Protocol*, l'échange de requêtes et de réponses par lequel un navigateur va chercher chaque page) et le serveur MCP (Model Context Protocol, le protocole par lequel les agents IA appellent des outils en français).

```bash
pip install sprezzature-accessibility
```

`pip install 'sprezzature-accessibility[dev]'` ajoute l'outillage de test (pytest,
ruff) et rien d'autre.

Le rédacteur a aussi besoin d'un serveur de modèles qui parle l'API d'OpenAI : `llama-server` de llama.cpp, vLLM, LM Studio, Ollama ou un fournisseur en ligne. `BEST_LLM_BASE_URL` donne son adresse (`http://localhost:11434` par défaut).
Quand le serveur tient plusieurs modèles, `BEST_LLM_VISION` nomme celui de vision.
La commande suivante vérifie ensuite ce que le rédacteur utilisera.

```bash
export BEST_LLM_BASE_URL=http://localhost:8080
sprezzature-accessibility-install-alt
```

Sans serveur sous la main, `sprezzature-accessibility-install-alt --ollama` installe
Ollama (par Homebrew, l'installateur officiel sous Linux ou winget sous Windows), le
démarre puis télécharge `mistral-5-nano` (le tag exact de ce modèle chez Ollama reste à confirmer).

Les images sont réduites avant d'être envoyées au modèle : `--resize N` limite le
plus grand côté à N pixels (1024 par défaut, 0 envoie les octets d'origine).

### Pour un crochet de pré-commit : trois paquets

Le lint a besoin de la bibliothèque standard, de click et du module d'enveloppe
d'os-helper. C'est pour cela qu'il tient dans un crochet de pré-commit, où il
tourne en quelques millisecondes, sans navigateur ni modèle derrière lui. Une
installation complète pèse surtout par les surfaces HTTP et MCP, qui ne servent à
rien dans un crochet. Un crochet installe donc le lint seul :

```bash
pip install --no-deps sprezzature-accessibility os-helper
pip install click
```

Cela fait trois paquets au-dessus d'un venv neuf : click, celui-ci et
os-helper sans ses propres dépendances, puisque le lint n'en lit que
`os_helper.envelope`. Le compte est un delta et non un total, exprès. Ce que
`venv` sème dépend de l'interpréteur et change d'une version à l'autre (3.11
ajoute setuptools, 3.13 non). Le delta est ce que ce paquet peut promettre. Sur
une telle installation, `--fix` ne peut pas deviner la langue d'une page (pas de
`langdetect`) et laisse donc `html-missing-lang` à corriger par une personne.

C'est testé à chaque poussée.
`tests/test_the_hook_install_is_the_lint_and_nothing_else.py` construit exactement
ce venv, vérifie par leur nom les paquets qui y ont atterri, et lance la commande
`sprezzature-accessibility-lint` livrée contre une page portant un défaut connu. Et
`tests/test_the_lint_stays_out_of_the_extra.py` vérifie que rien sur le chemin du
lint n'importe les dépendances de rédaction.

## Démarrage rapide

```bash
# Lint d'une page unique
sprezzature-accessibility-lint public/index.html

# Lint récursif d'un répertoire, sortie 1 sur tout constat
sprezzature-accessibility-lint public/

# Sortie JSON pour une chaîne CI : une enveloppe {ok, data, error}
sprezzature-accessibility-lint --json public/index.html

# Ignorer deux règles
sprezzature-accessibility-lint --ignore heading-skip,motion-no-reduce-guard public/

# Corriger automatiquement ce qui peut l'être
sprezzature-accessibility-lint --fix public/

# Prévisualiser ce que --fix changerait, sans écrire (sortie toujours 0)
sprezzature-accessibility-lint --fix --dry-run public/

# Rédiger sur place les textes alternatifs manquants, puis appliquer les corrections mécaniques
sprezzature-accessibility-lint --fix-alt public/

# Idem, avec des textes alternatifs rédigés en français
sprezzature-accessibility-lint --fix-alt --alt-lang fr public/

# Relire aussi les textes alternatifs présents : un nom de fichier, un texte de
# remplissage, un « logo » seul, un « image de » en tête, le texte de l'image voisine (alt-poor)
sprezzature-accessibility-lint --check-alt public/
```

`--fix-alt` rédige un texte alternatif pour chaque `<img>` qui n'en a pas, en la
traitant comme une image informative, à partir du texte qui entoure cette image dans
le même document et des noms propres qu'on y trouve. Sans `--alt-lang`, la langue
est celle du `<html lang>` de la page, à défaut celle détectée dans le texte de la
page, à défaut la locale de l'environnement (`ALT_LANG`, puis `LC_ALL`, puis
`LANG`). Les images distantes, les images absentes du disque et les
balises qui s'étendent sur plusieurs lignes sont laissées telles quelles et
signalées. Ce passage tourne avant les corrections mécaniques, si bien qu'une seule
invocation laisse la page dans son état final.

### Une image à la fois

```bash
sprezzature-accessibility-alt --kind informative photo.jpg
sprezzature-accessibility-alt --kind functional --context "Submit form" icon.png
sprezzature-accessibility-alt --kind complex --longdesc --in docs/chart.md chart.png
```

Le texte alternatif sort sur stdout. `--kind decorative` n'imprime rien et
n'appelle aucun modèle : une image décorative prend `alt=""`. `--longdesc` écrit en
plus une description longue dans `<image>.longdesc.md`. `--in DOC`, `--vocab FILE`,
`--vocab-from PATH` et `--auto-project` donnent au modèle l'orthographe des noms
propres du projet ; sans `--lang`, la langue est détectée à partir de ce texte.
`--no-cache` contourne le cache pour un passage. `make-alt` est un autre nom de la
même commande.

## Les cinq surfaces

Le même moteur répond sur cinq surfaces.

| Surface | Point d'entrée |
|---|---|
| Bibliothèque | `import sprezzature_accessibility` |
| Ligne de commande | `sprezzature-accessibility` (alias `make-a11y`) et une commande par outil |
| API HTTP (FastAPI) | `uvicorn sprezzature_accessibility.api:app`, ou `docker compose up` |
| Serveur MCP | `sprezzature-accessibility-mcp` |
| Skill d'agent | `sprezzature_accessibility/skill/`, livré dans le paquet ; `sprezzature-accessibility-skill --install` le pose là où l'agent le lit |

### Bibliothèque

```python
from pathlib import Path

from sprezzature_accessibility import describe, fix_file, fix_html, lint_file, lint_html

for f in lint_file(Path("public/index.html")):
    print(f.line, f.rule, f.message)

applied, skipped, remaining = fix_file(Path("public/index.html"), dry_run=True)

# Les deux mêmes sur une chaîne, comme les exécute l'API HTTP
findings = lint_html('<img src="a.png">')
fixed, applied, skipped, remaining = fix_html('<html><body><p>Bonjour à tous, voici une page écrite en français.</p></body></html>')

alt = describe("hero.jpg", kind="informative", lang="fr", context="Careers page hero")
```

`ALL_RULES` contient les identifiants des règles, et `severity(rule)` dit si une
règle est une erreur ou un avertissement ; `build_preset()` renvoie le CSS de
lecture. Un identifiant de `ignored` qui n'est pas une règle lève `ValueError`.
`KINDS` liste les six fonctions d'image. `describe_long` rédige la description
longue d'une image complexe. Les noms de la rédaction (`describe`, `describe_long`,
`detect_lang`, `surrounding_text` et le reste de `__all__`) sont chargés au premier
usage, si bien que `import sprezzature_accessibility` reste aussi léger que le lint.

### Ligne de commande

Une porte d'entrée, construite sur click, avec deux orthographes et cinq outils,
plus `tools` et `skill` :

```bash
sprezzature-accessibility --help          # les outils, et ce que fait chacun
sprezzature-accessibility tools           # quels outils peuvent tourner sur cette machine
sprezzature-accessibility skill           # le skill d'agent installé est-il à jour ?
sprezzature-accessibility lint public/    # identique à sprezzature-accessibility-lint public/
make-a11y lint public/                    # l'orthographe historique de la même commande
```

| Ce qu'elle fait | Sous-commande | Commande propre |
|---|---|---|
| Lint du HTML ; `--fix`, `--fix-alt`, `--check-alt`, `--dry-run`, `--json`, `--ignore`, `--alt-lang`, `--list-rules` | `lint` | `sprezzature-accessibility-lint` |
| Génère le préréglage CSS de lecture confortable (espacement WCAG 1.4.12, longueur de ligne et alignement 1.4.8) | `reading` (ou `text-spacing`) | `sprezzature-accessibility-reading` (ou `sprezzature-accessibility-text-spacing`) |
| Rédige le texte alternatif d'une image | `alt` | `sprezzature-accessibility-alt` (alias `make-alt`) |
| Vérifie le serveur de modèles du rédacteur (`--ollama` en installe un) | `install-alt` | `sprezzature-accessibility-install-alt` |
| Vérifie ou installe le skill d'agent (voir plus bas) | `skill` | `sprezzature-accessibility-skill` |

Les deux orthographes de la porte d'entrée résolvent vers le même appelable, sur
une table unique (`sprezzature_accessibility/_tools.py`), donc un outil ne peut pas
apparaître dans l'une et manquer dans l'autre. Les commandes propres à chaque outil
sont ce qu'un script ou un crochet devrait appeler. La complétion pour bash et zsh
est imprimée à la fin de `sprezzature-accessibility --help`. Toutes les commandes,
celles de chaque outil et le serveur MCP compris, sont en click : une seule mise en
page de l'aide, `-h` et `-V`, et le code de sortie 2 sur une erreur d'usage.

### API HTTP

```bash
uvicorn sprezzature_accessibility.api:app --host 127.0.0.1 --port 8000
curl -s -X POST localhost:8000/v1/lint \
  -H 'content-type: application/json' \
  -d '{"html": "<img src=\"a.png\">"}'
```

| Route | operation_id | Ce qu'elle renvoie |
|---|---|---|
| `GET /health` | `health` | `{"status": "ok"}` |
| `GET /v1/rules` | `list_rules` | Chaque règle, avec sa sévérité |
| `POST /v1/lint` | `lint_html` | Les constats sur une chaîne HTML, avec le nombre d'erreurs et d'avertissements |
| `POST /v1/fix` | `fix_html` | Le HTML avec les six corrections mécaniques appliquées (`dry_run` les compte sans rien changer), et les constats restants |
| `POST /v1/reading-css` | `reading_css` | Le préréglage CSS de lecture confortable, avec les options et les valeurs par défaut de la ligne de commande |
| `GET /v1/kinds` | `list_kinds` | Les six fonctions d'image, chacune avec son usage |
| `POST /v1/alt` | `draft_alt_text` | Un texte alternatif rédigé, et une description longue sur demande |

`POST /v1/lint` prend une chaîne, jamais une URL : aller chercher une page pour le
compte de l'appelant en ferait un proxy ouvert. `POST /v1/alt` fait exception : son
`src` est un chemin que le serveur ouvre ou une URL `http(s)` qu'il va chercher,
donc gardez ce port sur un réseau de confiance ; `docker-compose.yml` ne le publie que sur `127.0.0.1`. Il répond 502 quand le modèle local
est injoignable, 503 quand il manque à l'installation le client du modèle, 404
quand l'image ne peut pas être lue, comme fichier ou comme URL, et 413 quand elle
dépasse 64 Mo. Il répond 403 pour un chemin hors du dossier où tourne le serveur
(`SPREZZATURE_ALT_ROOT` en nomme un autre) ou pour une URL d'un réseau privé
(`SPREZZATURE_ALT_ALLOW_PRIVATE_URLS=1` l'autorise). Une liste `ignore` qui nomme une règle inexistante est refusée par
un 422, comme une chaîne HTML de plus de dix millions de caractères. La
documentation interactive est sur `/docs`.

Avec Docker, `docker compose up -d` construit l'image et sert l'API sur le port
8000, avec `./work` monté sur `/work`. `docker compose --profile alt up -d` démarre
en plus un conteneur Ollama, qui sert de serveur de modèles au rédacteur. Le
compose pose `BEST_LLM_BASE_URL=http://ollama:11434`. Pour passer à un autre
serveur compatible avec l'API d'OpenAI, changez cette adresse. Le rédacteur y
envoie chaque appel au modèle. Une erreur nomme la même adresse. Le conteneur lance
`sprezzature-accessibility-mcp` : le même port répond aux routes HTTP et au point
MCP sur `/mcp`.

### Serveur MCP

MCP (*Model Context Protocol*) permet à un hôte d'agent d'appeler ces routes comme
des outils.

```bash
sprezzature-accessibility-mcp                      # 127.0.0.1:8000
sprezzature-accessibility-mcp --host 0.0.0.0 --port 9000
```

Il sert la même application FastAPI, avec le point MCP monté sur `/mcp`. Les
outils sont les routes ci-dessus, nommés par leur `operation_id` : `health`,
`list_rules`, `lint_html`, `fix_html`, `reading_css`, `list_kinds`,
`draft_alt_text`. Les valeurs par défaut
viennent de `SPREZZATURE_ACCESSIBILITY_HOST` et `SPREZZATURE_ACCESSIBILITY_PORT`
quand elles sont définies.

### Skill d'agent

Un skill est le dossier qu'un agent lit pour savoir quand prendre un outil et quelle
commande lancer : un `SKILL.md` et les références qu'il ouvre une fois son choix
fait. Claude Code lit les skills dans `~/.claude/skills/`, OpenCode dans
`~/.opencode/skills/`. Celui-ci est livré dans le paquet, sous
`sprezzature_accessibility/skill/`, si bien que `pip install` apporte les cinq
surfaces.

```bash
sprezzature-accessibility-skill                         # rapport : la copie installée est-elle à jour ?
sprezzature-accessibility-skill --install               # la copier dans ~/.claude/skills
sprezzature-accessibility-skill --install --agent opencode   # dans ~/.opencode/skills
sprezzature-accessibility-skill --path                  # où pip l'a posé
```

`sprezzature-accessibility skill` est la même commande sous la porte d'entrée. Par
défaut elle fait un rapport et n'écrit rien ; `--install` met d'abord l'ancienne
copie de côté, dans un dossier `skills-superseded/` à côté du dossier des skills,
parce qu'un dossier laissé dans le dossier des skills est lui-même lu comme un
skill. Depuis Python, `sprezzature_accessibility.skill_path()` renvoie le dossier.

## Les règles

| Règle | Sévérité | Description |
|---|---|---|
| `img-missing-alt` | erreur | `<img>` sans attribut alt |
| `img-redundant-aria` | avertissement | `alt=""` avec un role/aria-hidden redondant |
| `a-missing-href` | erreur | `<a>` sans href (utiliser `<button>`) |
| `a-empty` | erreur | `<a>` sans nom accessible |
| `button-empty` | erreur | `<button>` sans nom accessible |
| `div-onclick` | erreur | div/span avec onclick, sans role ni tabindex |
| `input-missing-label` | erreur | `<input>`, `<select>` ou `<textarea>` sans label associé |
| `dialog-missing-close` | erreur | `<dialog>` sans moyen de fermeture |
| `html-missing-lang` | erreur | `<html>` sans attribut lang |
| `tabindex-positive` | erreur | tabindex ≥ 1 casse l'ordre du DOM |
| `aria-hidden-interactive` | erreur | aria-hidden sur un élément interactif encore focalisable |
| `heading-skip` | erreur | les titres sautent un niveau vers le bas |
| `color-only-state` | avertissement | jeton rouge/vert sans icône ni texte |
| `motion-no-reduce-guard` | avertissement | animation sans pair motion-reduce |
| `body-text-tracking-tight` | avertissement | interlettrage resserré sur du texte de lecture |
| `video-missing-captions` | erreur | `<video>` avec du son et sans `<track kind="captions">` (WCAG 1.2.2) |
| `audio-missing-transcript` | erreur | `<audio>` sans alternative textuelle (WCAG 1.2.1) |
| `track-missing-srclang` | avertissement | `<track>` sans `srclang` : langue des sous-titres inconnue |
| `media-missing-controls` | erreur | `<video>`/`<audio>` sans rien à actionner au clavier (WCAG 2.1.1) |
| `media-autoplay-sound` | erreur | `autoplay` non muet, qui couvre un lecteur d'écran (WCAG 1.4.2) |
| `body-text-justified` | avertissement | texte de lecture justifié : des rivières d'espaces (WCAG 1.4.8, F88 ; BDA) |
| `body-text-centered-long` | avertissement | paragraphe centré de 30 mots ou plus : un bord gauche en dents de scie (BDA) |
| `body-text-italic-long` | avertissement | 15 mots ou plus en italique (BDA ; RELLO et BAEZA-YATES 2013) |
| `body-text-all-caps-long` | avertissement | 15 mots ou plus en capitales, par transformation ou tapés tels quels (BDA) |
| `body-text-leading-tight` | avertissement | interligne sous 1,5 sur du texte de lecture (WCAG 1.4.8 ; BDA) |
| `body-text-line-too-long` | avertissement | lignes de plus de 80 caractères (WCAG 1.4.8 ; la BDA demande 60 à 70) |
| `text-underline-not-link` | avertissement | texte souligné qui n'est pas un lien (BDA) |
| `viewport-zoom-disabled` | erreur | balise viewport qui bloque le zoom : `user-scalable=no` ou `maximum-scale` sous 2 (WCAG 1.4.4) |
| `focus-outline-removed` | erreur | contour de focus retiré (`outline-none`, `outline: none`) sans autre indicateur à sa place (WCAG 2.4.7) |
| `input-paste-blocked` | erreur | gestionnaire `onpaste` en ligne qui annule le collage (WCAG 3.3.8) |
| `input-missing-autocomplete` | avertissement | champ e-mail, téléphone, mot de passe ou donnée personnelle nommée sans `autocomplete` (WCAG 1.3.5) |
| `input-type-generic` | avertissement | `type="text"` sur un champ dont le nom ou l'`autocomplete` annonce un e-mail, un téléphone ou une URL |
| `icon-control-unnamed` | erreur | bouton ou lien qui ne montre qu'une icône et n'a pas de nom (WCAG 4.1.2) |
| `onclick-missing-keyboard` | erreur | `onclick` en ligne sur un élément non natif, sans gestionnaire clavier (WCAG 2.1.1) |
| `label-for-missing-target` | erreur | `<label for>` qui nomme un id absent de la page (WCAG 1.3.1) |
| `button-navigates` | avertissement | `onclick` en ligne qui change de page là où un `<a href>` s'impose |
| `lang-rtl-missing-dir` | avertissement | `lang` d'une langue écrite de droite à gauche, sans `dir` (WCAG 1.3.2) |
| `page-missing-bypass` | avertissement | navigation sans repère `<main>` ni lien d'évitement (WCAG 2.4.1) |
| `video-autoplay-loop-no-pause` | erreur | `<video autoplay loop>` sans commandes ni bouton pause (WCAG 2.2.2) |
| `css-motion-no-reduce-guard` | avertissement | animation CSS dans une page qui ne lit jamais `prefers-reduced-motion` (WCAG 2.3.3) |
| `dark-mode-missing-color-scheme` | avertissement | thème sombre sans `color-scheme` déclaré : des champs clairs sur une page sombre |
| `sticky-header-no-scroll-padding` | avertissement | en-tête collé en haut sans marge de défilement : le focus atterrit dessous (WCAG 2.4.11) |
| `code-missing-translate-no` | avertissement | `<code>`, `<kbd>`, `<samp>` ou `<pre>` sans `translate="no"` |
| `img-missing-dimensions` | avertissement | `<img>` sans `width` ni `height` : le texte saute au chargement |

La sévérité est celle que rapporte l'API HTTP. La ligne de commande sort en 1 sur
tout constat, avertissements compris. Six de ces règles portent aussi un correcteur
mécanique, appliqué par `--fix`.

### La lecture pour les lecteurs dyslexiques

Huit des règles posent une seule question : le texte courant est-il composé comme
les travaux disent qu'un lecteur dyslexique lit le mieux ? Environ un lecteur sur
dix est dyslexique à un degré ou à un autre, et les mêmes réglages aident les
lecteurs malvoyants, ceux qui ont des troubles de l'attention, ou qui lisent dans
une seconde langue. Les sources sont le critère de succès WCAG 1.4.8 *Visual
Presentation* (niveau AAA : pas de justification, 80 caractères par ligne au plus,
un interligne d'au moins 1,5), le *Dyslexia Style Guide* de la *British Dyslexia
Association* (BDA : alignement à gauche, ni soulignement ni italique, pas de
capitales en bloc, interligne de 1,5, lignes de 60 à 70 caractères), RELLO et
BAEZA-YATES (2013) sur l'italique, et ZORZI et al. (2012) sur l'espacement des
lettres. Chaque règle, son seuil et ses limites connues sont dans
[`references/lint-rules.md`](https://github.com/warith-harchaoui/sprezzature-accessibility/blob/main/references/lint-rules.md).

Les règles lisent les classes Tailwind (avec leurs préfixes de point de rupture),
les attributs `style` et les blocs `<style>` de la page, en suivant la cascade : un
`text-justify` posé sur un conteneur atteint le paragraphe qu'il contient. Elles ne
lisent pas une feuille de style liée. Aucune règle ne réclame une « police pour
dyslexiques » : les études sur OpenDyslexic et Dyslexie (WERY et DILIBERTO 2017,
KUSTER et al. 2018) n'ont trouvé aucun gain de vitesse ni de justesse de lecture,
et un linter qui en exigerait une imposerait un mythe.

## Licence

La licence à trois clauses de la Berkeley Software Distribution (BSD) : la
licence BSD 3-Clause. Copyright 2026 Warith HARCHAOUI.
