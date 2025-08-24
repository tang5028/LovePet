from flask import Flask, Response, jsonify,request
import cv2
import threading
import time
import random
import json
import subprocess
import re,os,sys
import netifaces
import subprocess
from queue import Queue
import serial
import serial.tools.list_ports

#from scmd15_cmd.ModBusSerial import ModBusSerial
#import scmd15_cmd.scmd15
module_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scmd15_cmd')
sys.path.append(module_path)
from scmd15_cmd import scmd15
from scmd15_cmd import ModBusSerial

def scanWifiData():
    """
    Scan qrcode to get ssid and pwd from user prepare qrcode
    """
    return None

def setWifiConfig(interface):
    """
    Set the gateway ip to 100 according to netmask and router ip in wifi(wlan0) interface
    """
    return

def infoUser():
    """
    通知使用者ip及port(default 8000)，並請使用者用port forwading or virtual host開通家用網路
    """
    return

def read_config_file(file_path):
    # Create a dictionary to store the key-value pairs,最重要的是usb port與機器表面port的對應
    config_data = {}
    try:
        with open(file_path, 'r') as file:
            content = file.read()
        # Join lines that end with a backslash
        content = content.replace('\\\n', '')
        # Split the content into individual lines
        lines = content.strip().split('\n')
        for line in lines:
            # Check if the line contains an equals sign
            if '=' in line:
                # Split the line at the first '='
                key, value = line.split('=', 1)
                # Clean up key and value, and store in the dictionary
                key = key.strip()
                value = value.strip()
                # For the RELATION value, split it into a dictionary of its own
                if key == 'RELATION':
                    # Use a regular expression to find all key-value pairs
                    relation_pairs = re.findall(r'(\w+=\w+)', value)
                    relation_dict = {}
                    for pair in relation_pairs:
                        sub_key, sub_value = pair.split('=')
                        relation_dict[sub_key] = sub_value
                    config_data[key] = relation_dict
                else:
                    config_data[key] = value
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")
    except ValueError:
        print("Error: Invalid file format.")
    return config_data

def find_serial_port_by_id(vendor_id, product_id):
    """
    Finds the serial port name for a given Vendor ID and Product ID.
    
    Args:
        vendor_id (str): The hexadecimal Vendor ID (e.g., '1a86').
        product_id (str): The hexadecimal Product ID (e.g., '7523').
        
    Returns:
        str: The device path (e.g., '/dev/ttyUSB0') or None if not found.
    """
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if port.vid is not None and port.pid is not None:
            # pyserial returns VID and PID as integers, so we convert our strings
            # to integers for comparison.
            if int(port.vid) == int(vendor_id, 16) and int(port.pid) == int(product_id, 16):
                print(f"Found device '{port.description}' at port {port.device}")
                return port.device
    print(f"Serial device with VID:{vendor_id} and PID:{product_id} not found.")
    return None

def serial_comm(comport):
    BAW2=ModBusSerial(uart_id=sys.argv[1], baudrate=9600, data_bits=8, stop_bits=1)
    address = int(sys.argv[5] + sys.argv[6], 16)
    readLen = int(sys.argv[7] + sys.argv[8], 16)
    nSlave = int(sys.argv[3],16)
    total_energy=BAW2.read_holding_registers(nSlave,address, readLen)    
    nAmmeter=int(total_energy[0])/int(sys.argv[2],10)
    print(f"{nAmmeter:.2f}")

def get_usb_devices_t():
    """
    Executes 'lsusb -t' and returns the output.
    """
    try:
        # The 'lsusb -t' command shows USB devices in a tree-like format.
        result = subprocess.run(['lsusb', '-t'], capture_output=True, text=True, check=True)
        return result.stdout
    except FileNotFoundError:
        return "Error: 'lsusb' command not found. Please install 'usbutils'."
    except subprocess.CalledProcessError as e:
        return f"Error executing 'lsusb': {e}"

