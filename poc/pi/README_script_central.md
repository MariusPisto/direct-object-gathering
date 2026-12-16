# Tests YOLO sur Raspberry Pi 4 : `script_central_pi.py`

Un seul script pour tous les modèles et toutes les configurations, même caméra (OAK-D : capteur 1352×1012, recadrage centre 320×320) et mêmes mesures.

## Commandes
```bash
python3 -u script_central_pi.py <modèle> <mode> <source> [intervalle_ms] [fps_capteur]
```
| Argument | Valeurs possibles |
|---|---|
| `<modèle>` | `-yolov8n` (tous les modes), `-yolov11n` (`-pi32` et `-onnx` seulement pour l'instant) |
| `<mode>` | `-pi` (CPU Pi, TFLite INT8), `-pi32` (CPU Pi, TFLite FP32), `-onnx` (CPU Pi, ONNX FP32), `-coral` (Coral), `-oak` (dans l'OAK-D) |
| `<source>` | `oak` ou `webcam` (`-oak` n'accepte que `oak`) |
| `[intervalle_ms]` | temps entre deux prédictions, 200 par défaut |
| `[fps_capteur]` | images/s du capteur, 10 par défaut |

Exemples :
```bash
python3 -u script_central_pi.py -yolov8n -pi oak
python3 -u script_central_pi.py -yolov8n -coral oak 100 30
python3 -u script_central_pi.py -yolov11n -pi32 oak
```

## Configurations testées
| Config | Plateforme | Option du script | Modèle | Précision | Runtime | État |
|---|---|---|---|---|---|---|
| C1 | OAK-D | `-oak` | `yolov8_oak.rvc_v2.tar.xz` (archive Hub, `.superblob`) | FP16 | DepthAI | ✅ |
| C2 | Pi 4 + Coral | `-coral` | `yolov8n_coral_edgetpu.tflite` | INT8 | `tflite_runtime` 2.13 + `libedgetpu` (TF 2.13) | ✅ |
| C3 | Pi 4 seul | `-pi32` | `yolov8n_320_pi_fp32.tflite`, `yolo11n_320_pi_fp32.tflite` | FP32 | TFLite (`ai_edge_litert`, XNNPACK 4 threads) | ✅ |
| C4 | Pi 4 seul | `-pi` | `yolov8n_320_pi_int8.tflite` | INT8 | TFLite (`ai_edge_litert`, XNNPACK 4 threads) | ✅ |
| C5 | Pi 4 seul | `-onnx` | `yolov8n_320_pi_fp32.onnx`, `yolo11n_320_pi_fp32.onnx` | FP32 | ONNX Runtime (CPU, 4 threads) | ✅ |

### Où se fait chaque étape
| Étape | C1 `-oak` | C2 `-coral` | C3 `-pi32`, C4 `-pi`, C5 `-onnx` |
|---|---|---|---|
| Capture (1352×1012 @ FPS capteur) | OAK-D | OAK-D | OAK-D |
| Recadrage centre + réduction 320×320 | OAK-D (ISP) | OAK-D (ISP) | OAK-D (ISP) |
| Sélection des images : 1 image gardée toutes les X ms | OAK-D (nœud Script) | OAK-D (nœud Script) | OAK-D (nœud Script) |
| Transfert USB vers la Pi | détections seules | image 320×320 (~300 Ko) | image 320×320 (~300 Ko) |
| Prétraitement (BGR → RGB, /255, quantification) | OAK-D | CPU Pi | CPU Pi |
| Inférence | OAK-D (Myriad X) | Coral (Edge TPU) | CPU Pi |
| Décodage des boîtes + NMS | OAK-D | CPU Pi | CPU Pi |
| Affichage / mesures | Pi | Pi | Pi |

**Sélection des images** : le capteur produit 10 images/s, mais le script dans la caméra n'en garde qu'une toutes les 200 ms (par défaut) et jette les autres : le modèle ne reçoit donc que 5 images/s.

Avec la source `webcam` (tous sauf C1) : capture sur la webcam, puis recadrage, réduction et sélection des images sur le CPU de la Pi.

### C1 : tout dans l'OAK-D (`-oak`)
```
Capteur -> ISP (crop 320x320, BGR planaire) -> Script (sélection des images) -> DetectionNetwork (Myriad X, FP16)
   -> USB : détections (classe, confiance, boîte) -> Pi : lecture + affichage
```
- **Conversion / format** : `best.pt` → ONNX → OpenVINO → blob Myriad X via Luxonis HubAI, poids en **FP16**. Entrée 320×320 BGR ; division par 255 et passage BGR → RGB intégrés au réseau.
- La Pi ne calcule presque rien : elle lit les détections.
- **Commandes** :
```bash
python3 -u script_central_pi.py -yolov8n -oak oak
```

### C2 : OAK-D caméra + Coral (`-coral`)
```
Capteur -> ISP (crop 320x320) -> Script (sélection des images) -> USB : image -> Pi : prétraitement
   -> USB : Coral (inférence INT8) -> USB : sortie -> Pi : décodage + NMS
```
- **Conversion / format** : export Ultralytics `edgetpu` (`best.pt` → TFLite **INT8** → `edgetpu_compiler`). Fichier utilisable uniquement par le Coral.
- Prétraitement Pi : couleurs remises dans l'ordre RGB attendu par le modèle, pixels ramenés de 0–255 à 0–1, puis convertis en entiers INT8 (−128 à 127).
- Inférence Coral : les opérations compilées par `edgetpu_compiler` tournent sur l'Edge TPU ; celles non compilées (voir le `.log` du compilateur) restent sur le CPU de la Pi. Le temps mesuré inclut l'aller-retour USB avec le Coral.
- Post-traitement Pi : déquantification, conversion des boîtes, meilleure classe, seuil 0,5, NMS par classe (OpenCV, IoU 0,5).
- Le script charge `coral_libs/` (TFLite 2.13 + NumPy 1.26) car le pilote Coral (`libedgetpu` de feranick) est compilé pour TF 2.13. Le `ai_edge_litert` récent plante avec ce pilote.
- **Commandes** :
```bash
python3 -u script_central_pi.py -yolov8n -coral oak
```

### C3 : CPU de la Pi en FP32 (`-pi32`)
- Même pipeline que C4 (ci-dessous), sans quantification : l'image (0–1) va directement au modèle FP32, sur le CPU avec `ai_edge_litert` (XNNPACK, 4 threads).
- **Conversion / format** : TFLite **FP32** exporté depuis chaque `best.pt`, entrée au format NCHW 1×3×320×320 (le script détecte NCHW ou NHWC tout seul). Disponible pour YOLOv8n et YOLO11n : compare FP32 et INT8 sur le même runtime (C3/C4).
- **Commandes** :
```bash
python3 -u script_central_pi.py -yolov8n -pi32 oak
python3 -u script_central_pi.py -yolov11n -pi32 oak
```

### C4 : OAK-D caméra + CPU de la Pi en INT8 (`-pi`)
```
Capteur -> ISP (crop 320x320) -> Script (sélection des images) -> USB : image -> Pi : prétraitement -> inférence CPU INT8 -> décodage + NMS
```
- **Conversion / format** : fichier TFLite **INT8** intermédiaire de l'export Coral (avant `edgetpu_compiler`) : mêmes poids et même calibration que C2.
- Même prétraitement et même post-traitement que C2 ; seule l'inférence change de place : CPU de la Pi avec `ai_edge_litert` (XNNPACK, 4 threads).
- Même modèle INT8 que C2 avant compilation Edge TPU : la comparaison C2/C4 isole l'effet du Coral.
- **Commandes** :
```bash
python3 -u script_central_pi.py -yolov8n -pi oak
```

### C5 : CPU de la Pi avec ONNX Runtime (`-onnx`)
- Même pipeline que C4, sans quantification : l'image (0–1) est passée au format NCHW (canaux en premier) à ONNX Runtime ; les boîtes sortent en pixels.
- **Conversion / format** : ONNX **FP32** exporté depuis chaque `best.pt` (`format='onnx'`, 320×320, batch 1, sans NMS). Disponible pour YOLOv8n et YOLO11n : compare les deux modèles sur le même runtime.
- **Commandes** :
```bash
python3 -u script_central_pi.py -yolov8n -onnx oak
python3 -u script_central_pi.py -yolov11n -onnx oak
```

## Pendant le test (taper puis Entrée)
| Commande | Effet |
|---|---|
| `i 500` | une prédiction toutes les 500 ms (min = 1000 / FPS capteur) |
| `off` / `on` | arrête / relance le capteur |
| `q` ou Ctrl+C | quitte et affiche le résumé |