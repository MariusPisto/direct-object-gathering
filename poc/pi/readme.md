# Test YOLOv8n sur Raspberry Pi 4 (CPU) avec l'OAK-D comme caméra

Détection (souris, stylo, télécommande, bouteille) en temps réel :
**OAK-D** (capture + recadrage 320×320) → **CPU de la Pi** (TFLite INT8) → détections dans le terminal.

## Fichiers (`pi/`)
| Fichier | Rôle |
|---|---|
| `yolov8n_320_pi_int8.tflite` | Modèle INT8 (`best_full_integer_quant.tflite`, le même que celui du Coral avant compilation Edge TPU) |
| `test_pi_live.py` | Script de test : pilotage caméra + mesures de temps, latence et température |

## 1. Se connecter à la Pi (câble Ethernet direct, depuis Windows)
La Pi n'a pas d'IPv4 sur l'Ethernet : on passe par son adresse IPv6 locale (fixe).
```powershell
ssh dog@fe80::8aa2:9eff:feb3:123f%<n>
```
Les fichiers sont **déjà sur la Pi** dans `~/bench/`. À recopier seulement si le script ou le modèle a été modifié
(ou sur une autre Pi), avec des crochets obligatoires en IPv6 :
```powershell
scp yolov8n_320_pi_int8.tflite test_pi_live.py "dog@[fe80::8aa2:9eff:feb3:123f%<n>]:~/bench/"
```

## 2. Préparer la Pi (à chaque démarrage)
```bash
sudo date -s "AAAA-MM-JJ HH:MM:SS"                                          # la Pi n'a pas internet, l'horloge dérive
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq                   # doit afficher 1800000 x4
vcgencmd measure_temp                                                       # attendre < 55 °C avant de mesurer
```
Les paquets (numpy, opencv-python-headless, ai-edge-litert, depthai) et la règle USB de l'OAK-D sont **déjà installés**.

## 3. Lancer le test
Brancher l'OAK-D sur un port **USB bleu** de la Pi, puis :
```bash
cd ~/bench
python3 -u test_pi_live.py yolov8n_320_pi_int8.tflite oak <intervalle_ms> <fps_capteur> | tee -i resultats.txt
# ex. : python3 -u test_pi_live.py yolov8n_320_pi_int8.tflite oak 100 30 | tee -i pi_oak_100ms.txt
```
Par défaut : intervalle 100 ms, capteur 30 FPS. Les FPS du capteur ne se règlent qu'au lancement.

Commandes pendant le test (taper puis **Entrée**) :
| Commande | Effet |
|---|---|
| `i 500` | une prédiction toutes les 500 ms (min = 1000 / FPS capteur) |
| `off` / `on` | arrête / relance le capteur |
| `q` ou Ctrl+C | quitte et affiche le résumé |

## 4. Lire les résultats
Toutes les 5 s : prédictions/s, inférence, température, fréquence CPU. À la fin : médianes et p95 (prétraitement, inférence, post-traitement), **latence capteur → détections**, cadence, température et `throttled`.

**Une mesure est valide seulement si** `throttled=0x0` et la fréquence reste à 1800 MHz.
Pour comparer des réglages : **une mesure de ~60 s par intervalle**, sans changer d'intervalle pendant la mesure.

Premiers résultats (INT8, 4 threads, 1,8 GHz) : inférence ≈ **40 ms**, latence ≈ **80 ms**, max ≈ **22 prédictions/s**.
Attention : à pleine cadence (`i 33`) sans refroidissement, la Pi atteint ~82 °C en 2 min et bride (`0x80008`).