def parse_lsusb_t_with_parents(lsusb_output):
    """
    Parses the output of 'lsusb -t' and extracts device properties, including parent devices.
    """
    if "Error" in lsusb_output:
        return lsusb_output, []

    lines = lsusb_output.strip().split('\n')
    devices = []
    
    # A dictionary to hold the parent device ID for each indentation level
    # The key is the indentation level (number of spaces), and the value is the parent device dict.
    parent_map = {}
    
    # Regex to find Bus, Dev, and properties
    bus_dev_pattern = re.compile(r'Bus (\d+)\.Port (\d+): Dev (\d+),.*')
    port_dev_pattern = re.compile(r'Port (\d+): Dev (\d+),.*')
    property_pattern = re.compile(r'^(?:\s*\|__\s*)?(.*)')

    for line in lines:
        if not line:
            continue      
        # Calculate indentation level.
        # Indentation is determined by the number of leading spaces before '|__ '.
        indent_level = len(line) - len(line.lstrip())
        
        # Extract properties
        match = property_pattern.search(line)
        if not match:
            continue
        
        properties_str = match.group(1).lstrip()
        #print(f"indent level:{indent_level}")
        #print(properties_str)
        # Check if the line is a new device entry
        if 'Dev' in properties_str:
            # Try to match a top-level bus device first
            device_match = bus_dev_pattern.search(line)
            # If no match, try to match an indented port device
            if not device_match:
                device_match = port_dev_pattern.search(line)
                match_type = '2'
            else:
               match_type = '1'
            if device_match:
                if match_type == '1':
                # Top-level device has Bus, Port, and Dev numbers
                    port_num = int(device_match.group(2))
                    dev_num = int(device_match.group(3))
                else:
                    port_num = int(device_match.group(1))
                    dev_num = int(device_match.group(2))
                device = {
                    'port':port_num,
                    'dev': dev_num,
                    'properties': {},
                    'parent_dev': None
                }
                
                # The parent is the device at the next higher indentation level
                # For example, if current device is at indent 8, its parent is at indent 4.
                # Indent levels are typically even numbers 4, 8, 12...).
                parent_indent = indent_level - 4
                
                if parent_indent in parent_map:
                    device['parent_dev'] = parent_map[parent_indent]['dev']
                
                # Parse all properties from the rest of the string
                prop_parts = properties_str.split(',')
                for prop_part in prop_parts[1:]: # Skip bus and dev info
                    key_value = prop_part.strip().split('=', 1)
                    if len(key_value) == 2:
                        key, value = key_value
                        device['properties'][key.strip()] = value.strip()
                    elif len(key_value) == 1:
                        key = key_value[0].strip()
                        device['properties'][key] = True
                
                devices.append(device)
                
                # Update the parent_map for the current indentation level
                parent_map[indent_level] = device

    return "Success", devices

def combine_device_info(devices_t,devices,port_table):
    """
    Combine the parent DEV to correspond device
    """
    if not devices:
        print("No USB devices found or could not parse the output.")
        return

    for device in devices:
        dev_no = device['device_number']
        #print(f"device number:{dev_no}")
        found_item = next((item for item in devices_t if int(item['dev']) == int(dev_no)), None)
        if found_item == None:
            continue
        device['parent_dev'] = found_item['parent_dev']
        virtual_port = "D" + str(found_item['parent_dev']) + "_p" + str(found_item['port'])
        device['face_port_no'] = port_table[virtual_port].replace('p','')

def list_usb_devices():
    """
    Lists all connected USB devices on a Raspberry Pi and displays their properties.
    """
    try:
        output = subprocess.check_output("lsusb").decode("utf-8")
    except subprocess.CalledProcessError as e:
        print(f"Error executing lsusb: {e}")
        return

    devices = []
    for line in output.splitlines():
        if line:
            parts = line.split()
            if len(parts) >= 6:
                #bus_num = parts[1]
                dev_num = parts[3].replace(":", "")
                device_id = parts[5].split(":")
                if int(dev_num) < 8:
                   continue
                description = " ".join(parts[6:])
                serial = ""
                if "serial" in description.lower():
                    serial = find_serial_port_by_id(device_id[0],device_id[1])
                devices.append({
                 #   "bus_number": bus_num,
                    "device_number": dev_num,
                    "vendor_id": device_id[0],
                    "product_id": device_id[1],
                    "description": description,
                    "serial":serial
                })
    return devices

