# Test du modèle YOLOv8n sur le Coral USB (Windows)

Le modèle `yolov8n_320_full_edgetpu.tflite` (4 classes : mouse, pen, remote, bottle, entrée 320×320, INT8)
tourne sur le Coral USB Accelerator branché au PC. Les images viennent d'une photo, de la webcam ou de l'OAK-D.

## Contenu

| Fichier | Rôle |
|---|---|
| `yolov8n_320_full_edgetpu.tflite` | Modèle compilé pour l'Edge TPU |
| `test_coral_pc.py` | Test sur des photos : détections, temps d'inférence (médiane, p95), image annotée |
| `test_coral_live.py` | Test en temps réel avec la webcam du PC ou l'OAK-D |
| `requirements.txt` | Paquets Python à installer |

## Installation (une seule fois)

1. **Python 3.9** (64 bits) depuis python.org, par exemple 3.9.13. Cocher « Add Python to PATH ».
   Les paquets du Coral n'existent pas pour les versions plus récentes de Python sous Windows.
2. **Microsoft Visual C++ Redistributable** (x64), version récente, depuis le site de Microsoft.
3. **Pilote du Coral** : télécharger
   `https://github.com/google-coral/libedgetpu/releases/download/release-grouper/edgetpu_runtime_20221024.zip`,
   décompresser, lancer `install.bat` et répondre **N** à la question sur la fréquence maximale.
4. **Brancher le Coral** sur un port USB 3.
5. Dans un terminal, depuis ce dossier :

```
py -3.9 -m venv coral39
coral39\Scripts\activate
python -m pip install -r requirements.txt
```

## Utilisation

À chaque nouveau terminal, réactiver l'environnement : `coral39\Scripts\activate`

```
# Sur des photos
python test_coral_pc.py yolov8n_320_full_edgetpu.tflite photo1.jpg photo2.jpg

# En temps réel (q dans la fenêtre pour quitter)
python test_coral_live.py yolov8n_320_full_edgetpu.tflite webcam
python test_coral_live.py yolov8n_320_full_edgetpu.tflite oak
```
