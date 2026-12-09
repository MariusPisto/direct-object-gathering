# Détection en temps réel : caméra -> PC -> Coral -> boîtes affichées à l'écran
# Usage :
#   python test_coral_live.py yolov8n_320_full_edgetpu.tflite webcam   (webcam du PC)
#   python test_coral_live.py yolov8n_320_full_edgetpu.tflite oak      (OAK-D utilisée comme simple caméra)
import sys
import time
import numpy as np
import cv2
from pycoral.utils import edgetpu

classes = ['mouse', 'pen', 'remote', 'bottle']
imgSize = 320
confThresh = 0.5
iouThresh = 0.5

modelPath = sys.argv[1]
source = sys.argv[2] if len(sys.argv) > 2 else 'webcam'

# --- Chargement du modèle sur le Coral ---
print('Coral(s) détecté(s) :', edgetpu.list_edge_tpus())
interpreter = edgetpu.make_interpreter(modelPath)
interpreter.allocate_tensors()
inp = interpreter.get_input_details()[0]
out = interpreter.get_output_details()[0]


def centerCrop320(frame):
    """Carré découpé au centre puis réduit en 320x320 (même choix que la config OAK-D)."""
    h, w = frame.shape[:2]
    s = min(h, w)
    y0, x0 = (h - s) // 2, (w - s) // 2
    return cv2.resize(frame[y0:y0 + s, x0:x0 + s], (imgSize, imgSize), interpolation=cv2.INTER_AREA)


def runCoral(img320):
    """Prétraitement + inférence Coral + décodage/NMS. Renvoie les détections et les temps (ms)."""
    t0 = time.perf_counter()
    x = cv2.cvtColor(img320, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    if inp['dtype'] != np.float32:
        scale, zp = inp['quantization']
        x = np.clip(np.round(x / scale + zp), np.iinfo(inp['dtype']).min, np.iinfo(inp['dtype']).max)
    interpreter.set_tensor(inp['index'], x.astype(inp['dtype'])[None])
    t1 = time.perf_counter()
    interpreter.invoke()
    t2 = time.perf_counter()

    y = interpreter.get_tensor(out['index']).astype(np.float32)
    if out['dtype'] != np.float32:
        scale, zp = out['quantization']
        y = (y - zp) * scale
    y = y[0]
    if y.shape[0] > y.shape[1]:
        y = y.T
    boxes, scores = y[:4].T, y[4:].T
    if boxes.max() <= 2:
        boxes = boxes * imgSize
    clsIds, confs = scores.argmax(1), scores.max(1)
    keep = confs > confThresh
    boxes, clsIds, confs = boxes[keep], clsIds[keep], confs[keep]
    xywh = np.stack([boxes[:, 0] - boxes[:, 2] / 2, boxes[:, 1] - boxes[:, 3] / 2,
                     boxes[:, 2], boxes[:, 3]], 1)
    idx = np.array(cv2.dnn.NMSBoxesBatched(xywh.tolist(), confs.tolist(), clsIds.tolist(),
                                           confThresh, iouThresh)).flatten()
    t3 = time.perf_counter()
    dets = [(clsIds[i], confs[i], xywh[i]) for i in idx]
    return dets, (t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000


# --- Ouverture de la caméra ---
if source == 'oak':
    import depthai as dai
    pipeline = dai.Pipeline()
    camera = pipeline.create(dai.node.Camera).build(dai.CameraBoardSocket.CAM_A)
    # La caméra fait elle-même le recadrage centre en 320x320 : le PC ne reçoit que ça
    qCam = camera.requestOutput((imgSize, imgSize), dai.ImgFrame.Type.BGR888i,
                                dai.ImgResizeMode.CROP, 30).createOutputQueue(maxSize=1, blocking=False)
    pipeline.start()
    def getFrame():
        return qCam.get().getCvFrame()
else:
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        sys.exit('Webcam introuvable')
    def getFrame():
        ok, frame = cap.read()
        return frame if ok else None

# --- Boucle temps réel ---
fps, tPrev, infList = 0.0, time.perf_counter(), []
print('Fenêtre ouverte : appuie sur q pour quitter')
while True:
    frame = getFrame()
    if frame is None:
        break
    img = frame if frame.shape[:2] == (imgSize, imgSize) else centerCrop320(frame)
    dets, tPre, tInf, tPost = runCoral(img)
    infList.append(tInf)

    for c, conf, (bx, by, bw, bh) in dets:
        cv2.rectangle(img, (int(bx), int(by)), (int(bx + bw), int(by + bh)), (0, 255, 0), 1)
        cv2.putText(img, f'{classes[c]} {conf:.2f}', (int(bx), max(int(by) - 3, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

    tNow = time.perf_counter()
    fps = 0.9 * fps + 0.1 / (tNow - tPrev)
    tPrev = tNow
    cv2.putText(img, f'FPS {fps:.1f} | Coral {tInf:.1f} ms', (5, 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1)
    cv2.imshow('Coral - q pour quitter', cv2.resize(img, (2 * imgSize, 2 * imgSize)))
    if cv2.waitKey(1) == ord('q'):
        break

if infList:
    infList = np.array(infList[10:] or infList)     # on ignore les 10 premières (chauffe)
    print(f'Inférence Coral sur {len(infList)} images : médiane {np.median(infList):.1f} ms, '
          f'p95 {np.percentile(infList, 95):.1f} ms | FPS moyen affiché ~{fps:.1f}')
cv2.destroyAllWindows()
