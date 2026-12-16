import os
import sys

# Fichier à charger (dans modeles/) pour chaque modèle et chaque mode (un modèle n'existe pas forcément dans tous les modes)
MODELS = {
    '-yolov8n': {
        '-pi': 'yolov8n_320_pi_int8.tflite',       # TFLite INT8 (full_integer_quant)
        '-pi32': 'yolov8n_320_pi_fp32.tflite',     # TFLite FP32 (best_float32)
        '-coral': 'yolov8n_coral_edgetpu.tflite',  # même modèle compilé par edgetpu_compiler
        '-oak': 'yolov8_oak.rvc_v2.tar.xz',        # archive Luxonis pour la puce de l'OAK-D (RVC2)
        '-onnx': 'yolov8n_320_pi_fp32.onnx',       # ONNX FP32 pour ONNX Runtime
    },
    '-yolov11n': {
        '-pi32': 'yolo11n_320_pi_fp32.tflite',     # TFLite FP32 (best_float32)
        '-onnx': 'yolo11n_320_pi_fp32.onnx',       # ONNX FP32 pour ONNX Runtime
    },
}
NAMES = {'-pi': 'CPU Pi (TFLite INT8)', '-pi32': 'CPU Pi (TFLite FP32)', '-onnx': 'CPU Pi (ONNX Runtime FP32)',
         '-coral': 'Coral (Edge TPU)', '-oak': 'OAK-D (Myriad X)'}
USAGE = ('Usage : python3 -u script_central_pi.py -yolov8n|-yolov11n -pi|-pi32|-onnx|-coral|-oak oak|webcam '
         '[intervalle_ms] [fps_capteur]')

# --- Lecture des arguments : les options en "-" (modèle, mode) puis source, intervalle, FPS ---
flags = [a for a in sys.argv[1:] if a.startswith('-')]
args = [a for a in sys.argv[1:] if not a.startswith('-')]
modelFlags = [f for f in flags if f in MODELS]
modeFlags = [f for f in flags if f in NAMES]
if len(modelFlags) != 1 or len(modeFlags) != 1 or len(flags) != 2 or not args or args[0] not in ('oak', 'webcam'):
    sys.exit(USAGE)
modelName, mode = modelFlags[0], modeFlags[0]
if mode not in MODELS[modelName]:
    sys.exit(f'{modelName} n\'est pas disponible en {mode}. Modes possibles : {" ".join(MODELS[modelName])}')
source = args[0]
intervalMs = int(args[1]) if len(args) > 1 else 200
sensorFps = int(args[2]) if len(args) > 2 else 10
if mode == '-oak' and source != 'oak':
    sys.exit('Le mode -oak fait l\'inférence dans la caméra : la source doit être oak')

modelFile = MODELS[modelName][mode]
scriptDir = os.path.dirname(os.path.abspath(__file__))
modelPath = os.path.join(scriptDir, 'modeles', modelFile)
if not os.path.exists(modelPath):
    sys.exit(f'Modèle introuvable : {modelPath}')

# Le Coral ne marche qu'avec l'ancien moteur tflite_runtime 2.13 + NumPy 1.26, installés dans coral_libs/
# (le pilote libedgetpu est compilé pour TF 2.13). On les met en tête du chemin AVANT d'importer numpy.
if mode == '-coral':
    coralLibs = os.path.join(scriptDir, 'coral_libs')
    if os.path.isdir(coralLibs):
        sys.path.insert(0, coralLibs)
    else:
        print(f'Attention : {coralLibs} introuvable, le Coral risque de planter')

import time
import queue
import threading
import subprocess
import numpy as np
import cv2

classes = ['mouse', 'pen', 'remote', 'bottle']   # même ordre que data.yaml
imgSize = 320
confThresh = 0.5
iouThresh = 0.5
nbThreads = 4                   # 4 coeurs Cortex-A72 sur la Pi 4
intervalMin = int(1000 / sensorFps)
intervalMax = 10000

# --- Chargement du modèle (tous les modes sauf -oak : inférence sur la Pi ou le Coral) ---
if mode == '-coral':
    from tflite_runtime.interpreter import Interpreter, load_delegate
    runtimeName = 'tflite_runtime'
    interpreter = Interpreter(model_path=modelPath, num_threads=nbThreads,
                              experimental_delegates=[load_delegate('libedgetpu.so.1')])
elif mode == '-onnx':
    import onnxruntime as ort
    runtimeName = f'onnxruntime {ort.__version__}'
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = nbThreads
    session = ort.InferenceSession(modelPath, opts, providers=['CPUExecutionProvider'])
    inName = session.get_inputs()[0].name
