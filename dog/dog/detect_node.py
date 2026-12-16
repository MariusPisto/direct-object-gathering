"""
Simulated OAK camera: detect on the Gazebo image, publish only the detections.

Like the real camera, one prediction per interval on the latest image, and a message
each time, even with no detection. Boxes are normalized (0 to 1) in the centre square
crop of the image: bbox.center.position and bbox.size_x / size_y.
"""

import os

from ament_index_python.packages import get_package_share_directory
from cv_bridge import CvBridge
from dog.detector import Detector
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose


class DetectNode(Node):

    def __init__(self):
        super().__init__('detect')
        model = os.path.join(get_package_share_directory('dog'), 'models', 'yolov8_pc.onnx')
        self.detector = Detector(self.declare_parameter('model', model).value,
                                 self.declare_parameter('confidence', 0.5).value)
        interval_ms = self.declare_parameter('interval_ms', 100).value
        self.bridge = CvBridge()
        self.image = None
        self.create_subscription(Image, 'rgb_camera/image', self.on_image,
                                 qos_profile_sensor_data)
        self.publisher = self.create_publisher(Detection2DArray, 'detections', 10)
        self.create_timer(interval_ms / 1000, self.detect)

    def on_image(self, msg):
        self.image = msg

    def detect(self):
        msg, self.image = self.image, None
        if msg is None:
            return
        out = Detection2DArray(header=msg.header)
        for name, confidence, xmin, ymin, xmax, ymax in self.detector(
                self.bridge.imgmsg_to_cv2(msg, 'rgb8')):
            detection = Detection2D(header=msg.header)
            hypothesis = ObjectHypothesisWithPose()
            hypothesis.hypothesis.class_id = name
            hypothesis.hypothesis.score = confidence
            detection.results.append(hypothesis)
            detection.bbox.center.position.x = (xmin + xmax) / 2
            detection.bbox.center.position.y = (ymin + ymax) / 2
            detection.bbox.size_x = xmax - xmin
            detection.bbox.size_y = ymax - ymin
            out.detections.append(detection)
        self.publisher.publish(out)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(DetectNode())


if __name__ == '__main__':
    main()
