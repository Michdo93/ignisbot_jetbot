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
# Imports for TRaining
import torch
import torch.optim as optim
import torch.nn.functional as F
import torchvision
import torchvision.datasets as datasets
import torchvision.models as models
import torchvision.transforms as transforms

class IgnisBotCollisionAvoidance(object):

    def __init__(self, simulated_camera=False, camera_pan_angle = -0.605, camera_topic = "/jetdog/cam/image_raw", ):

        self._simulated_camera = simulated_camera
        self.WIDTH = 224
        self.HEIGHT = 224
        self._camera_topic = camera_topic
        self._camera_pan_angle = camera_pan_angle

        self.free_count = 0
        self.block_count = 0

        # Create Paths for storing images collected
        rospy.loginfo("Getting Path to package...")
        self.collision_avoidance_pkg_path = rospkg.RosPack().get_path('jetbot_collision_avoidance_pkg')
        self.dataset_dir = os.path.join(self.collision_avoidance_pkg_path,'dataset')
        self.blocked_dir = os.path.join(self.collision_avoidance_pkg_path,'dataset/blocked')
        self.free_dir = os.path.join(self.collision_avoidance_pkg_path,'dataset/free')

        self.trained_models_path = os.path.join(self.collision_avoidance_pkg_path,'trained_models')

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

    def start_training_collision_avoidance(self, device_to_use="cuda", num_epochs=30, num_workers=1):



        dataset_dir_exists = os.path.isdir(self.dataset_dir)
        if dataset_dir_exists:
            dataset = datasets.ImageFolder(
                self.dataset_dir,
                transforms.Compose([
                    transforms.ColorJitter(0.1, 0.1, 0.1, 0.1),
                    transforms.Resize((224, 224)),
                    transforms.ToTensor(),
                    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
                ])
            )

            train_dataset, test_dataset = torch.utils.data.random_split(dataset, [len(dataset) - 50, 50])

            train_loader = torch.utils.data.DataLoader(
                train_dataset,
                batch_size=16,
                shuffle=True,
                num_workers=num_workers
            )

            test_loader = torch.utils.data.DataLoader(
                test_dataset,
                batch_size=16,
                shuffle=True,
                num_workers=num_workers
            )

            # We load a pretrained model (with thousands of imges )to the transfer the learning to it
            model = models.alexnet(pretrained=True)
            # We add a blanc layer with only two outputs : free or blocked
            model.classifier[6] = torch.nn.Linear(model.classifier[6].in_features, 2)
            device = torch.device(device_to_use)
            model = model.to(device)

            self.start_training_model(model,train_loader,test_loader, device, test_dataset, num_epochs,self.trained_models_path)

        else:
            rospy.logerr("Folder Datasets doesnt exist, please generate it."+str(self.dataset_dir))


    def start_training_model(self, model, train_loader,test_loader, device, test_dataset, num_epochs = 30, trained_models_path=''):

        NUM_EPOCHS = num_epochs

        # We check if trained models folder dataset_dir_exists
        rospy.loginfo("Making directory for trained models")
        trained_models_dir_exists = os.path.isdir(trained_models_path)
        if not trained_models_dir_exists:
            os.makedirs(trained_models_path)

        BEST_MODEL_PATH = os.path.join(trained_models_path, "best_model.pth")
        best_accuracy = 0.0

        rospy.loginfo("Start Optimiser...")
        optimizer = optim.SGD(model.parameters(), lr=0.001, momentum=0.9)
        rospy.loginfo("Start Optimiser...DONE")

        for epoch in range(NUM_EPOCHS):

            rospy.loginfo("Start Train loader loop")
            for images, labels in iter(train_loader):
                images = images.to(device)
                labels = labels.to(device)
                optimizer.zero_grad()
                outputs = model(images)
                loss = F.cross_entropy(outputs, labels)
                loss.backward()
                optimizer.step()

            rospy.loginfo("Start Test loader loop")
            test_error_count = 0.0
            for images, labels in iter(test_loader):
                images = images.to(device)
                labels = labels.to(device)
                outputs = model(images)
                test_error_count += float(torch.sum(torch.abs(labels - outputs.argmax(1))))

            test_accuracy = 1.0 - float(test_error_count) / float(len(test_dataset))
            rospy.loginfo('%d: %f' % (epoch, test_accuracy))
            if test_accuracy > best_accuracy:
                rospy.loginfo("Saving Better Model...")
                torch.save(model.state_dict(), BEST_MODEL_PATH)
                rospy.loginfo("Saving Better Model...DONE")
                best_accuracy = test_accuracy



if __name__ == "__main__":
    rospy.init_node("collision_avoidance_training_test_node", log_level=rospy.INFO)
    if len(sys.argv) < 5:
        print("usage: collision_avoidance_training.py simulated_camera camera_pan_angle mode device_to_use")
    else:
        simulated_camera = bool(sys.argv[1] == "true")
        camera_pan_angle = float(sys.argv[2])
        mode = sys.argv[3]
        device_to_use = sys.argv[4]

        ca_object = IgnisBotCollisionAvoidance( simulated_camera=simulated_camera,
                                                camera_pan_angle= camera_pan_angle)
        if mode == "get_data":
            rosp.loginfo("Started GET DATA")
            ca_object.start_dataget_collision_avoidance()
        elif mode == "train":
            rospy.loginfo("Started TRAINING")
            ca_object.start_training_collision_avoidance(device_to_use=device_to_use)
        else:
            pass

