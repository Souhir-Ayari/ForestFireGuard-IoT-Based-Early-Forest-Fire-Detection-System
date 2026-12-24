# Activer la connexion au dashboard (Firebase Authentication)

Tant que `AUTH_ENABLED=false`, le dashboard est ouvert à tous. Une fois la connexion activée :

| Rôle | Voir le dashboard | Traiter les alertes | Commandes à l'ESP32, fiches des capteurs |
|------|:-:|:-:|:-:|
| `admin` | ✅ | ✅ | ✅ |
| `garde` | ✅ | ✅ | ❌ |
| compte sans rôle | ❌ | ❌ | ❌ |

## Étapes

1. <https://console.firebase.google.com> → ton projet → **Authentication** → **Commencer** (*Get started*).
2. **Mode de connexion** (*Sign-in method*) → **Adresse e-mail/Mot de passe** → **Activer** → **Enregistrer**.
3. Roue dentée → **Paramètres du projet** → **Général** → copier la **Clé API Web** (*Web API Key*).
4. À la fin de `server/.env` :
   ```
   AUTH_ENABLED=true
   FIREBASE_WEB_API_KEY=la clé API Web
   ```
5. Lancer `7_creer_compte.bat` deux fois : un compte `admin`, un compte `garde`.
   L'adresse peut être inventée (exemple : `admin@ffg.test`).
6. Redémarrer le serveur, puis recharger le dashboard.

La Clé API Web est publique : elle identifie le projet et ne donne aucun droit. Ne pas la confondre avec
`serviceAccountKey.json`, qui est secret.

## Fonctionnement

- Le dashboard envoie le jeton Firebase avec chaque appel, et le serveur le vérifie. Le rôle est écrit dans le
  compte Firebase : l'utilisateur ne peut pas le modifier.
- Changer un rôle : page **Administration** du dashboard (admin). L'effet est immédiat côté serveur ; la personne
  recharge sa page pour voir le bon affichage.
- Changer un mot de passe : relancer `7_creer_compte.bat` avec la même adresse et le même rôle.
- Les scripts lancés sur le PC du serveur (simulateur, fiches) utilisent la clé temporaire `server/.local_key`,
  recréée à chaque démarrage et ignorée par Git.
- Les mesures MQTT de l'ESP32 ne passent pas par cette connexion : le broker public reste non sécurisé.

Retour en arrière : `AUTH_ENABLED=false`, puis redémarrer le serveur.