elif mode in ('-pi', '-pi32'):
    try:
        from ai_edge_litert.interpreter import Interpreter
        runtimeName = 'ai_edge_litert'
    except ImportError:
        from tflite_runtime.interpreter import Interpreter
        runtimeName = 'tflite_runtime'
    interpreter = Interpreter(model_path=modelPath, num_threads=nbThreads)   # XNNPACK par défaut
else:
    runtimeName = 'DepthAI'

if mode == '-onnx':
    inp = {'dtype': np.float32}
elif mode != '-oak':
    interpreter.allocate_tensors()
    inp = interpreter.get_input_details()[0]
    out = interpreter.get_output_details()[0]
inTxt = f' | entrée {inp["dtype"].__name__}' if mode != '-oak' else ''
if mode not in ('-oak', '-onnx'):
    inTxt += f' {"x".join(str(d) for d in inp["shape"])}'
print(f'{modelName[1:]} | mode {mode} : {NAMES[mode]} via {runtimeName} | fichier {modelFile}{inTxt}')


def centerCrop320(frame):
    """Carré découpé au centre puis réduit en 320x320 (même choix que la config OAK-D)."""
    h, w = frame.shape[:2]
    s = min(h, w)
    y0, x0 = (h - s) // 2, (w - s) // 2
    return cv2.resize(frame[y0:y0 + s, x0:x0 + s], (imgSize, imgSize), interpolation=cv2.INTER_AREA)


