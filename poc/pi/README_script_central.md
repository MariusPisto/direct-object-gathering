# Tests YOLOv8n sur Raspberry Pi 4 : `script_central_pi.py`

Un seul script, trois moteurs d'inférence, même caméra (OAK-D : capteur 1352×1012, recadrage centre 320×320) et mêmes mesures.

## Commandes
| Commande | Inférence | Modèle | Source | Intervalle | FPS capteur |
|---|---|---|---|---|---|
| `python3 -u script_central_pi.py -pi oak` | CPU Pi | `yolov8n_320_pi_int8.tflite` | oak | 200 ms | 10 |
| `python3 -u script_central_pi.py -pi oak 100 30` | CPU Pi | `yolov8n_320_pi_int8.tflite` | oak | 100 ms | 30 |
| `python3 -u script_central_pi.py -pi webcam` | CPU Pi | `yolov8n_320_pi_int8.tflite` | webcam | 200 ms | 10 |
| `python3 -u script_central_pi.py -coral oak` | Coral | `yolov8n_coral_edgetpu.tflite` | oak | 200 ms | 10 |
| `python3 -u script_central_pi.py -coral webcam` | Coral | `yolov8n_coral_edgetpu.tflite` | webcam | 200 ms | 10 |
| `python3 -u script_central_pi.py -oak oak` | OAK-D | `yolov8_oak.rvc_v2.tar.xz` | oak | 200 ms | 10 |

Forme générale : `-pi|-coral|-oak oak|webcam [intervalle_ms] [fps_capteur]`.
Le mode et la source sont obligatoires ; intervalle et FPS sont optionnels (défauts : 200 ms, 10 FPS). `-oak` n'accepte que `oak`.
Les modèles et le dossier `coral_libs/` (TFLite 2.13 + NumPy 1.26 pour le Coral) doivent être à côté du script, dans `~/bench/`.
Ajouter `| tee -i resultats.txt` pour garder une copie des résultats.

## Configurations testées
| Config | Plateforme | Option du script | Modèle | Précision | Runtime | État |
|---|---|---|---|---|---|---|
| C1 | OAK-D | `-oak` | `yolov8_oak.rvc_v2.tar.xz` (archive Hub, `.superblob`) | FP16 | DepthAI | ✅ |
| C2 | Pi 4 + Coral | `-coral` | `yolov8n_coral_edgetpu.tflite` | INT8 | `tflite_runtime` 2.13 + `libedgetpu` (TF 2.13) | ✅ |
| C3 | Pi 4 seul | à ajouter | `best_float32.tflite` | FP32 | TFLite (`ai_edge_litert`) | ⏳ |
| C4 | Pi 4 seul | `-pi` | `yolov8n_320_pi_int8.tflite` | INT8 | TFLite (`ai_edge_litert`, XNNPACK 4 threads) | ✅ |
| C5 | Pi 4 seul | à ajouter | `best.onnx` | FP32 | ONNX Runtime | ⏳ |

### Où se fait chaque étape
| Étape | C1 `-oak` | C2 `-coral` | C4 `-pi` (et C3, C5) |
|---|---|---|---|
| Capture (1352×1012 @ FPS capteur) | OAK-D | OAK-D | OAK-D |
| Recadrage centre + réduction 320×320 | OAK-D (ISP) | OAK-D (ISP) | OAK-D (ISP) |
| Robinet : 1 image par intervalle | OAK-D (nœud Script) | OAK-D (nœud Script) | OAK-D (nœud Script) |
| Transfert USB vers la Pi | détections seules | image 320×320 (~300 Ko) | image 320×320 (~300 Ko) |
| Prétraitement (BGR → RGB, /255, quantification) | OAK-D | CPU Pi | CPU Pi |
| Inférence | OAK-D (Myriad X) | Coral (Edge TPU) | CPU Pi |
| Décodage des boîtes + NMS | OAK-D | CPU Pi | CPU Pi |
| Affichage / mesures | Pi | Pi | Pi |

Avec la source `webcam` (C2, C4 seulement) : capture sur la webcam, puis recadrage, réduction et robinet sur le CPU de la Pi.