def get_network_info():
    """
    Retrieves the IP, subnet mask, and router IP of the local device.
    """
    try:
        # Get a list of all network interfaces
        interfaces = netifaces.interfaces()
        
        # Iterate through the interfaces to find the one with an IPv4 address
        for interface in interfaces:
            if interface.startswith("wlan") == False:
                continue
            addresses = netifaces.ifaddresses(interface)
            
            # Check if the interface has an IPv4 address
            if netifaces.AF_INET in addresses:
                ipv4_info = addresses[netifaces.AF_INET][0]
                
                # Get the IP address, subnet mask, and default gateway
                ip_address = ipv4_info.get('addr')
                netmask = ipv4_info.get('netmask')
                
                # Get the default gateway (router IP)
                gateways = netifaces.gateways()
                default_gateway = gateways['default'][netifaces.AF_INET][0]
                
                print(f"Interface Name: {interface}")
                print(f"IP Address: {ip_address}")
                print(f"Subnet Mask: {netmask}")
                print(f"Router IP (Gateway): {default_gateway}")
                
                # We've found the info, so we can stop
                return interface
        return None

    except Exception as e:
        print(f"An error occurred: {e}")

def get_camera_info():
    """使用 v4l2-ctl 查詢所有攝影機的名稱和索引"""
    try:
        # 執行 v4l2-ctl --list-devices
        result = subprocess.run(['v4l2-ctl', '--list-devices'], capture_output=True, text=True, check=True)
        output = result.stdout
        
        cameras = {}
        current_camera_name = None
        
        # 使用正規表達式解析輸出
        lines = output.split('\n')
        for line in lines:
            line = line.strip()
            # 找到攝影機名稱 (例如: Logitech HD Pro Webcam C920)
            if '(usb-' in line and '/dev/video' not in line:
                current_camera_name = line.split('(')[0].strip()
            # 找到對應的 /dev/video* 檔案
            elif '/dev/video' in line and current_camera_name:
                video_device = line.strip()
                match = re.search(r'video(\d+)', video_device)
                if match:
                    #index = int(match.group(1))
                    index = match.group(1)
                    cameras[index] = current_camera_name
                    current_camera_name = None # 重置
        return cameras
    
    except subprocess.CalledProcessError as e:
        print(f"執行指令時發生錯誤: {e}")
        return {}
    except FileNotFoundError:
        print("未安裝 v4l-utils。請執行 sudo apt-get install v4l-utils")
        return {}

def setCameras(cameras_name):
    """將找到的所有攝影機的索引放入dict,有些可能not open要跳過"""
    cameras = {}
    for i, camera_index in enumerate(cameras_name):
        index = int(camera_index)
        camera = cv2.VideoCapture(index)
        if camera.isOpened():
            # 如果能成功開啟，印出該 index
            print(f"找到攝影機，index 為: {camera_index}")
            # 讀取一幀影像以確認攝影機是否正常工作
            ret, frame = camera.read()
            if ret:
                print("影像讀取成功！")
            else:
                print("影像讀取失敗，但裝置存在。")
        
            # 釋放資源
            camera.release()
            cameras[i] = index
        else:
            print(f"Index {i} 沒有找到攝影機。")
    return cameras
def set_camera_config(index):
    camera = cv2.VideoCapture(index)
    # Set camera properties
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_FPS, 20)
    return camera

def read_camera(index):
    """A function to run in a separate thread for each camera."""
    global latest_frames
    camera = set_camera_config(index)

    # Store the camera object
    #cameras[index] = camera
    
    print(f"Starting frame capture for camera index {index}...")

    while True:
        if not camera.isOpened():
         #   print(f"Camera index {index} is not open, retrying in 5 seconds...")
            time.sleep(5)
            camera = set_camera_config(index)
            continue
        
        success, frame = camera.read()
        
        if success:
            ret, buffer = cv2.imencode('.jpg', frame)
            with frame_locks[index]:
                latest_frames[index] = buffer.tobytes()
        else:
           # print(f"Failed to read frame from camera index {index}, retrying...")
            camera.release()
            time.sleep(5)
            camera = set_camera_config(index)
        
        # Add a short delay to control the FPS
        #time.sleep(0.01)
        cv2.waitKey(50)

