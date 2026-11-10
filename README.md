# ⚡ LedCheat Pro - Contrôleur Clavier LED Polyvalent

**LedCheat Pro** est une application Windows complète permettant d'exploiter la **LED de verrouillage des majuscules (Caps Lock)** de votre clavier de multiples façons innovantes et discrètes : assistant IA d'examen silencieux, notifications d'applications, synchronisation musicale sur VLC et surveillance de zones d'écran / pages web.

---

## 🎯 Fonctionnalités Principales

### 1. 👁️ Mode Assistant IA (QCM / Examen / Cheat Mode)
- **Déclenchement instantané et furtif** : Appuyez sur un raccourci global personnalisable (par défaut : `Ctrl + Alt + S`).
- **Capture d'écran 100% silencieuse** : Aucune fenêtre, aucun son, aucun flash d'écran.
- **Analyse IA par vision (Google Gemini)** : Envoi direct de l'image au modèle Gemini (`gemini-2.5-flash` ou `gemini-2.0-flash`). L'IA isole la question, détermine l'option correcte et la transmet sous forme de chiffre.
- **Code de clignotement discret sur la LED de Maj** :
  - **1 clignotement** = Réponse **1** (Option A)
  - **2 clignotements rapides** = Réponse **2** (Option B)
  - **3 clignotements rapides** = Réponse **3** (Option C)
  - **4 clignotements rapides** = Réponse **4** (Option D)
  - **5 clignotements rapides** = Réponse **5** (Option E)
  - **1 flash long (400ms)** = Réponse indéterminée / Erreur
- **Restauration de l'état** : L'état initial de la touche (activée ou désactivée) est automatiquement rétabli après le clignotement pour ne pas perturber votre saisie clavier.

### 2. 🔔 Mode Surveillance d'Application PC
- Choisissez n'importe quelle application Windows en cours d'exécution (ex: `Discord.exe`, `Telegram.exe`, `WhatsApp.exe`, `msedge.exe`, `Slack.exe`, etc.).
- Détecte l'arrivée d'un nouveau message ou d'une notification via :
  - Les badges de titre (ex: `(1) Discord`, `[2] WhatsApp`, `• Telegram`, `* Slack`).
  - Le clignotement de la fenêtre en barre des tâches.
- Fait clignoter la LED du clavier dès qu'une notification est reçue (nombre de clignotements réglable).

### 3. 🎵 Mode Rythme Musique (Serveur Web VLC)
- Se connecte directement au serveur Web HTTP natif de VLC (`http://127.0.0.1:8080/requests/status.json`).
- Récupère le titre du morceau, l'état de lecture (`playing`/`paused`) et la position.
- **Pulsation rythmique WASAPI / Basses** : Fait pulser la LED en temps réel selon le rythme sonore et les impacts de basses de la musique jouée sur VLC !
- Vu-mètre audio en direct intégré à l'interface avec slider de sensibilité de déclenchement du beat.

#### ⚙️ Comment activer le serveur Web dans VLC :
1. Dans VLC, ouvrez **Outils -> Préférences**.
2. En bas à gauche, sous *Afficher les paramètres*, cochez **Tous**.
3. Dans l'arborescence à gauche, cliquez sur **Interface -> Interfaces principales**, puis cochez la case **Web**.
4. Déroulez **Interfaces principales -> Lua**, et dans la case **Mot de passe HTTP**, entrez un mot de passe (par exemple : `vlcremote`).
5. Cliquez sur **Enregistrer** et redémarrez VLC.

### 4. 🌐 Mode Surveillance de Page Web / Zone Écran
- **Outil de sélection visuel interactif (Snipping Tool)** : Cliquez sur *"Sélectionner la zone à surveiller"*, un calque translucide s'ouvre pour vous permettre d'encadrer à la souris la partie exacte de l'écran à vérifier (un prix, une enchère, un statut, un tableau de bord, une case de statut...).
- **Détection des variations visuelles** : L'application compare l'image de référence à l'état actuel toutes les $X$ secondes.
- **Alerte immédiate** : Dès qu'une modification supérieure au seuil choisi (ex: 2%) intervient, la LED de Maj clignote pour vous avertir sans que vous ayez besoin de regarder l'écran.
- Possibilité également de surveiller directement une URL web via HTTP hash.

### 5. ⚙️ Contrôle Matériel & Paramètres Avancés
- **Choix de la LED cible** :
  - `Caps Lock (Verr Maj)` *(Par défaut)*
  - `Num Lock (Verr Num)`
  - `Scroll Lock (Arrêt Défil)`
- **Banc d'essai matériel** : Boutons de test direct pour simuler 1, 2, 3, 4, 5 clignotements, pulsations beat ou inversion manuelle.
- **Minimisation dans la barre des tâches (System Tray)** : L'application tourne discrètement en arrière-plan sans encombrer la barre des tâches.
- **Mode Furtif** : Zéro son, zéro pop-up.

---

## 🚀 Démarrage Rapide

### Prérequis
- Windows 10 ou Windows 11
- Python 3.10+ (Python 3.13 pris en charge)

### Installation des dépendances
```bash
pip install -r requirements.txt
```

### Lancement
Double-cliquez sur `start_ledcheat.bat` ou exécutez dans un terminal :
```bash
python main.py
```

### Options en ligne de commande
```bash
# Tester immédiatement le clignotement de votre LED
python main.py --test

# Démarrer directement minimisé dans la barre des tâches (System Tray)
python main.py --tray
```

---

## 🔑 Configuration de la Clé API Gemini
Pour utiliser le mode Assistant IA (QCM / Examen) :
1. Obtenez une clé API gratuite sur [Google AI Studio](https://aistudio.google.com/).
2. Dans LedCheat Pro, ouvrez l'onglet **Assistant IA QCM**.
3. Collez votre clé dans le champ prévu et cliquez sur **Sauvegarder Clé**.
4. Vous pouvez tester immédiatement en appuyant sur `Ctrl + Alt + S` ou via le bouton *"Analyser l'écran maintenant"*.
