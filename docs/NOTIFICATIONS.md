# Configurer les notifications (Telegram et e-mail)

Le serveur prévient quand un risque devient **élevé** ou qu'un capteur passe **hors ligne**
(au maximum un message par capteur et par type d'alerte toutes les 5 minutes).
Les deux canaux sont facultatifs et indépendants.

⚠️ Le token Telegram et le mot de passe d'application sont **secrets**. Ils vont uniquement dans
`server/.env` (ignoré par Git), jamais dans `.env.example`, sur GitHub, dans un message ou une capture d'écran.

## Telegram

1. Dans Telegram, chercher **@BotFather** (badge bleu de vérification) et lui envoyer `/newbot`.
2. Choisir un nom, puis un identifiant qui finit par `bot`. BotFather répond avec un **token**.
3. Ouvrir la conversation avec le nouveau bot et lui envoyer « bonjour » (obligatoire : un bot ne peut pas
   écrire en premier).
4. Ouvrir `server/.env` et ajouter :
   ```
   TELEGRAM_BOT_TOKEN=le token donné par BotFather
   ```
5. Lancer `6_tester_notifications.bat` : il affiche la ligne `TELEGRAM_CHAT_ID=...` à ajouter dans `server/.env`.
6. Relancer `6_tester_notifications.bat` : le message de test arrive sur le téléphone.

Token divulgué par erreur : envoyer `/revoke` à @BotFather pour le remplacer.

## E-mail (Gmail)

1. Activer la **validation en deux étapes** du compte Google (obligatoire).
2. Créer un mot de passe d'application : <https://myaccount.google.com/apppasswords>.
3. Ajouter dans `server/.env` :
   ```
   EMAIL_USER=adresse Gmail qui envoie
   EMAIL_APP_PASSWORD=les 16 lettres (pas le mot de passe habituel)
   EMAIL_TO=adresse qui reçoit
   ```
4. Lancer `6_tester_notifications.bat`.

## Ensuite

**Redémarrer le serveur** : `server/.env` n'est lu qu'au démarrage. Le dashboard affiche alors
« 📩 Telegram », « 📩 E-mail » ou les deux.
