# L'intelligence artificielle du projet

L'IA **informe** : elle ne baisse jamais un niveau de risque et ne supprime jamais une alerte.
Une erreur de l'IA ne peut donc pas cacher un feu détecté par les règles.

## 1. 📷 Caméra intelligente (`app/camera.py`)

Une photo → `normal`, `fumée` ou `feu`. Méthode : **apprentissage par transfert**. MobileNetV3, déjà entraîné par
Google sur des millions de photos, décrit l'image par 960 nombres ; notre dernière couche apprend à les classer.

Données : [Fire-Smoke-Dataset](https://github.com/DeepQuestAI/Fire-Smoke-Dataset), 2 700 photos d'entraînement et
300 de test. 4 photos d'entraînement presque identiques à des photos de test ont été retirées.

| 300 photos jamais vues | dit normal | dit fumée | dit feu |
|---|:-:|:-:|:-:|
| **normal** (100) | 96 | 1 | 3 |
| **fumée** (100) | 2 | 94 | 4 |
| **feu** (100) | 1 | 7 | 92 |

Exactitude : **94 %**. Seulement 3 photos dangereuses sur 200 sont prises pour normales.
L'application ajoute un seuil : alerte à partir de 60 % de probabilité (fumée + feu).
Feu → alerte élevée ; fumée → alerte modérée. La photo n'est pas enregistrée.

**Limites** : les photos viennent d'Internet, pas d'une vraie caméra de forêt. Un coucher de soleil, du brouillard ou
des feuilles d'automne peuvent tromper le modèle.

## 2. 🔮 Prédiction (`app/forecast.py`)

Un Random Forest regarde les **2 dernières minutes** et prévoit les **5 prochaines** (température, humidité, fumée).
Les règles de risque sont ensuite appliquées aux valeurs prévues. Comparaison sur des épisodes jamais vus :

| Méthode | Erreur à 5 min (temp. / humidité / fumée) | Futurs risques élevés détectés | Fausses alertes |
|---|---|:-:|:-:|
| Rien ne change | 3,5 °C / 4,6 % / 10,9 % | 0 % | 0 % |
| Ligne droite | 4,1 °C / 5,5 % / 17,5 % | 39 % | 7,7 % |
| **IA** | **2,8 °C / 3,5 % / 8,4 %** | **56 %** | **2,1 %** |

**Limites** : le modèle est entraîné sur des feux **simulés**. Un feu qui n'a pas encore commencé, ou qui démarre d'un
coup, ne peut pas être prévu. Il faudrait des mesures de vrais départs de feu.

## 3. 🕵️ Comportement anormal d'un capteur (`app/anomaly.py`)

Chaque mesure est comparée à la **météo réelle** (Open-Meteo) au même endroit. Le comportement est anormal si l'écart
dépasse **15 °C** ou **40 points d'humidité**. Causes possibles : capteur en panne, mal placé, ou feu à proximité.

C'est une **règle de comparaison**, pas un modèle entraîné : elle est simple à expliquer et à vérifier. Une première
version apprenait les habitudes de chaque capteur ; elle a été abandonnée, car un capteur faux depuis le début aurait
été jugé « normal ».

**Limites** : il faut Internet et une position GPS. La météo est une valeur moyenne pour la zone : en montagne ou en
plein soleil, un écart de quelques degrés est normal. Le vent n'est pas comparé (les arbres le freinent).

## 4. 🔥 Propagation du feu (`app/spread.py`)

Ce n'est pas de l'apprentissage mais une **simulation** (automate cellulaire) : la forêt est une grille, chaque case en
feu peut allumer ses voisines, plus facilement dans le sens du vent (formule d'Alexandridis et al., 2008) et si l'air
est sec. Vitesse du front : environ 10 % de celle du vent. La simulation est rejouée 20 fois.

Vent et humidité viennent du capteur, la direction du vent vient de la météo (ou se choisit à la main).

**Limites** : pas de relief, de végétation, de routes ni de pompiers. À ne pas utiliser pour une vraie évacuation.

## Refaire les entraînements

- Prédiction : `python ml/train_forecast.py` (automatique au premier lancement du serveur)
- Caméra : voir l'en-tête de `ml/train_camera.py` (le modèle est déjà fourni : `ml/camera.onnx`)