def get_camera_stream(index_str):
    index = int(index_str)
    while True:
        with frame_locks[index]:
            if index in latest_frames and latest_frames[index] is not None:
                frame = latest_frames[index]
            else:
                continue

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        
        time.sleep(0.05) # Short sleep to prevent CPU hogging

def perform_command():
    """
    執行開關電源，設定名稱、關聯及排程，事獨立的thread
    """
    while True:
        try:
            data = action_queue.get(timeout=1) # Get an item from the queue with a timeout
            if data['type'] == 'action':
                print(scmd15.setCharge(data['target'],data['action']))
            elif data['type'] == 'set_name':
                combineNameAndWrite(data,True)
            time.sleep(random.uniform(0.2, 0.8)) # Simulate work
            action_queue.task_done() # Signal that the task is complete
        except Exception:
            # The queue is empty and the timeout was rea
            None
def combineNameAndWrite(data,write_flag):
    """
    will update global variable usb_devices
    """
    if data == None:
        return;
    write_data = {}
    for index in range(len(usb_devices)):
        port_no = usb_devices[index]['face_port_no']
        if int(port_no) > 5:
            break      
        #found_item = next((item for item in data if port_no in item), None)
        write_data[port_no] = data[port_no]
        usb_devices[index]['name'] = data[port_no]

    if write_flag:
        file_name = 'petConfig/name_config.txt'
        try:
            with open(file_name, 'w') as file:
                file.write(json.dumps(write_data, indent=4))
            print(f"Content successfully written to '{file_name}'.")
        except IOError as e:
            print(f"Error writing to file '{file_name}': {e}")

def readFileAsJson(file_path):
    try:
        with open(file_path, 'r') as file:
            # json.load() reads the file object and converts its content
            # into a Python dictionary or list.
            data = json.load(file)
            return data
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")
        return None
    except json.JSONDecodeError as e:
        print(f"Error: Could not decode JSON from the file. Details: {e}")
        return None

def unkownDevice(usb_devices):
    """
    lsusb沒讀到的，但可能有設備插上，如燈
    """
    seq = 0
    for index in range(5):
        port_no = usb_devices[seq]['face_port_no']
        if index + 1 < int(port_no):
            unknown = {}
            unknown['face_port_no'] = str(index + 1)
            unknown['description'] = "未知"
            usb_devices.append(unknown)
        else:
            seq += 1
    return usb_devices

def createHtml(cameras,usb_devices):
    camera_content = "" 
    # 迴圈遍歷傳入的攝影機 ID 列表
    for cam_id in range(len(cameras)):
        # 使用 f-string 格式化來動態生成 <h1> 和 <img> 標籤
        # 並將它們附加到 dynamic_content 字串中
        camera_content += f"""
        <div class="camera-frame">
        <span>Live Camera Feed {cameras[cam_id]}</span>
        <img src="/video_feed/{cam_id}"></div>
        """
    devices_content = ""
    name_content = ""
    #seq = 0
    for index in range(5):
        port_no = usb_devices[index]['face_port_no']
        # if index + 1 < int(port_no):
        #      devices_content += f"""        
        #         <div data-value={str(index + 1)}>未知</div>
        #      """
        #      name_content += f"""        
        #          <div class="input-group">
        #             <label>{str(index + 1)}：</label>
        #             <input type="text" value = "未知">
        #         </div>
        #      """
        # else:
            # name = usb_devices[seq]['description']
            # if "name" in usb_devices[seq]:
            #     name = usb_devices[seq]['name']
            # devices_content += f"""        
            # <div data-value={port_no}>{name}</div>
            # """
            # name_content += f"""        
            #  <div class="input-group">
            #         <label>{port_no}：</label>
            #         <input type="text" value = "{name}">
            #     </div>
            # """
            # seq += 1
        name = usb_devices[index]['description']
        if "name" in usb_devices[index]:
            name = usb_devices[index]['name']
        devices_content += f"""        
            <div data-value={port_no}>{name}</div>
            """
        name_content += f"""        
             <div class="input-group">
                    <label>{port_no}：</label>
                    <input type="text" value = "{name}">
                </div>
            """
    devices_content += f"""
         <div data-value="" class="float-right">^</div>
         """
    name_content += f"""
         <div data-value="" class="float-right">^</div>
         """
    with open("main.html", "r", encoding='utf-8') as file:
        template_content = file.read()
        return template_content.format(
           camera_content=camera_content,
           devices_content=devices_content,
           name_content = name_content
        )

