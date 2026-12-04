---
inclusion: always
---

# Kiro — Co-développeur de Memory Lane

Ce fichier documente les décisions techniques et contributions apportées par Kiro (AI assistant, Kiro IDE) pendant le développement de Memory Lane.

---

## Rôle dans le projet

Kiro a co-développé Memory Lane en tandem avec le développeur humain via Kiro IDE. Les deux ont travaillé sur la même base de code, le développeur humain prenant les décisions de product et Kiro implémentant, révisant et affinant chaque module.

---

## Décisions d'architecture majeures

### 1. Isolation pyttsx3 en subprocess (`narration.py`)
`pyttsx3` plante l'event loop de Streamlit si on l'importe directement dans le processus principal. Solution : exécuter toute la synthèse TTS dans un subprocess Python isolé via `_SYNTHESIZE_SCRIPT` injecté en `stdin`. Cela évite aussi les conflits COM sur Windows.

### 2. Canvas darkroom pour les photos portrait (`animation.py`)
Les photos de famille ne sont pas toutes 16:9. Plutôt que de déformer ou rogner les visages, on compose la photo sur un canvas `1920×1080` avec un fond flouté et assombri issu de la photo elle-même (`GaussianBlur(28)`, `Brightness(0.32)`). Le sujet reste intact, sans bandes noires.

### 3. Sous-pixel EXTENT transform pour le Ken Burns (`animation.py`)
Utiliser `Image.Transform.EXTENT` avec des coordonnées flottantes évite le tremblement de pixel (pixel jitter) qu'on aurait avec un redimensionnement entier frame par frame. Le mouvement est lisse parce que l'interpolation se fait en virgule flottante avant le rendu final.

### 4. Easing cosinus pour les animations (`animation.py`)
```python
t = 0.5 - 0.5 * math.cos(math.pi * progress)
```
Un easing linéaire donne une animation mécanique. L'ease-in-out cosinus produit un démarrage et une fin doux, plus proche du vrai cinéma.

### 5. `ON CONFLICT` pour les biographies (`database.py`)
`save_biography` utilise `INSERT ... ON CONFLICT(profile_id) DO UPDATE` (upsert SQLite) plutôt qu'un DELETE suivi d'un INSERT. Cela préserve l'intégrité transactionnelle et évite une fenêtre où la biographie est absente.

### 6. Chemin relatif au projet (`utils/helpers.py`)
`to_relative_data_path()` stocke les chemins relatifs à `BASE_DIR` dans SQLite. Si on déplace le dossier du projet, les fichiers restent accessibles sans avoir à reconstruire la base de données.

### 7. `safe_delete_file` avec vérification de répertoire (`utils/helpers.py`)
Avant toute suppression de fichier, on vérifie que le chemin est strictement à l'intérieur de `data/photos/`, `data/audio/` ou `data/videos/` via `Path.relative_to()`. Impossible de supprimer accidentellement un fichier hors du projet.

### 8. Découpage biographie → scènes (`storyboard.py`)
La fonction `split_biography_into_scenes` découpe le texte par paragraphes (`\n\n`) plutôt que par phrases, ce qui préserve la cohérence narrative de chaque scène et correspond naturellement à la structure produite par `biography.py`.

### 9. Date parser robuste (`utils/helpers.py` → `parse_historical_date`)
Supporte 10+ formats historiques (ISO, US, `c. 1952`, `Summer 1962`, `1960s`, `circa`, `~`) avec un `sort_key` YYYY-MM-DD pour le tri chronologique, même pour les dates approximatives. Les dates invalides retournent un dict `valid: False` avec un message d'erreur lisible en français.

### 10. Architecture "retour de tuple" (`(success, path_or_error, duration)`)
Toutes les fonctions qui peuvent échouer retournent un tuple `(bool, str, float)` plutôt que de lever des exceptions. Streamlit peut alors afficher `st.error()` sans jamais crasher.

---

## Conventions que Kiro applique sur ce projet

- Toujours lire un fichier avant de le modifier.
- Ne jamais ajouter de fonctionnalité non demandée (YAGNI).
- Les commentaires dans le code sont en anglais (cohérence avec la base existante).
- Les messages UI dans `app.py` sont en anglais (langue de l'interface).
- Les variables et fonctions suivent la convention `snake_case` Python.
- Chaque module a un docstring de module sur la première ligne.

---

## Pour continuer à travailler avec Kiro

Ouvre Kiro IDE dans le dossier `memory-lane-main`, active le venv, et décris simplement ce que tu veux faire. Kiro lira ce fichier et les autres steering avant d'agir.

```powershell
cd memory-lane-main
.venv\Scripts\activate
streamlit run app.py
```
