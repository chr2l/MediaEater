# MediaEater

**FR** · [EN](#english)

Petit éditeur rapide pour vidéos et photos, intégré au clic droit de Windows : **couper**, **rogner**, **compresser**.

---

## Français

### 1. Installation (une seule fois)

1. Il faut **Python 3** sur le PC ([python.org](https://www.python.org/downloads/), cocher « Add Python to PATH »).
2. Double-cliquez sur **`mediaeater.pyw`**.
   MediaEater s'ouvre et s'ajoute tout seul au clic droit de Windows. Les modules nécessaires (Pillow, ffmpeg) s'installent automatiquement au premier lancement : une petite fenêtre l'indique, et un message explique quoi faire si l'installation échoue.

Ensuite, faites un clic droit sur une vidéo ou une photo → **Ouvrir avec → MediaEater**.
Vous pouvez aussi **glisser-déposer un fichier** sur la fenêtre de MediaEater pour l'ouvrir à la place du précédent.
(Le menu classique, via Maj + clic droit, propose aussi « Éditer avec MediaEater ».)

> Si vous déplacez le dossier, rouvrez `mediaeater.pyw` une fois pour mettre à jour le clic droit.
> Pour le retirer : menu **⋯ → Retirer MediaEater du clic droit Windows**. Il ne revient plus tout seul ; pour le remettre : menu **⋯ → Ajouter MediaEater au clic droit Windows**.

### 2. Couper une vidéo

1. Ouvrez la vidéo avec MediaEater.
2. En bas, faites glisser les **poignées colorées** de la frise pour choisir le début et la fin.
   Vous pouvez aussi vous placer au bon endroit et appuyer sur **I** (début) ou **O** (fin).
3. Appuyez sur **Espace** pour relire la sélection.
4. Enregistrez (voir § 5).

### 3. Rogner une vidéo ou une photo

- **Tracez un cadre** directement sur l'image, ou choisissez un format dans le panneau de droite :
  **Libre, Original, 16:9, 9:16, 4:3, 3:4, 1:1, 32:9** (touches **1 à 9**).
- Tirez les **coins** ou les **bords** pour redimensionner, glissez l'**intérieur** pour déplacer.
- La zone grisée sera supprimée. **Aucun** (ou Échap) retire le cadre.
- **Bandes noires** : MediaEater les détecte à l'ouverture et propose de les rogner (bouton **Bandes noires** ou touche **B**). En réglant le cadre à la main, ses bords s'aimantent aux limites détectées.

### Pivoter

- **Pivoter** (Ctrl+R) tourne l'image de 90° à droite, **Ctrl+Maj+R** à gauche. Le cadre de rognage suit.
- Une vidéo pivotée est ré-encodée à l'enregistrement (comme pour un rognage).

### 4. Compresser pour envoyer (vidéo)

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

### 5. Enregistrer

| Bouton | Effet |
|---|---|
| **Enregistrer une copie** (Ctrl+S) | crée `nom_copie.ext` à côté de l'original |
| **Remplacer l'original** (Ctrl+Maj+S) | écrase le fichier, après confirmation |

- **Coupe vidéo rapide** (par défaut) : instantanée et sans perte, mais calée sur l'image clé la plus proche (quelques dixièmes de seconde d'écart possibles).
- **Coupe précise** (menu ⋯) : à l'image près, plus lente. Elle s'active automatiquement dès que vous rognez.
- Les photos gardent leur format (JPEG qualité 95, EXIF conservé). Les GIF, WebP et PNG animés restent animés.
- Les sous-titres sont conservés quand le format du fichier ne change pas.

### 6. Raccourcis

| Touche | Action |
|---|---|
| Espace | Lecture / pause (dans la sélection) |
| ← / → | −1 s / +1 s (Maj : image par image, Ctrl : 10 s) |
| Début / Fin | Aller au début / à la fin de la vidéo |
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

From then on, right-click a video or photo → **Open with → MediaEater**.
You can also **drag and drop a file** onto the MediaEater window to open it in place of the current one.
(The classic menu, Shift + right-click, also offers "Éditer avec MediaEater".)

> If you move the folder, open `mediaeater.pyw` once to refresh the right-click entry.
> To remove it: **⋯ menu → Retirer MediaEater du clic droit Windows**. It no longer comes back by itself; to add it again: **⋯ menu → Ajouter MediaEater au clic droit Windows**.

*The interface is in French. The main buttons are: Ouvrir = Open, Sans le son = Mute, Compresser = Compress, Remplacer l'original = Overwrite original, Enregistrer une copie = Save a copy, Rogner = Crop, Aucun / Libre = None / Free.*

### 2. Trim a video

1. Open the video with MediaEater.
2. Drag the **coloured handles** on the bottom timeline to set the start and end.
   You can also move to the right spot and press **I** (in) or **O** (out).
3. Press **Space** to preview the selection.
4. Save (see § 5).

### 3. Crop a video or photo

- **Draw a frame** straight on the picture, or pick a format in the right panel:
  **Libre (free), Original, 16:9, 9:16, 4:3, 3:4, 1:1, 32:9** (keys **1 to 9**).
- Drag the **corners** or **edges** to resize, drag the **inside** to move.
- The greyed-out area will be removed. **Aucun** (or Esc) removes the frame.
- **Black bars**: MediaEater detects them on opening and offers to crop them (**Bandes noires** button or **B** key). When you adjust the frame by hand, its edges snap to the detected limits.

### Rotate

- **Pivoter** (Ctrl+R) turns the picture 90° right, **Ctrl+Shift+R** left. The crop frame follows.
- A rotated video is re-encoded when saved (as with a crop).

### 4. Compress for sharing (video)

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

### 5. Save

| Button | Effect |
|---|---|
| **Enregistrer une copie** (Ctrl+S) | creates `name_copie.ext` next to the original |
| **Remplacer l'original** (Ctrl+Shift+S) | overwrites the file, after confirmation |

- **Fast video cut** (default): instant and lossless, but snaps to the nearest keyframe (can be off by a few tenths of a second).
- **Precise cut** (⋯ menu): frame-accurate, slower. It turns on automatically as soon as you crop.
- Photos keep their format (JPEG quality 95, EXIF kept). Animated GIF, WebP and PNG stay animated.
- Subtitles are kept when the file format does not change.

### 6. Shortcuts

| Key | Action |
|---|---|
| Space | Play / pause (within the selection) |
| ← / → | −1 s / +1 s (Shift: frame by frame, Ctrl: 10 s) |
| Home / End | Go to the start / end of the video |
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

## Contenu du dépôt · Repository content

| Fichier · File | Rôle · Purpose |
|---|---|
| `mediaeater.pyw` | L'application (Python, Tkinter, Pillow, ffmpeg via `imageio-ffmpeg`) · The app |
| `mediaeater.ico` | Icône, à garder à côté du script · Icon, keep it next to the script |
| `requirements.txt` | Dépendances, installées toutes seules au 1er lancement · Dependencies, auto-installed on first run |
| `vitrine/` | Page de présentation publiée sur [mediaeater.elie.place](https://mediaeater.elie.place) (Cloudflare Pages, build : `python3 vitrine/construire.py`) · Showcase page |

`MediaEater.exe` n'est pas dans le dépôt : c'est un petit lanceur recompilé sur chaque PC au premier lancement (avec le compilateur C# de Windows) pour donner un nom et une icône propres dans le clic droit. Il contient les chemins locaux du PC, il ne faut donc pas le partager.

`MediaEater.exe` is not in the repository: it is a small launcher rebuilt on each PC at first launch (with the Windows C# compiler) so the right-click entry has a proper name and icon. It holds local paths of that PC, so do not share it.

## Licence · License

[GNU AGPL v3](LICENSE)