#以下與HTTP end point有關
app = Flask(__name__)
#app = Flask(__name__, static_folder='.', static_url_path='/')

#query照相機資訊
@app.route('/query_camera_info',methods=['GET','POST'])
def query_camera_info():
    global cameras_name
    print(cameras_name)
    return str(cameras_name)

#執行電源開關
@app.route('/action',methods=['GET','POST'])
def action():
   data = request.get_json()
   data['type'] = 'action'
   #print(scmd15.setCharge(data['target'],data['action']))
   action_queue.put(data) # Adds an item to the queue
   return "ok"

#設定設備名稱
@app.route('/setName',methods=['GET','POST'])
def setName():
   data = request.get_json()
   data['type'] = 'set_name'
   print(data)
   #print(scmd15.setCharge(data['target'],data['action']))
   action_queue.put(data) # Adds an item to the queue
   return "ok"

# 顯示網頁
@app.route('/')
def index():
    return createHtml(cameras,usb_devices)

# 影像串流
@app.route('/video_feed/<target>')
def video_feed(target):
    return Response(get_camera_stream(target), mimetype='multipart/x-mixed-replace; boundary=frame')

# start main program   
# # A thread-safe FIFO queue for gateway action
action_queue = Queue()    
interface = get_network_info()
if interface == None:
    interface = scanWifiData()
    setWifiConfig(interface)
    infoUser()
config = read_config_file("petConfig/config.txt")
usb_devices = list_usb_devices()
print("==================================")
lsusb_output = get_usb_devices_t()   
# Check if lsusb command ran successfully
if "Error" in lsusb_output:
    print(lsusb_output)
else:
    status, usb_devices_t = parse_lsusb_t_with_parents(lsusb_output)
    if status == "Success":
        combine_device_info(usb_devices_t,usb_devices,config['RELATION'])
    else:
        print(f"Parsing failed: {status}")
#first sort usb devices by face_port_no
usb_devices = sorted(usb_devices, key=lambda item: int(item['face_port_no']))
#add unknown device json
usb_devices = unkownDevice(usb_devices)
#sort again
usb_devices = sorted(usb_devices, key=lambda item: int(item['face_port_no']))
#read name data from name_config.txt file and update content of each usb device
combineNameAndWrite(readFileAsJson("petConfig/name_config.txt"),False)
print(usb_devices)
print("***************************************")
#get_network_info()
#get camera的廠商名稱，這與lsusb取出的不同，難合併
cameras_name = get_camera_info()
#usb_devices = [{'bus_number': '001', 'device_number': '022', 'device_id': '1a86:7523', 'description': 'QinHeng Electronics CH340 serial converter', 'parent_dev': 7, 'face_port_no': '2'}, {'bus_number': '001', 'device_number': '016', 'device_id': '1206:2107', 'description': 'SYNNIX CL-2000', 'parent_dev': 7, 'face_port_no': '3'}, {'bus_number': '001', 'device_number': '020', 'device_id': '046d:0825', 'description': 'Logitech, Inc. Webcam C270', 'parent_dev': 7, 'face_port_no': '4'}, {'bus_number': '001', 'device_number': '011', 'device_id': '0bda:c811', 'description': 'Realtek Semiconductor Corp. 802.11ac NIC', 'parent_dev': 5, 'face_port_no': '15'}]
#cameras_name = {"0":"test"}
print("camera info:" + str(cameras_name))

threading.Thread(target=perform_command).start()
# 全域變數，用於儲存最新的影像幀
latest_frames = {}
# 鎖定，確保讀寫安全
frame_locks = {}
cameras = setCameras(cameras_name) #正式使用的camera序號及廠商名稱
# Initialize locks, buffers, and threads for each camera
for i in range(len(cameras)) : 
    idx = cameras[i]
    latest_frames[idx] = None
    frame_locks[idx] = threading.Lock()
    thread = threading.Thread(target=read_camera, args=(idx,))
    thread.daemon = True
    thread.start()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, threaded=True)