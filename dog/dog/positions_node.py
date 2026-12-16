"""
Object positions, clicked on the map: kept here so they outlive a mission restart.

RViz "Publish Point" and Foxglove's point tool both publish on /clicked_point. A click
adds a position, or removes the one clicked on (behaviours.toggle_position). The list
goes out latched on /object_positions (PoseArray, map frame), numbered spheres on
/object_markers.
"""

from dog.behaviours import toggle_position
from geometry_msgs.msg import PointStamped, Pose, PoseArray
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from tf2_geometry_msgs import do_transform_point
from tf2_ros import TransformException
from tf2_ros.buffer import Buffer
from tf2_ros.transform_listener import TransformListener
from visualization_msgs.msg import Marker, MarkerArray

LATCHED = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)


class PositionsNode(Node):

    def __init__(self):
        super().__init__('positions')
        self.positions = []
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.create_subscription(PointStamped, '/clicked_point', self.on_click, 10)
        self.list = self.create_publisher(PoseArray, '/object_positions', LATCHED)
        self.markers = self.create_publisher(MarkerArray, '/object_markers', LATCHED)

    def on_click(self, msg):
        try:
            transform = self.tf_buffer.lookup_transform('map', msg.header.frame_id, Time())
        except TransformException as error:
            self.get_logger().warn(f'clicked point ignored, no map frame yet: {error}')
            return
        point = do_transform_point(msg, transform).point
        toggle_position(self.positions, point.x, point.y)

        poses = PoseArray()
        poses.header.frame_id = 'map'
        markers = MarkerArray(markers=[Marker(action=Marker.DELETEALL)])
        for number, (x, y, _) in enumerate(self.positions, start=1):
            pose = Pose()
            pose.position.x, pose.position.y = x, y
            pose.orientation.w = 1.0
            poses.poses.append(pose)
            sphere = Marker(ns='position', id=number, type=Marker.SPHERE)
            label = Marker(ns='label', id=number, type=Marker.TEXT_VIEW_FACING, text=str(number))
            for marker, height in ((sphere, 0.1), (label, 0.4)):
                marker.header.frame_id = 'map'
                marker.pose.position.x, marker.pose.position.y = x, y
                marker.pose.position.z = height
                marker.pose.orientation.w = 1.0
                marker.scale.x = marker.scale.y = marker.scale.z = 0.2
                marker.color.r = marker.color.a = 1.0
                markers.markers.append(marker)
        self.list.publish(poses)
        self.markers.publish(markers)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(PositionsNode())


if __name__ == '__main__':
    main()