### C1 : tout dans l'OAK-D (`-oak`)
```
Capteur -> ISP (crop 320x320, BGR planaire) -> Script (robinet) -> DetectionNetwork (Myriad X, FP16)
   -> USB : détections (classe, confiance, boîte) -> Pi : lecture + affichage
```
- **Conversion / format** : `best.pt` → ONNX → OpenVINO → blob Myriad X via Luxonis HubAI, poids en **FP16**. Entrée 320×320 BGR ; division par 255 et passage BGR → RGB intégrés au réseau.
- La Pi ne calcule presque rien : elle lit les détections.

### C2 : OAK-D caméra + Coral (`-coral`)
```
Capteur -> ISP (crop 320x320) -> Script (robinet) -> USB : image -> Pi : prétraitement
   -> USB : Coral (inférence INT8) -> USB : sortie -> Pi : décodage + NMS
```
- **Conversion / format** : export Ultralytics `edgetpu` (`best.pt` → TFLite **INT8** → `edgetpu_compiler`). Fichier utilisable uniquement par le Coral.
- Prétraitement Pi : couleurs remises dans l'ordre RGB attendu par le modèle, pixels ramenés de 0–255 à 0–1, puis convertis en entiers INT8 (−128 à 127).
- Inférence Coral : les opérations compilées par `edgetpu_compiler` tournent sur l'Edge TPU ; celles non compilées (voir le `.log` du compilateur) restent sur le CPU de la Pi. Le temps mesuré inclut l'aller-retour USB avec le Coral.
- Post-traitement Pi : déquantification, conversion des boîtes, meilleure classe, seuil 0,5, NMS par classe (OpenCV, IoU 0,5).
- Le script charge `coral_libs/` (TFLite 2.13 + NumPy 1.26) car le pilote Coral (`libedgetpu` de feranick) est compilé pour TF 2.13. Le `ai_edge_litert` récent plante avec ce pilote.

### C4 : OAK-D caméra + CPU de la Pi en INT8 (`-pi`)
```
Capteur -> ISP (crop 320x320) -> Script (robinet) -> USB : image -> Pi : prétraitement -> inférence CPU INT8 -> décodage + NMS
```
- **Conversion / format** : fichier TFLite **INT8** intermédiaire de l'export Coral (avant `edgetpu_compiler`) : mêmes poids et même calibration que C2.
- Même prétraitement et même post-traitement que C2 ; seule l'inférence change de place : CPU de la Pi avec `ai_edge_litert` (XNNPACK, 4 threads).
- Même modèle INT8 que C2 avant compilation Edge TPU : la comparaison C2/C4 isole l'effet du Coral.

### C3 et C5 (à venir)
- **C3** : même pipeline que C4 avec le modèle `best_float32.tflite`. Pas de quantification au prétraitement (entrée float32 entre 0 et 1), inférence FP32. Compare FP32 et INT8 sur le même runtime.
  - **Conversion / format** : TFLite **FP32**, déjà produit par l'export de C2 (avant quantification).
- **C5** : même pipeline que C4 avec `best.onnx` et ONNX Runtime (CPU). Entrée au format NCHW (canaux en premier), sorties en pixels. Il faudra installer `onnxruntime` hors ligne sur la Pi.
  - **Conversion / format** : ONNX **FP32**, à exporter depuis le même `best.pt` (`model.export(format='onnx', imgsz=320)`).

## Pendant le test (taper puis Entrée)
| Commande | Effet |
|---|---|
| `i 500` | une prédiction toutes les 500 ms (min = 1000 / FPS capteur) |
| `off` / `on` | arrête / relance le capteur |
| `q` ou Ctrl+C | quitte et affiche le résumé |

## Avant chaque séance (la Pi perd ces réglages au redémarrage)
```bash
ssh dog@fe80::8aa2:9eff:feb3:123f%21
sudo date -s "AAAA-MM-JJ HH:MM:SS"
cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor   # doit afficher ondemand (réglage par défaut)
vcgencmd measure_temp; vcgencmd get_throttled              # < 55 °C avant de mesurer
cd ~/bench
```