# Copyright (c) 2017 Adafruit Industries
# Author: Tony DiCola & James DeVito
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
import time

from jetbot.utils.utils import get_ip_address
from jetbot import ads1115
from jetbot import ina219
import os
import subprocess

adress = os.popen("i2cdetect -y -r 1 0x48 0x48 | egrep '48' | awk '{print $2}'").read()
if(adress=='48\n'):
    ads = ads1115.ADS1115()
else:
    ads = None

adress = os.popen("i2cdetect -y -r 1 0x41 0x41 | egrep '41' | awk '{print $2}'").read()
if(adress=='41\n'):
    ina = ina219.INA219(addr=0x41)
else:
    ina = None

Charge = False

def ip_address(interface):
    try:
        if network_interface_state(interface) == 'down':
            return None
        cmd = "ifconfig %s | grep -Eo 'inet (addr:)?([0-9]*\.){3}[0-9]*' | grep -Eo '([0-9]*\.){3}[0-9]*' | grep -v '127.0.0.1'" % interface
        return subprocess.check_output(cmd, shell=True).decode('ascii')[:-1]
    except:
        return None


def network_interface_state(interface):
    try:
        with open('/sys/class/net/%s/operstate' % interface, 'r') as f:
            return f.read()
    except:
        return 'down' # default to down

while True:

    
    # Shell scripts for system monitoring from here : https://unix.stackexchange.com/questions/119126/command-to-display-memory-usage-disk-usage-and-cpu-load
    cmd = "top -bn1 | grep load | awk '{printf \"CPU Load: %.2f\", $(NF-2)}'"
    CPU = subprocess.check_output(cmd, shell = True )
    cmd = "free -m | awk 'NR==2{printf \"Mem:%s/%sMB %.1f%%\", $3,$2,$3*100/$2 }'"
    MemUsage = subprocess.check_output(cmd, shell = True )
    cmd = "df -h | awk '$NF==\"/\"{printf \"Disk:%d/%dGB %s\", $3,$2,$5}'"
    Disk = subprocess.check_output(cmd, shell = True )

    # Write two lines of text. 
    if(ina != None):
        print("INA FOUND="+str(ina))

        if ip_address('eth0') is not None:
            print('IP: ' + str(ip_address('eth0')))
        elif ip_address('wlan0') is not None:
            print('IP: ' + str(ip_address('wlan0')))
        else:
            print('IP: not available')

        bus_voltage = ina.getBusVoltage_V()        # voltage on V- (load side)
        current = ina.getCurrent_mA()              # current in mA
        p = bus_voltage/12.6*100
        if(p > 100):p = 100
        if(current > 30):
            Charge = not Charge
        else:
            Charge = False

        if(Charge == False):
            print('CHARGING...')
        else:
            print('*CHARGED*')
        print(("%.1fV")%bus_voltage + ("  %.2fA")%(current/1000) + ("  %2.0f%%")%p)    
        print(str(MemUsage.decode('utf-8')))
        print(str(Disk.decode('utf-8')))
    elif(ads != None):
        print("ADS FOUND="+str(ina))

        value=ads.readVoltage(4)/1000.0
        print("eth0: " + str(get_ip_address('eth0')))
        print("wlan0: " + str(get_ip_address('wlan0')))
        print(str(MemUsage.decode('utf-8')))
        print(str(Disk.decode('utf-8')) + (" %.1f")%value)
    else:
        print("NO CHIP DETECTED")

    time.sleep(1)