def runModel(img320):
    """Prétraitement + inférence (CPU, ONNX Runtime ou Coral) + décodage/NMS. Renvoie les détections et les temps (ms).
    Détections : (classe, confiance, xmin, ymin, xmax, ymax) en coordonnées normalisées 0-1."""
    t0 = time.perf_counter()
    x = cv2.cvtColor(img320, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    if mode == '-onnx':
        x = np.ascontiguousarray(x.transpose(2, 0, 1)[None])   # ONNX attend du NCHW (canaux en premier)
        t1 = time.perf_counter()
        y = session.run(None, {inName: x})[0].astype(np.float32)
        t2 = time.perf_counter()
    else:
        if inp['dtype'] != np.float32:
            scale, zp = inp['quantization']
            x = np.clip(np.round(x / scale + zp), np.iinfo(inp['dtype']).min, np.iinfo(inp['dtype']).max)
        x = x[None]
        if inp['shape'][1] == 3:                              # modèle en NCHW (canaux en premier)
            x = np.ascontiguousarray(x.transpose(0, 3, 1, 2))
        interpreter.set_tensor(inp['index'], x.astype(inp['dtype']))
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
    if boxes.max() <= 2:                                     # coordonnées normalisées
        boxes = boxes * imgSize
    clsIds, confs = scores.argmax(1), scores.max(1)
    keep = confs > confThresh
    boxes, clsIds, confs = boxes[keep], clsIds[keep], confs[keep]
    xywh = np.stack([boxes[:, 0] - boxes[:, 2] / 2, boxes[:, 1] - boxes[:, 3] / 2,
                     boxes[:, 2], boxes[:, 3]], 1)
    idx = np.array(cv2.dnn.NMSBoxesBatched(xywh.tolist(), confs.tolist(), clsIds.tolist(),
                                           confThresh, iouThresh)).flatten()
    t3 = time.perf_counter()
    dets = [(int(clsIds[i]), float(confs[i]), xywh[i][0] / imgSize, xywh[i][1] / imgSize,
             (xywh[i][0] + xywh[i][2]) / imgSize, (xywh[i][1] + xywh[i][3]) / imgSize) for i in idx]
    return dets, (t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000


def piTemp():
    """Température du SoC de la Pi en °C."""
    try:
        with open('/sys/class/thermal/thermal_zone0/temp') as f:
            return int(f.read()) / 1000
    except OSError:
        return None


def piFreq():
    """Fréquence actuelle du coeur 0 en MHz (baisse = bridage)."""
    try:
        with open('/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq') as f:
            return int(f.read()) // 1000
    except OSError:
        return None


def piThrottled():
    """Drapeaux de bridage de la Pi (0x0 = jamais bridée), via vcgencmd."""
    try:
        return subprocess.run(['vcgencmd', 'get_throttled'], capture_output=True, text=True).stdout.strip()
    except OSError:
        return 'vcgencmd indisponible'


# --- Commandes tapées dans le terminal ---
commands = queue.Queue()
def readKeyboard():
    while True:
        commands.put(input().strip().lower())
threading.Thread(target=readKeyboard, daemon=True).start()

# --- Caméra ---
if source == 'oak':
    import depthai as dai

    # Sélection des images, exécutée DANS la caméra : garde une image par intervalle et jette les autres
    scriptCode = """
import time
intervalS = %f
marginS = %f
last = 0.0
while True:
    ctrl = node.inputs['ctrl'].tryGet()
    if ctrl is not None:
        intervalS = int(bytes(ctrl.getData()).decode()) / 1000.0
    frame = node.inputs['in'].tryGet()
    if frame is None:
        time.sleep(0.002)
        continue
    now = time.time()
    if now - last >= intervalS - marginS:
        last = now
        node.outputs['out'].send(frame)
""" % (intervalMs / 1000.0, 0.5 / sensorFps)      # marge = demi-période capteur (sinon on rate l'image pile à l'heure)

    pipeline = dai.Pipeline()
    # Même pipeline pour tous les modes : capteur 1352x1012, recadrage centre 320x320 fait par la caméra
    camera = pipeline.create(dai.node.Camera).build(dai.CameraBoardSocket.CAM_A,
                                                    sensorResolution=(1352, 1012),
                                                    sensorFps=sensorFps)
    imgType = dai.ImgFrame.Type.BGR888p if mode == '-oak' else dai.ImgFrame.Type.BGR888i
    camOut = camera.requestOutput((imgSize, imgSize), imgType, dai.ImgResizeMode.CROP, sensorFps)
    gate = pipeline.create(dai.node.Script)
    gate.setScript(scriptCode)
    gate.inputs['in'].setBlocking(False)
    gate.inputs['in'].setMaxSize(1)                  # on ne garde que l'image la plus récente
    camOut.link(gate.inputs['in'])
    qGate = gate.inputs['ctrl'].createInputQueue()   # pour changer l'intervalle
    qCtrl = camera.inputControl.createInputQueue()   # pour arrêter / relancer le capteur

    if mode == '-oak':
        # Le réseau tourne dans la caméra : la Pi ne reçoit que les détections
        detection = pipeline.create(dai.node.DetectionNetwork).build(gate.outputs['out'], dai.NNArchive(modelPath))
        detection.setConfidenceThreshold(confThresh)
        qOut = detection.out.createOutputQueue(maxSize=4, blocking=False)
    else:
        qOut = gate.outputs['out'].createOutputQueue(maxSize=1, blocking=False)
    pipeline.start()

    def getResult():
        """-oak : (None, latence, détections) | -pi/-coral : (image 320x320, latence transfert, None)."""
        msg = qOut.tryGet()
        if msg is None:
            return None, None, None
        latency = (dai.Clock.now() - msg.getTimestamp()).total_seconds() * 1000
        if mode == '-oak':
            dets = [(d.label, d.confidence, d.xmin, d.ymin, d.xmax, d.ymax) for d in msg.detections]
            return None, latency, dets
        return msg.getCvFrame(), latency, None

    def oakTemp():
        """Température moyenne de la puce de l'OAK-D en °C."""
        try:
            return round(pipeline.getDefaultDevice().getChipTemperature().average, 1)
        except Exception:
            return None

    def sendInterval():
        buf = dai.Buffer()
        buf.setData(list(str(intervalMs).encode()))
        qGate.send(buf)

    def sendStreaming(on):
        ctrl = dai.CameraControl()
        ctrl.setStartStreaming() if on else ctrl.setStopStreaming()
        qCtrl.send(ctrl)
else:
    # Webcam : pas de nœud Script possible, la sélection des images est faite côté Pi
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        sys.exit('Webcam introuvable')
    cap.set(cv2.CAP_PROP_FPS, sensorFps)
    tLastSent = 0.0

    def getResult():
        global tLastSent
        ok, frame = cap.read()
        if not ok or time.perf_counter() - tLastSent < (intervalMs - 500 / sensorFps) / 1000:
            return None, None, None
        tLastSent = time.perf_counter()
        return centerCrop320(frame), None, None

    def oakTemp():
        return None

    def sendInterval():
        pass

    def sendStreaming(on):
        pass


# --- Les 3 fonctions de pilotage ---
camIsOn = True
tWake = None

def camOff():
    global camIsOn
    sendStreaming(False)
    camIsOn = False
    print('>> CAMÉRA OFF : capteur arrêté, le modèle ne calcule plus')

def camOn():
    global camIsOn, tWake
    sendStreaming(True)
    camIsOn = True
    tWake = time.perf_counter()
    print('>> CAMÉRA ON')

def setInterval(ms):
    global intervalMs
    intervalMs = max(intervalMin, min(intervalMax, int(ms)))
    sendInterval()
    print(f'>> Une prédiction toutes les {intervalMs} ms ({1000 / intervalMs:.1f} par seconde)')


# --- Boucle principale ---
print(f'Source : {source} | capteur {sensorFps} FPS | une prédiction toutes les {intervalMs} ms')
print('Commandes terminal (puis Entrée) : on | off | i <ms> (ex. i 500) | q   -- Ctrl+C marche aussi')
preList, infList, postList, latList = [], [], [], []
nbPred = 0
tempStart, oakTempStart = piTemp(), oakTemp()
tStart = tStatus = time.perf_counter()
nbStatus = 0
running = True
try:
    while running:
        img, latency, dets = getResult()
        if img is not None or dets is not None:
            if mode != '-oak':
                dets, tPre, tInf, tPost = runModel(img)
                preList.append(tPre)
                infList.append(tInf)
                postList.append(tPost)
                if latency is not None:
                    latency += tPre + tInf + tPost           # capteur -> détections prêtes sur la Pi
            if latency is not None:
                latList.append(latency)
            nbPred += 1
            nbStatus += 1
            if tWake is not None:
                print(f'>> Premier résultat {time.perf_counter() - tWake:.2f} s après le rallumage')
                tWake = None
            if dets:
                infTxt = f'inférence {infList[-1]:.1f} ms | ' if infList else ''
                print(f'--- image #{nbPred} | {infTxt}{len(dets)} détection(s)')
                for c, conf, x0, y0, x1, y1 in dets:
                    print(f'  label={c} ({classes[c]:6s}) conf={conf:.2f}  '
                          f'xmin={x0:.3f} ymin={y0:.3f} xmax={x1:.3f} ymax={y1:.3f}')
        else:
            time.sleep(0.001)

        # Point d'étape toutes les 5 s
        tNow = time.perf_counter()
        if tNow - tStatus >= 5:
            infTxt = f'inférence {np.median(infList[-max(nbStatus, 1):]):.1f} ms | ' if infList else ''
            latTxt = f'latence {np.median(latList[-max(nbStatus, 1):]):.1f} ms | ' if latList else ''
            oakTxt = f' | OAK {oakTemp()} °C' if source == 'oak' else ''
            print(f'[{tNow - tStart:5.0f} s] {nbStatus / (tNow - tStatus):.1f} prédictions/s | {infTxt}{latTxt}'
                  f'Pi {piTemp()} °C | {piFreq()} MHz{oakTxt}')
            tStatus, nbStatus = tNow, 0

        # Commandes du terminal
        try:
            cmd = commands.get_nowait()
        except queue.Empty:
            cmd = ''
        if cmd == 'on' and not camIsOn:
            camOn()
        elif cmd == 'off' and camIsOn:
            camOff()
        elif cmd.startswith('i '):
            try:
                setInterval(cmd.split()[1])
            except ValueError:
                print('Format : i 500  (intervalle en millisecondes)')
        elif cmd == 'q':
            running = False
except KeyboardInterrupt:
    pass

# --- Résumé ---
skip = 10 if nbPred > 20 else 0                              # on ignore les 10 premières (chauffe)
print(f'\n{modelName[1:]} | {NAMES[mode]} ({mode}) sur {nbPred - skip} images | fichier {modelFile} | '
      f'source {source}, capteur {sensorFps} FPS, dernier intervalle {intervalMs} ms')
if infList:
    preArr, infArr, postArr = (np.array(l[skip:]) for l in (preList, infList, postList))
    print(f'  Prétraitement : médiane {np.median(preArr):.1f} ms')
    print(f'  Inférence     : médiane {np.median(infArr):.1f} ms, p95 {np.percentile(infArr, 95):.1f} ms')
    print(f'  Post-trait.   : médiane {np.median(postArr):.1f} ms')
if latList:
    latArr = np.array(latList[skip:])
    print(f'  Latence capteur -> détections : médiane {np.median(latArr):.1f} ms, '
          f'p95 {np.percentile(latArr, 95):.1f} ms')
print(f'  Cadence moyenne : {nbPred / (time.perf_counter() - tStart):.1f} prédictions/s')
print(f'  Température Pi  : début {tempStart} °C -> fin {piTemp()} °C | {piFreq()} MHz | {piThrottled()}')
if source == 'oak':
    print(f'  Température OAK : début {oakTempStart} °C -> fin {oakTemp()} °C')
    pipeline.stop()
sys.stdout.flush()
os._exit(0)   # sortie immédiate : évite l'erreur de fin due au thread qui lit le clavier