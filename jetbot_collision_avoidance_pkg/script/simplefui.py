#!/usr/bin/env python3
import sys
import time
import os
# ROS imports
import rospy
from tkinter import *
from std_msgs.msg import Int32
from PIL import ImageTk, Image
import rospkg
from std_srvs.srv import SetBool, SetBoolRequest, SetBoolResponse


class CollisionAvoidanceDataCollectionGUI(object):

    def __init__(self, simulated_camera=False, camera_topic = "/jetdog/cam/image_raw"):

        self._free_pub = rospy.Publisher('/ignisbot/obstacle_avoidance/free', Int32, queue_size=1)
        self._block_pub = rospy.Publisher('/ignisbot/obstacle_avoidance/block', Int32, queue_size=1)

        self.service_name = '/ignisbot/collision_avoidance_datacollection'
        self.request = SetBoolRequest()

        rospy.wait_for_service(self.service_name)
        self.save_data_image_srv_client = rospy.ServiceProxy(self.service_name, SetBool)

        self.window = Tk()
        self.window.title("Collision Avoidance Ignisbot app")
        self.window.geometry('400x400')

        rospy.loginfo("Getting Path to package...")
        collision_avoidance_pkg_path = rospkg.RosPack().get_path('jetbot_collision_avoidance_pkg')
        blocked_dir = os.path.join(collision_avoidance_pkg_path,'dataset/blocked')
        free_dir = os.path.join(collision_avoidance_pkg_path,'dataset/free')
        init_image_path = os.path.join(collision_avoidance_pkg_path,'script/ria.png')
        init_image_path_2 = os.path.join(collision_avoidance_pkg_path,'script/tc.jpg')

        self._block_img = ImageTk.PhotoImage(Image.open(init_image_path_2))
        self._free_img = ImageTk.PhotoImage(Image.open(init_image_path))

        self.img_panel = Label(self.window, image = self._free_img)
        self.img_panel.grid(column=2, row=0)

        self._free = Int32()
        self._block = Int32()
        self._free.data = 0
        self._block.data = 0

        btn_h = 5
        btn_w = 5

        self.lbl_free = Label(self.window, text="FREE = "+str(self._free.data))
        self.lbl_free.grid(column=0, row=0)
        self.lbl_block = Label(self.window, text="BLOCK = "+str(self._block.data))
        self.lbl_block.grid(column=0, row=1)

        self.btn_free = Button(self.window, text="FREE", command=self.free_clicked, bg="green", fg="white", height = btn_h, width = btn_w)
        self.btn_free.grid(column=1, row=0)

        self.btn_block = Button(self.window, text="BLOCK", command=self.block_clicked, bg="red", fg="white", height = btn_h, width = btn_w)
        self.btn_block.grid(column=1, row=1)

        self.window.mainloop()

    def free_clicked(self):
        # True if free, false if blocked
        self.request.data = True
        response = self.save_data_image_srv_client(self.request)
        saved_image_path = response.message
        saved_img = ImageTk.PhotoImage(Image.open(saved_image_path))
        self.img_panel.configure(image = saved_img)

        self._free.data += 1
        self._free_pub.publish(self._free)
        self.lbl_free.configure(text="FREE = "+str(self._free.data))


    def block_clicked(self):
        self.request.data = False
        response = self.save_data_image_srv_client(self.request)
        saved_image_path = response.message
        saved_img = ImageTk.PhotoImage(Image.open(saved_image_path))
        self.img_panel.configure(image = saved_img)

        self._block.data += 1
        self._block_pub.publish(self._block)
        self.lbl_block.configure(text="BLOCK = "+str(self._block.data))




if __name__ == "__main__":
    rospy.init_node("simplegui_node", log_level=rospy.INFO)
    gui_object = CollisionAvoidanceDataCollectionGUI()
