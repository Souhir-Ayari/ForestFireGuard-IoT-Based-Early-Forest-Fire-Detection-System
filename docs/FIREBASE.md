# Configurer Firebase (Firestore)

Tant que Firebase n'est pas configuré, le serveur garde les données **en mémoire**
(elles sont perdues au redémarrage). Ces étapes activent le stockage permanent.

1. Aller sur <https://console.firebase.google.com> → **Ajouter un projet**
   (ex. `forestfireguard`). Google Analytics n'est pas nécessaire.
2. Menu **Build → Firestore Database → Créer une base de données**.
   Choisir une région proche (ex. `eur3` / `europe-west`) et le **mode production**.
   Le serveur passe par le SDK Admin : il n'est pas soumis aux règles de sécurité.
3. **Paramètres du projet (⚙️) → Comptes de service → Générer une nouvelle clé privée.**
   Un fichier JSON est téléchargé.
4. Renommer ce fichier `serviceAccountKey.json` et le placer dans `server/`.
   ⚠️ Il est déjà dans `.gitignore` : **ne jamais le commiter ni le partager**.
5. Dans `server/.env` : `USE_FIREBASE=true`, puis relancer le serveur.
5 bis. Tester la connexion : double-cliquer sur `4_tester_firebase.bat`
   (ou `python scripts/test_firebase.py` dans `server/`). Le message
   `OK : Firebase fonctionne (écriture, lecture et suppression).` doit s'afficher.
6. Vérifier : `http://localhost:8000/api/health` doit afficher `"storage": "firebase (firestore)"`.
7. Envoyer quelques mesures (simulateur ou Wokwi), puis ouvrir la console Firestore :
   les collections `measurements` et `alerts` apparaissent.

## Quotas gratuits

L'offre gratuite autorise 50 000 lectures et 20 000 écritures par jour. Le serveur ne lit donc Firestore
qu'au démarrage, puis répond au dashboard avec les données gardées en mémoire. Conséquence : un document
modifié ou supprimé à la main dans la console n'est pris en compte qu'après un **redémarrage du serveur**.

Chaque mesure est une écriture : 3 capteurs qui envoient toutes les 2 s atteignent la limite d'écritures
en 3 h 30 environ. Arrêter les simulateurs après les tests.

## Structure des documents

`measurements` :
```json
{
  "device_id": "esp32-node-1",
  "temperature": 24.1, "humidity": 58.0, "smoke": 7.3,
  "timestamp": "2026-10-26T16:10:12.345+00:00",
  "risk": { "level": 0, "label": "faible", "source": "règles+ia", "reasons": [] }
}
```

`alerts` :
```json
{
  "device_id": "esp32-node-1", "timestamp": "...", "level": 2, "label": "élevé",
  "message": "Risque élevé : fumée très élevée (75 %)",
  "temperature": 47.4, "humidity": 17.4, "smoke": 75.0
}
```

`devices` (l'identifiant du document est celui du capteur) :
```json
{
  "id": "esp32-sud", "name": "Capteur Sud", "zone": "Sud", "lat": 36.76, "lng": 8.685,
  "installed_at": "2026-12-24", "status": "en ligne", "configured": true, "last_seen": "..."
}
```
`last_seen` n'est écrit qu'une fois par minute environ, pour économiser les écritures.
`lat` et `lng` sont mis à jour par le GPS du capteur, s'il s'est déplacé de plus de 20 m.

`history` (un document par capteur et par heure, ex. `esp32-sud_2026122415`, heure UTC) : un résumé par
minute, utilisé pour les courbes 1 h / 24 h / 7 jours. La fumée et le risque y sont des maximums.

Chaque alerte contient aussi `status` (`nouvelle`, `vue` ou `traitée`), `comment` et `updated_at`.

`commands` : commandes envoyées aux ESP32 (`command`, `value`, `status` : `envoyée`, `exécutée` ou `refusée`).

Avec la connexion activée (voir [CONNEXION.md](CONNEXION.md)), les alertes contiennent aussi `updated_by` et les
commandes `sent_by`.

`weather` : météo officielle de chaque capteur, un document toutes les 10 min.
