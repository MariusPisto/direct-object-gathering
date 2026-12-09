# Test du modèle YOLOv8n Edge TPU sur le Coral USB branché au PC (Windows)
# Usage : python test_coral_pc.py yolov8n_320_full_edgetpu.tflite photo1.jpg [photo2.jpg ...]
import sys
import time
import numpy as np
import cv2
from pycoral.utils import edgetpu

classes = ['mouse', 'pen', 'remote', 'bottle']
imgSize = 320
confThresh = 0.5
iouThresh = 0.5
nbRuns = 50                      # nombre d'inférences chronométrées par image

modelPath = sys.argv[1]
imgPaths = sys.argv[2:]

# 1) Chargement : pycoral envoie le modèle au Coral (erreur si le Coral n'est pas détecté)
print('Coral(s) détecté(s) :', edgetpu.list_edge_tpus())
interpreter = edgetpu.make_interpreter(modelPath)
interpreter.allocate_tensors()
inp = interpreter.get_input_details()[0]
out = interpreter.get_output_details()[0]
print('Entrée :', inp['shape'], inp['dtype'].__name__, '| quantification', inp['quantization'])
print('Sortie :', out['shape'], out['dtype'].__name__, '| quantification', out['quantization'])


def letterbox(img):
    """Redimensionne sans déformer en 320x320, avec des bandes grises (comme Ultralytics)."""
    h, w = img.shape[:2]
    r = min(imgSize / h, imgSize / w)
    nw, nh = round(w * r), round(h * r)
    padX, padY = (imgSize - nw) // 2, (imgSize - nh) // 2
    canvas = np.full((imgSize, imgSize, 3), 114, np.uint8)
    canvas[padY:padY + nh, padX:padX + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    return canvas, r, padX, padY


for imgPath in imgPaths:
    img = cv2.imread(imgPath)
    if img is None:
        print('Image introuvable :', imgPath)
        continue

    # 2) Prétraitement : letterbox 320x320, BGR -> RGB, 0-1, puis quantification INT8
    tPre = time.perf_counter()
    lb, r, padX, padY = letterbox(img)
    x = cv2.cvtColor(lb, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    if inp['dtype'] != np.float32:
        scale, zp = inp['quantization']
        x = np.clip(np.round(x / scale + zp), np.iinfo(inp['dtype']).min, np.iinfo(inp['dtype']).max)
    x = x.astype(inp['dtype'])[None]
    tPre = (time.perf_counter() - tPre) * 1000

    # 3) Inférence sur le Coral : 5 tours de chauffe, puis nbRuns tours chronométrés
    interpreter.set_tensor(inp['index'], x)
    for _ in range(5):
        interpreter.invoke()
    times = []
    for _ in range(nbRuns):
        t0 = time.perf_counter()
        interpreter.invoke()
        times.append((time.perf_counter() - t0) * 1000)
    y = interpreter.get_tensor(out['index'])

    # 4) Post-traitement : déquantification, décodage des boîtes, NMS
    tPost = time.perf_counter()
    y = y.astype(np.float32)
    if out['dtype'] != np.float32:
        scale, zp = out['quantization']
        y = (y - zp) * scale
    y = y[0]
    if y.shape[0] > y.shape[1]:          # on veut (4 + nb classes, nb propositions)
        y = y.T
    boxes, scores = y[:4].T, y[4:].T     # (2100, 4) cx cy w h ; (2100, 4) scores
    if boxes.max() <= 2:                 # coordonnées normalisées -> pixels 320x320
        boxes = boxes * imgSize
    clsIds, confs = scores.argmax(1), scores.max(1)
    keep = confs > confThresh
    boxes, clsIds, confs = boxes[keep], clsIds[keep], confs[keep]
    xywh = np.stack([boxes[:, 0] - boxes[:, 2] / 2, boxes[:, 1] - boxes[:, 3] / 2,
                     boxes[:, 2], boxes[:, 3]], 1)
    idx = cv2.dnn.NMSBoxesBatched(xywh.tolist(), confs.tolist(), clsIds.tolist(), confThresh, iouThresh)
    idx = np.array(idx).flatten()
    tPost = (time.perf_counter() - tPost) * 1000

    # 5) Affichage des résultats et dessin des boîtes sur l'image d'origine
    times = np.array(times)
    print(f'\n=== {imgPath} ===')
    print(f'Prétraitement : {tPre:.1f} ms | Inférence Coral : médiane {np.median(times):.1f} ms, '
          f'p95 {np.percentile(times, 95):.1f} ms (sur {nbRuns} runs) | Post-traitement : {tPost:.1f} ms')
    print(f'{len(idx)} détection(s)')
    for i in idx:
        bx, by, bw, bh = xywh[i]
        x1, y1 = int((bx - padX) / r), int((by - padY) / r)          # retour aux pixels de l'image d'origine
        x2, y2 = int((bx + bw - padX) / r), int((by + bh - padY) / r)
        print(f'  {classes[clsIds[i]]:6s} conf={confs[i]:.2f}  boîte=({x1}, {y1}, {x2}, {y2})')
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(img, f'{classes[clsIds[i]]} {confs[i]:.2f}', (x1, max(y1 - 5, 15)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    outPath = 'resultat_' + imgPath.replace('\\', '/').split('/')[-1]
    cv2.imwrite(outPath, img)
    print('Image annotée enregistrée :', outPath)
