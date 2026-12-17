# MediaEater

**FR** · [EN](#english)

Petit éditeur rapide pour vidéos, photos et fichiers audio, intégré au clic droit de Windows : **couper**, **rogner**, **pivoter**, **compresser**.

*A quick video, photo and audio editor built into the Windows right-click menu: trim, crop, rotate, compress.*

<p align="center">
  <img src="docs/apercu.svg" width="760" alt="Aperçu de MediaEater : une vidéo ouverte, un cadre 4:3 tracé sur l'image, la frise de sélection en bas · MediaEater preview">
</p>

🌐 Site · Website : [mediaeater.elie.place](https://mediaeater.elie.place) · 📄 Licence : [AGPL-3.0](LICENSE) · 🪟 Windows 10 / 11 · 🐍 Python 3.8+

### En bref

- **Couper** une vidéo au début et à la fin voulus, sans ré-encodage (coupe rapide) ou à l'image près (coupe précise).
- **Rogner** une vidéo ou une photo avec un cadre libre ou un format prêt à l'emploi (16:9, 9:16, 4:3, 1:1…), avec détection automatique des **bandes noires**.
- **Pivoter** de 90° à gauche ou à droite.
- **Compresser** une vidéo sous une taille cible (10, 20, 25, 50 Mo…) pour l'envoyer sur Discord ou WhatsApp, avec découpage en plusieurs fichiers si besoin.
- **Retirer le son** d'une vidéo (bouton *Sans le son*).
- **Couper un fichier audio** (MP3, WAV, FLAC, M4A, OGG, Opus, WMA…) : forme d'onde, écoute de la sélection, coupe sans perte de qualité.
- Un seul fichier Python, **aucune installation manuelle** : les modules s'installent au premier lancement, ffmpeg est fourni par `imageio-ffmpeg`.
- Ne modifie que le registre de l'utilisateur (pas besoin d'être administrateur), et se retire en un clic.
- **Mises à jour** : au lancement, MediaEater regarde s'il existe une nouvelle version et propose de l'installer en un clic (désactivable dans le menu ⋯).

### Sommaire · Contents

- [Français](#français) : [installation](#1-installation-une-seule-fois), [couper](#2-couper-une-vidéo), [rogner](#3-rogner-une-vidéo-ou-une-photo), [pivoter](#4-pivoter), [compresser](#5-compresser-pour-envoyer-vidéo), [enregistrer](#6-enregistrer), [raccourcis](#7-raccourcis)
- [English](#english) : [setup](#1-setup-once), [trim](#2-trim-a-video), [crop](#3-crop-a-video-or-photo), [rotate](#4-rotate), [compress](#5-compress-for-sharing-video), [save](#6-save), [shortcuts](#7-shortcuts)
- [Lancer depuis le code source · Run from source](#lancer-depuis-le-code-source--run-from-source)
- [Fonctionnement · How it works](#fonctionnement--how-it-works)
- [Contenu du dépôt · Repository content](#contenu-du-dépôt--repository-content)
- [Licence · License](#licence--license)

---

## Français

### 1. Installation (une seule fois)

1. Il faut **Python 3** sur le PC ([python.org](https://www.python.org/downloads/), cocher « Add Python to PATH »).
2. Double-cliquez sur **`mediaeater.pyw`**.
   MediaEater s'ouvre et s'ajoute tout seul au clic droit de Windows. Les modules nécessaires (Pillow, ffmpeg) s'installent automatiquement au premier lancement : une petite fenêtre l'indique, et un message explique quoi faire si l'installation échoue.

Ensuite, faites un clic droit sur une vidéo, une photo ou un fichier audio → **Ouvrir avec → MediaEater**.
Vous pouvez aussi **glisser-déposer un fichier** sur la fenêtre de MediaEater pour l'ouvrir à la place du précédent.
(Le menu classique, via Maj + clic droit, propose aussi « Éditer avec MediaEater ».)
Au lancement, MediaEater regarde s'il existe une nouvelle version et propose de l'installer en un clic (désactivable dans le menu ⋯).

> Si vous déplacez le dossier, rouvrez `mediaeater.pyw` une fois pour mettre à jour le clic droit.
> Pour le retirer : menu **⋯ → Retirer MediaEater du clic droit Windows**. Il ne revient plus tout seul ; pour le remettre : menu **⋯ → Ajouter MediaEater au clic droit Windows**.

### 2. Couper une vidéo

1. Ouvrez la vidéo avec MediaEater.
2. En bas, faites glisser les **poignées colorées** de la frise pour choisir le début et la fin.
   Vous pouvez aussi vous placer au bon endroit et appuyer sur **I** (début) ou **O** (fin).
3. Appuyez sur **Espace** pour relire la sélection.
4. Enregistrez (voir § 6).

**Fichier audio** : c'est pareil. MediaEater affiche la forme d'onde du son à la place de l'image, et **Espace** fait écouter la sélection (le son est préparé quelques secondes à l'ouverture). Rogner, pivoter et compresser ne concernent que les images et les vidéos.

### 3. Rogner une vidéo ou une photo

- **Tracez un cadre** directement sur l'image, ou choisissez un format dans le panneau de droite :
  **Libre, Original, 16:9, 9:16, 4:3, 3:4, 1:1, 32:9** (touches **1 à 9**).
- Tirez les **coins** ou les **bords** pour redimensionner, glissez l'**intérieur** pour déplacer.
- La zone grisée sera supprimée. **Aucun** (ou Échap) retire le cadre.
- **Bandes noires** : MediaEater les détecte à l'ouverture et propose de les rogner (bouton **Bandes noires** ou touche **B**). En réglant le cadre à la main, ses bords s'aimantent aux limites détectées.

### 4. Pivoter

- **Pivoter** (Ctrl+R) tourne l'image de 90° à droite, **Ctrl+Maj+R** à gauche. Le cadre de rognage suit.
- Une vidéo pivotée est ré-encodée à l'enregistrement (comme pour un rognage).

### 5. Compresser pour envoyer (vidéo)

1. Cliquez sur **Compresser** (Ctrl+E).
2. Choisissez la **taille maximale** : 10, 20, 25, 50 Mo, ou une valeur libre.
3. Choisissez le format :
   - **H.264** : se lit partout (Discord, WhatsApp…) ;
   - **H.265** : environ 40 % plus efficace, mais pas lu partout.
4. MediaEater choisit seul la résolution et le nombre d'images par seconde, puis donne son verdict :
   - 🟢 **Qualité préservée**
   - 🟠 **Qualité correcte** (un peu de flou possible dans les scènes chargées)
   - 🔴 **Trop long** : il propose **Découper en N fichiers** (`nom_partie1.mp4`…) ou de raccourcir la sélection.

La compression porte sur la sélection et le cadre en cours : vous pouvez couper ou rogner d'abord, puis compresser.
Repère en H.264 sous 20 Mo, en restant lisible et fluide (720p60) : environ **1 min 10 par fichier**.

### 6. Enregistrer

| Bouton | Effet |
|---|---|
| **Enregistrer une copie** (Ctrl+S) | crée `nom_copie.ext` à côté de l'original |
| **Remplacer l'original** (Ctrl+Maj+S) | écrase le fichier, après confirmation |

- **Coupe vidéo rapide** (par défaut) : instantanée et sans perte, mais calée sur l'image clé la plus proche (quelques dixièmes de seconde d'écart possibles).
- **Coupe précise** (menu ⋯) : à l'image près, plus lente. Elle s'active automatiquement dès que vous rognez.
- Les photos gardent leur format (JPEG qualité 95, EXIF conservé). Les GIF, WebP et PNG animés restent animés.
- Les sous-titres sont conservés quand le format du fichier ne change pas.
- Les fichiers audio gardent leur format, leur qualité, leurs informations (titre, artiste…) et leur pochette. Seuls les FLAC (sans perte) et les OGG Vorbis (haute qualité) sont ré-encodés, pour une coupe exacte.

### 7. Raccourcis

| Touche | Action |
|---|---|
| Espace | Lecture / pause (dans la sélection, avec le son pour un fichier audio) |
| ← / → | −1 s / +1 s (Maj : image par image, Ctrl : 10 s) |
| Début / Fin | Aller au début / à la fin de la vidéo ou du son |
| I / O | Début / fin de la sélection |
| R (ou C) | Rogner (cadre libre) |
| B | Rogner les bandes noires |
| Ctrl+R / Ctrl+Maj+R | Pivoter à droite / à gauche |
| 1 … 9 | Choisir un format |
| Échap | Retirer le cadre |
| Ctrl+E | Compresser |
| Ctrl+S / Ctrl+Maj+S | Copie / remplacer l'original |
| Ctrl+O | Ouvrir (ou glisser-déposer un fichier) |

---

## English

### 1. Setup (once)

1. You need **Python 3** ([python.org](https://www.python.org/downloads/), tick "Add Python to PATH").
2. Double-click **`mediaeater.pyw`**.
   MediaEater opens and adds itself to the Windows right-click menu. Required modules (Pillow, ffmpeg) are installed automatically on first launch: a small window shows it, and a message explains what to do if it fails.

From then on, right-click a video, photo or audio file → **Open with → MediaEater**.
You can also **drag and drop a file** onto the MediaEater window to open it in place of the current one.
(The classic menu, Shift + right-click, also offers "Éditer avec MediaEater".)
On launch, MediaEater checks for a new version and offers to install it in one click (can be turned off in the ⋯ menu).

> If you move the folder, open `mediaeater.pyw` once to refresh the right-click entry.
> To remove it: **⋯ menu → Retirer MediaEater du clic droit Windows**. It no longer comes back by itself; to add it again: **⋯ menu → Ajouter MediaEater au clic droit Windows**.

*The interface is in French. The main buttons are: Ouvrir = Open, Sans le son = Mute, Compresser = Compress, Remplacer l'original = Overwrite original, Enregistrer une copie = Save a copy, Rogner = Crop, Aucun / Libre = None / Free.*

### 2. Trim a video

1. Open the video with MediaEater.
2. Drag the **coloured handles** on the bottom timeline to set the start and end.
   You can also move to the right spot and press **I** (in) or **O** (out).
3. Press **Space** to preview the selection.
4. Save (see § 6).

**Audio file**: same steps. MediaEater shows the waveform instead of a picture, and **Space** plays the selection with sound (the sound takes a few seconds to get ready when the file opens). Crop, rotate and compress only apply to pictures and videos.

### 3. Crop a video or photo

- **Draw a frame** straight on the picture, or pick a format in the right panel:
  **Libre (free), Original, 16:9, 9:16, 4:3, 3:4, 1:1, 32:9** (keys **1 to 9**).
- Drag the **corners** or **edges** to resize, drag the **inside** to move.
- The greyed-out area will be removed. **Aucun** (or Esc) removes the frame.
- **Black bars**: MediaEater detects them on opening and offers to crop them (**Bandes noires** button or **B** key). When you adjust the frame by hand, its edges snap to the detected limits.

### 4. Rotate

- **Pivoter** (Ctrl+R) turns the picture 90° right, **Ctrl+Shift+R** left. The crop frame follows.
- A rotated video is re-encoded when saved (as with a crop).

### 5. Compress for sharing (video)

1. Click **Compresser** (Ctrl+E).
2. Pick the **maximum size**: 10, 20, 25, 50 MB, or a custom value.
3. Pick the format:
   - **H.264**: plays everywhere (Discord, WhatsApp…);
   - **H.265**: about 40 % more efficient, but less widely supported.
4. MediaEater picks the resolution and frame rate by itself, then gives a verdict:
   - 🟢 **Quality preserved**
   - 🟠 **Decent quality** (some blur possible in busy scenes)
   - 🔴 **Too long**: it offers to **split into N files** (`name_partie1.mp4`…) or asks you to shorten the selection.

Compression applies to the current selection and crop, so you can trim or crop first, then compress.
Rule of thumb in H.264 under 20 MB while staying sharp and smooth (720p60): about **1 min 10 per file**.

### 6. Save

| Button | Effect |
|---|---|
| **Enregistrer une copie** (Ctrl+S) | creates `name_copie.ext` next to the original |
| **Remplacer l'original** (Ctrl+Shift+S) | overwrites the file, after confirmation |

- **Fast video cut** (default): instant and lossless, but snaps to the nearest keyframe (can be off by a few tenths of a second).
- **Precise cut** (⋯ menu): frame-accurate, slower. It turns on automatically as soon as you crop.
- Photos keep their format (JPEG quality 95, EXIF kept). Animated GIF, WebP and PNG stay animated.
- Subtitles are kept when the file format does not change.
- Audio files keep their format, quality, tags (title, artist…) and cover art. Only FLAC (lossless) and OGG Vorbis (high quality) are re-encoded, for an exact cut.

### 7. Shortcuts

| Key | Action |
|---|---|
| Space | Play / pause (within the selection, with sound for an audio file) |
| ← / → | −1 s / +1 s (Shift: frame by frame, Ctrl: 10 s) |
| Home / End | Go to the start / end of the video or sound |
| I / O | Selection start / end |
| R (or C) | Crop (free frame) |
| B | Crop black bars |
| Ctrl+R / Ctrl+Shift+R | Rotate right / left |
| 1 … 9 | Pick a format |
| Esc | Remove the frame |
| Ctrl+E | Compress |
| Ctrl+S / Ctrl+Shift+S | Save copy / overwrite original |
| Ctrl+O | Open (or drag and drop a file) |

---

## Lancer depuis le code source · Run from source

Le double-clic sur `mediaeater.pyw` suffit. Pour installer les dépendances à la main ou lancer depuis un terminal :

*Double-clicking `mediaeater.pyw` is enough. To install dependencies by hand or run from a terminal:*

```bat
git clone https://github.com/chr2l/MediaEater.git
cd MediaEater
py -m pip install -r requirements.txt
:: fenêtre vide · empty window
pyw mediaeater.pyw
:: ou directement avec un fichier · or straight with a file
pyw mediaeater.pyw "C:\chemin\vers\video.mp4"
```

Sans le dépôt git, la même chose est disponible en archive `.zip` sur [mediaeater.elie.place](https://mediaeater.elie.place) (code source compris, sans `MediaEater.exe`).

*Without git, the same files are available as a `.zip` on [mediaeater.elie.place](https://mediaeater.elie.place) (source included, without `MediaEater.exe`).*

## Fonctionnement · How it works

| Sujet · Topic | Détail · Details |
|---|---|
| Interface · UI | Tkinter (bibliothèque standard), suit le thème clair/sombre et la couleur d'accent de Windows · follows the Windows light/dark theme and accent colour |
| Images · Pictures | Pillow (lecture, rognage, rotation, GIF/WebP/PNG animés, EXIF conservé) |
| Vidéo · Video | ffmpeg fourni par le paquet PyPI `imageio-ffmpeg` (aucun téléchargement depuis un autre site) · shipped by the `imageio-ffmpeg` PyPI package |
| Mises à jour · Updates | Au lancement, lecture de `mediaeater.pyw` sur la branche `main` de GitHub ; si son `APP_VERSION` est plus récent, MediaEater propose de remplacer le script puis redémarre. Seule connexion de l'appli (adresse IP vue par GitHub), désactivable dans le menu ⋯. Dans un dossier git, il conseille `git pull` à la place. **Pensez à augmenter `APP_VERSION` à chaque changement publié.** · On launch, reads `mediaeater.pyw` from `main` on GitHub and offers to update when its `APP_VERSION` is newer; can be turned off in the ⋯ menu |
| Audio | ffmpeg pour la forme d'onde et la coupe ; écoute par le lecteur intégré de Windows (MCI) à partir d'une copie WAV temporaire, effacée à la fermeture · ffmpeg for the waveform and the cut; playback through the built-in Windows player (MCI) from a temporary WAV copy |
| Compression | Calcul du débit à partir de la taille cible, choix automatique de la résolution et des images par seconde (`plan_compress`) · bitrate computed from the target size |
| Clic droit · Right-click | Clés sous `HKEY_CURRENT_USER\Software\Classes` uniquement : « Ouvrir avec », menu classique (Maj + clic droit) pour les types vidéo, image et audio · per-user registry keys only, no admin rights |
| Lanceur · Launcher | `MediaEater.exe`, compilé sur place avec `csc.exe` (.NET Framework de Windows) pour afficher un nom et une icône propres ; sans lui, la commande appelle directement `pythonw.exe` · built on the spot with `csc.exe` for a proper name and icon |
| Désinstallation · Uninstall | Menu **⋯ → Retirer MediaEater du clic droit Windows** supprime toutes ces clés, puis on peut effacer le dossier · removes all those keys, then just delete the folder |

## Contenu du dépôt · Repository content

```text
MediaEater/
├── mediaeater.pyw        L'application, en un seul fichier · The whole app, one file
├── mediaeater.ico        Icône, à garder à côté du script · Icon, keep it next to the script
├── requirements.txt      Dépendances (Pillow, imageio-ffmpeg) · Dependencies
├── LICENSE               GNU AGPL v3
├── docs/
│   └── apercu.svg        Aperçu de l'interface pour ce README · UI preview for this README
└── vitrine/              Page de présentation · Showcase page (mediaeater.elie.place)
    ├── construire.py     Construit _site/ et MediaEater.zip · Builds _site/ and the zip
    ├── index.html        Page d'accueil · Home page
    ├── legal.html        Mentions légales · Legal notice
    ├── _headers          En-têtes HTTP Cloudflare Pages · Cloudflare Pages HTTP headers
    ├── robots.txt, sitemap.xml
    └── static/           CSS, icônes, polices (Inter, Fraunces, licence OFL) · fonts under OFL
```

La vitrine est publiée par Cloudflare Pages à chaque mise à jour de `main` (commande de build : `python3 vitrine/construire.py`, dossier de sortie : `_site`). Pour la prévisualiser en local : `python3 vitrine/construire.py` puis `python3 -m http.server -d _site`.

*The showcase is deployed by Cloudflare Pages on every push to `main` (build: `python3 vitrine/construire.py`, output: `_site`). Local preview: run the build, then `python3 -m http.server -d _site`.*

`MediaEater.exe` n'est pas dans le dépôt : c'est un petit lanceur recompilé sur chaque PC au premier lancement (avec le compilateur C# de Windows) pour donner un nom et une icône propres dans le clic droit. Il contient les chemins locaux du PC, il ne faut donc pas le partager.

`MediaEater.exe` is not in the repository: it is a small launcher rebuilt on each PC at first launch (with the Windows C# compiler) so the right-click entry has a proper name and icon. It holds local paths of that PC, so do not share it.

## Licence · License

MediaEater est un logiciel libre sous licence [GNU AGPL v3](LICENSE) · *MediaEater is free software under the [GNU AGPL v3](LICENSE).*
