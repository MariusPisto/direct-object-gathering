"""YOLOv8 detector that sees like the OAK camera: centre square crop, 320 x 320 input."""

import cv2
import numpy as np
import onnxruntime

CLASSES = ['mouse', 'pen', 'remote', 'bottle']
SIZE = 320


class Detector:

    def __init__(self, model_path, confidence=0.5, iou=0.5):
        # not cv2.dnn: OpenCV 4.5 (ROS Humble) cannot read the YOLOv8 head
        self.session = onnxruntime.InferenceSession(model_path,
                                                    providers=['CPUExecutionProvider'])
        self.input = self.session.get_inputs()[0].name
        self.confidence = confidence
        self.iou = iou

    def __call__(self, rgb):
        """
        Detect in an RGB image: [(class, confidence, xmin, ymin, xmax, ymax)].

        The box is normalized (0 to 1) in the centre square crop, as the OAK gives it.
        """
        h, w = rgb.shape[:2]
        side = min(h, w)
        top, left = (h - side) // 2, (w - side) // 2
        crop = rgb[top:top + side, left:left + side]
        blob = cv2.dnn.blobFromImage(crop, 1 / 255, (SIZE, SIZE))
        output = self.session.run(None, {self.input: blob})[0][0]
        return decode(output, self.confidence, self.iou)


def decode(output, confidence, iou):
    """Turn the YOLOv8 output (4 + classes, proposals) into boxes, after NMS."""
    scores = output[4:].T
    ids, confs = scores.argmax(1), scores.max(1)
    keep = confs > confidence
    if not keep.any():
        return []
    cx, cy, w, h = output[:4, keep]
    ids, confs = ids[keep], confs[keep]
    xywh = np.column_stack([cx - w / 2, cy - h / 2, w, h])
    # NMS per class: moving each class far apart keeps boxes of different classes
    shifted = xywh + np.outer(ids, [2 * SIZE, 0, 0, 0])
    picked = cv2.dnn.NMSBoxes(shifted.tolist(), confs.tolist(), confidence, iou)
    corners = np.column_stack([xywh[:, :2], xywh[:, :2] + xywh[:, 2:]]) / SIZE
    # tolist() gives Python floats, which ROS message fields require
    return [(CLASSES[ids[i]], float(confs[i]), *corners[i].tolist())
            for i in np.array(picked).flatten()]
