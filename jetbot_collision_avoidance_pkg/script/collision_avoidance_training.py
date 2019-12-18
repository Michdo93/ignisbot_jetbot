#!/usr/bin/env python3
import sys
import time
import os
from uuid import uuid1
# ROS imports
import rospy
import rospkg
from std_srvs.srv import SetBool, SetBoolRequest, SetBoolResponse
import cv2
from std_msgs.msg import Float64

class IgnisBotCollisionAvoidance(object):

    def __init__(self, simulated_camera=False, camera_pan_angle = -0.605, camera_topic = "/jetdog/cam/image_raw", ):

        self._simulated_camera = simulated_camera
        self.WIDTH = 224
        self.HEIGHT = 224
        self._camera_topic = camera_topic
        self._camera_pan_angle = camera_pan_angle

        self.free_count = 0
        self.block_count = 0

        # Movement Topics publishers
        self.camera_pan_publisher_topic_name = "/jetdog/camera_tilt_joint_position_controller/command"
        self.camera_tilt_pub = rospy.Publisher(self.camera_pan_publisher_topic_name, Float64, queue_size=1)
        self._check_pub_connection(self.camera_tilt_pub)
        self.reset_camera_pan()

        s = rospy.Service('/ignisbot/collision_avoidance_datacollection', SetBool, self.handle_ca_signal)


    def _check_pub_connection(self, publisher_object):

        rate = rospy.Rate(10)  # 10hz
        while publisher_object.get_num_connections() == 0 and not rospy.is_shutdown():
            rospy.logdebug("No susbribers to publisher_object yet so we wait and try again")
            try:
                rate.sleep()
            except rospy.ROSInterruptException:
                # This is to avoid error when world is rested, time when backwards.
                pass
        rospy.logdebug("publisher_object Publisher Connected")

        rospy.logdebug("All Publishers READY")

    def reset_camera_pan(self):
        """
        Reseting Camera pan to the angle that will be used to navigate
        """
        self.move_camera_pan(self._camera_pan_angle)

    def move_camera_pan(self, angle):
        pan_angle_obj = Float64()
        pan_angle_obj.data= angle
        self.camera_tilt_pub.publish(pan_angle_obj)


    def handle_ca_signal(self, req):

        is_free = req.data

        if is_free:
            info = self.save_free()
        else:
            info = self.save_blocked()

        response = SetBoolResponse()
        response.success = True
        # We return the path to the image stored
        response.message = info

        return response

    def start_collision_avoidance_loop(self):

        while not rospy.is_shutdown():
            time.sleep(0.5)

    def camera_callback(self,data):

        try:
            # We select bgr8 because its the OpneCV encoding by default
            self.cv_image = self.bridge_object.imgmsg_to_cv2(data, desired_encoding="bgr8")
        except CvBridgeError as e:
            print(e)

    def init_start_data_collection(self):

        if self._simulated_camera:

            rospy.logwarn("Simulated Camera")
            from cv_bridge import CvBridge, CvBridgeError
            from sensor_msgs.msg import Image

            self.cv_image = None

            self.bridge_object = CvBridge()
            self.image_sub = rospy.Subscriber(self._camera_topic,Image,self.camera_callback)

        else:
            # Its the physical robot
            import traitlets
            import ipywidgets.widgets as widgets
            from IPython.display import display
            from jetbot import Camera, bgr8_to_jpeg

            camera = Camera.instance(width=self.WIDTH, height=self.HEIGHT)
            self.cv_image = widgets.Image(format='jpeg', width=self.WIDTH, height=self.HEIGHT)  # this width and height doesn't necessarily have to match the camera
            camera_link = traitlets.dlink((camera, 'value'), (self.cv_image, 'value'), transform=bgr8_to_jpeg)
            display(self.cv_image)

        # Create subfolders for storing images collected
        rospy.loginfo("Getting Path to package...")
        collision_avoidance_pkg_path = rospkg.RosPack().get_path('jetbot_collision_avoidance_pkg')
        self.blocked_dir = os.path.join(collision_avoidance_pkg_path,'dataset/blocked')
        self.free_dir = os.path.join(collision_avoidance_pkg_path,'dataset/free')

        # we have this "try/except" statement because these next functions can throw an error if the directories exist already
        try:
            os.makedirs(self.free_dir)
            os.makedirs(self.blocked_dir)
        except FileExistsError:
            rospy.logerr('Directories not created because they already exist')


    def save_snapshot(self, directory):
        image_path = os.path.join(directory, str(uuid1()) + '.jpg')
        with open(image_path, 'wb') as f:
            if self._simulated_camera:
                cv2.imwrite(image_path, self.cv_image)
            else:
                f.write(self.cv_image.value)

        return image_path

    def save_free(self):

        info = self.save_snapshot(self.free_dir)
        self.free_count = len(os.listdir(self.free_dir))
        return info

    def save_blocked(self):

        info = self.save_snapshot(self.blocked_dir)
        self.block_count = len(os.listdir(self.blocked_dir))
        return info


    def start_dataget_collision_avoidance(self):
        self.init_start_data_collection()
        rospy.spin()

    def start_training_collision_avoidance(self):

        import torch
        import torch.optim as optim
        import torch.nn.functional as F
        import torchvision
        import torchvision.datasets as datasets
        import torchvision.models as models
        import torchvision.transforms as transforms





if __name__ == "__main__":
    rospy.init_node("collision_avoidance_training_test_node", log_level=rospy.INFO)
    if len(sys.argv) < 3:
        print("usage: collision_avoidance_training.py simulated_camera camera_pan_angle")
    else:
        simulated_camera = bool(sys.argv[1] == "true")
        camera_pan_angle = float(sys.argv[2])

        ca_object = IgnisBotCollisionAvoidance( simulated_camera=simulated_camera,
                                                camera_pan_angle= camera_pan_angle)
        ca_object.start_dataget_collision_avoidance()
        #ca_object.start_training_collision_avoidance()
