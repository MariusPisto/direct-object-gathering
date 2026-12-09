import threading
import queue
import time
import depthai as dai

classes = ['mouse', 'pen', 'remote', 'bottle']  
model = dai.NNArchive('best.rvc_v2.tar.xz')     

sensorFps = 30          # le capteur produit 30 images/s pour le moment donc 33ms minimum
intervalMs = 100        # intervalle entre les prédictions, par défaut 100ms
intervalMin = int(1000 / sensorFps)
intervalMax = 10000

# NOUVEAU : petit programme exécuté DANS la caméra, entre le capteur et le réseau.
# Il ne laisse passer qu'une image par intervalle demandé.
scriptCode = """
import time
intervalS = %f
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
    if now - last >= intervalS:
        last = now
        node.outputs['out'].send(frame)
""" % (intervalMs / 1000.0)

visualizer = dai.RemoteConnection()

#commandes possibles dans le terminal; on/off puis + entrée;  i 500 + entrée (changement intervalle en 500ms); q pour quitter
commands = queue.Queue()
def readKeyboard():
    while True:
        commands.put(input().strip().lower())
threading.Thread(target=readKeyboard, daemon=True).start()

with dai.Pipeline() as pipeline:
    # Même pipeline que detect_oak.py : capteur 1352x1012, recadrage centre 320x320
    camera = pipeline.create(dai.node.Camera).build(dai.CameraBoardSocket.CAM_A,
                                                    sensorResolution=(1352, 1012),
                                                    sensorFps=sensorFps)
    camOut = camera.requestOutput((320, 320), dai.ImgFrame.Type.BGR888p,
                                  dai.ImgResizeMode.CROP, sensorFps)

    # noeud script entre la caméra et le réseau
    gate = pipeline.create(dai.node.Script)
    gate.setScript(scriptCode)
    gate.inputs['in'].setBlocking(False)
    gate.inputs['in'].setMaxSize(1)                  # on ne garde que l'image la plus récente
    camOut.link(gate.inputs['in'])
    qGate = gate.inputs['ctrl'].createInputQueue()   # pour changer l'intervalle
    qCam = camera.inputControl.createInputQueue()    # pour arrêter / relancer le capteur

    detection = pipeline.create(dai.node.DetectionNetwork).build(gate.outputs['out'], model)
    detection.setConfidenceThreshold(0.5)

    visualizer.addTopic("rgb", detection.passthrough, group="RGB")
    visualizer.addTopic("detections", detection.out, group="RGB")

    # File d'attente en plus, pour lire les détections dans le script
    qDet = detection.out.createOutputQueue(maxSize=4, blocking=False)

    pipeline.start()
    visualizer.registerPipeline(pipeline)

    # les 3 fonctions pour controler la cam / intervalle
    camIsOn = True
    tWake = None

    def camOff():
        global camIsOn
        ctrl = dai.CameraControl()
        ctrl.setStopStreaming()
        qCam.send(ctrl)
        camIsOn = False
        print('>> CAMÉRA OFF : capteur arrêté, le modèle ne calcule plus')

    def camOn():
        global camIsOn, tWake
        ctrl = dai.CameraControl()
        ctrl.setStartStreaming()
        qCam.send(ctrl)
        camIsOn = True
        tWake = time.time()
        print('>> CAMÉRA ON')

    def setInterval(ms):
        global intervalMs
        intervalMs = max(intervalMin, min(intervalMax, int(ms)))
        buf = dai.Buffer()
        buf.setData(list(str(intervalMs).encode()))
        qGate.send(buf)
        print(f'>> Une prédiction toutes les {intervalMs} ms ({1000 / intervalMs:.1f} par seconde)')

    print('Commandes terminal (puis Entrée) : on | off | i <ms> (ex. i 500) | q')

    first = True
    while pipeline.isRunning():
        msg = qDet.tryGet()
        if msg is not None:
            if tWake is not None:
                print(f'>> Premier résultat {time.time() - tWake:.2f} s après le rallumage')
                tWake = None
            if first:
                print('Type du message :', type(msg).__name__)
                print('Champs d une détection :',
                      [a for a in dir(msg.detections[0] if msg.detections else dai.ImgDetection())
                       if not a.startswith('_')])
                first = False
            print(f'--- image #{msg.getSequenceNum()} | t = {msg.getTimestamp().total_seconds():.3f} s'
                  f' | {len(msg.detections)} détection(s)')
            for d in msg.detections:
                print(f'  label={d.label} ({classes[d.label]:6s}) conf={d.confidence:.2f}  '
                      f'xmin={d.xmin:.3f} ymin={d.ymin:.3f} xmax={d.xmax:.3f} ymax={d.ymax:.3f}')

        # commandes du terminal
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
            pipeline.stop()
        if msg is None:
            time.sleep(0.005)
     
