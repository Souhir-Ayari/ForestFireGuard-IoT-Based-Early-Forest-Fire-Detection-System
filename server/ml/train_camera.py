"""Entraînement du modèle de la caméra : photo -> normal / fumée / feu.

Apprentissage par transfert : MobileNetV3, déjà entraîné par Google sur des millions de photos,
transforme chaque image en 960 nombres. On entraîne seulement la dernière couche (une régression
logistique) sur nos photos de feu, de fumée et de paysages normaux.

Le résultat, ml/camera.onnx, est déjà dans le projet : ce script n'est utile que pour refaire
l'entraînement. Il demande en plus (environnement séparé conseillé) :
    pip install tensorflow-cpu tf2onnx scikit-learn pillow
Photos : https://github.com/DeepQuestAI/Fire-Smoke-Dataset (à décompresser)

Lancement (depuis server/) : python ml/train_camera.py chemin/vers/FIRE-SMOKE-DATASET
"""
import sys
from pathlib import Path

import numpy as np
import tensorflow as tf
import tf2onnx
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler

OUTPUT = Path(__file__).resolve().parent / "camera.onnx"
FOLDERS = ["Neutral", "Smoke", "Fire"]  # même ordre que LABELS dans app/camera.py
LABELS = ["normal", "fumée", "feu"]
SIZE = 224


def load(folder: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Images, étiquettes, et empreintes qui servent à repérer les photos en double."""
    images, labels, prints = [], [], []
    for label, name in enumerate(FOLDERS):
        for path in sorted((folder / name).glob("*")):
            image = Image.open(path).convert("RGB")
            images.append(np.asarray(image.resize((SIZE, SIZE), Image.BILINEAR), np.float32))
            gray = np.asarray(image.convert("L").resize((9, 8)), int)
            prints.append((gray[:, 1:] > gray[:, :-1]).ravel())
            labels.append(label)
    return np.stack(images), np.array(labels), np.array(prints)


def main() -> None:
    dataset = Path(sys.argv[1])
    x_train, y_train, p_train = load(dataset / "Train")
    x_test, y_test, p_test = load(dataset / "Test")

    # Une photo de test presque identique à une photo d'entraînement fausserait l'évaluation
    distance = (p_train[:, None] != p_test[None]).sum(axis=2).min(axis=1)
    keep = distance > 4
    print(f"{(~keep).sum()} photos d'entraînement retirées (doubles du test)")
    x_train, y_train = x_train[keep], y_train[keep]

    base = tf.keras.applications.MobileNetV3Large(
        input_shape=(SIZE, SIZE, 3), include_top=False, weights="imagenet", pooling="avg"
    )
    # Chaque photo est aussi apprise en miroir
    features = np.concatenate([
        base.predict(x_train, batch_size=64, verbose=0),
        base.predict(x_train[:, :, ::-1], batch_size=64, verbose=0),
    ])
    scaler = StandardScaler().fit(features)
    head = LogisticRegression(C=0.001, max_iter=1000)
    head.fit(scaler.transform(features), np.concatenate([y_train, y_train]))

    # Tout réunir dans un seul réseau : image -> 3 probabilités
    dense = tf.keras.layers.Dense(3, activation="softmax")
    model = tf.keras.Model(base.input, dense(base.output))
    weights = head.coef_ / scaler.scale_
    dense.set_weights([weights.T, head.intercept_ - weights @ scaler.mean_])

    predicted = model.predict(x_test, batch_size=64, verbose=0).argmax(axis=1)
    print(classification_report(y_test, predicted, target_names=LABELS))
    print("Matrice de confusion (lignes = réel, colonnes = prédit) :")
    print(confusion_matrix(y_test, predicted))

    signature = [tf.TensorSpec((None, SIZE, SIZE, 3), tf.float32, name="image")]
    tf2onnx.convert.from_keras(model, signature, opset=15, output_path=str(OUTPUT))
    print(f"Modèle sauvegardé dans {OUTPUT}")


if __name__ == "__main__":
    main()
