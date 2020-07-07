#!/usr/bin/env python3
#import sys
# ROS imports
import rospy
from sensor_msgs.msg import Image
# Fix to avoid bug that ros kinetic has
#sys.path.remove('/opt/ros/kinetic/lib/python2.7/dist-packages')
import cv2
from cv_bridge import CvBridge


class CameraIgnis(object):

    def __init__(self, csi_camera=True, plot_images=False, camera_topic = "/jetdog/cam/image_raw"):

        self._csi_camera = csi_camera
        self._plot_images = plot_images
        self.WIDTH = 224
        self.HEIGHT = 224
        self._camera_topic = camera_topic

        self.start_dataget_collision_avoidance()


    def start_dataget_collision_avoidance(self):
        self.init_start_data_collection()
        
        rospy.loginfo("Starting Real IgnisBot Data collection Loop...")
        self.camera.running = True
        self.camera.observe(self.execute_datacolection, names='value')
        rospy.spin()

    def init_start_data_collection(self):

        # Its the physical robot
        # TODO: This has to be tested and debuged
        if self._csi_camera:
            from jetcam.csi_camera import CSICamera
            self.camera = CSICamera(width=self.WIDTH, height=self.HEIGHT, capture_fps=30)
        else:
            from jetcam.usb_camera import USBCamera
            self.camera = USBCamera(width=self.WIDTH, height=self.HEIGHT, capture_fps=30)
        
        self.bridge = CvBridge()

        self.camera_pub = rospy.Publisher(self._camera_topic, Image, queue_size=1)

    def execute_datacolection(self, change):
        # We update cv_image with the latest image value
        self.cv_image = change['new']
        if self._plot_images:
            cv2.imshow("CollisionAvoid", self.cv_image)
            cv2.waitKey(1)
            cv2.destroyAllWindows()       
        
        image_message = self.bridge.cv2_to_imgmsg(self.cv_image, encoding="passthrough")

        self.camera_pub.publish(image_message)


if __name__ == "__main__":
    rospy.init_node("ame_pub_node", log_level=rospy.INFO)
    csi_camera = True
    plot_images = False

    ca_object = CameraIgnis( csi_camera=csi_camera,
                            plot_images=plot_images)


