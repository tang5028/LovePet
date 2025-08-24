''' Modify Note
'''

import logging
import platform
import ModBusSerial
import sys
import json


if platform.system().find("Windows") >= 0:
    uart = "com1"
else :
    uart = "/dev/serial0"

logHandlers = [
    logging.StreamHandler()
]
logging.basicConfig(format='%(asctime)s >> %(message)s',
                    handlers=logHandlers,
                    level=logging.INFO
                    )

def getModelName() -> dict:
    logging.debug('getModelName')
    try :
        modbus = ModBusSerial.ModBusSerial(uart_id=uart)
        reply = modbus.read_input_registers( 1, 0x1E5, 8)
        logging.debug( reply )
        modbus._uart.close()
    except Exception as e:
        logging.error( e )
        return {"result" : "FAIL"}
    else :
        if len(reply) == 8 :
            modelname = bytes()
            for idx in range( len(reply )) :
                modelname += reply[idx].to_bytes(2, 'little')
            return { "result" : "OK", "model_name" : modelname.strip(b'\x00').decode('utf-8') }
        else :
            return {"result" : "FAIL"}

def getVersion() -> dict:
    logging.debug('getVersion')
    try :
        modbus = ModBusSerial.ModBusSerial(uart_id=uart)
        reply = modbus.read_input_registers( 1, 0x1E1, 4 )
        logging.debug( reply )
        modbus._uart.close()
    except Exception as e:
        logging.error( e )
        return {"result" : "FAIL"}
    else :
        if( len( reply ) == 4 ) :
            temp = bytes()
            for idx in range( len( reply)) :
                temp += reply[idx].to_bytes(2, 'little')
            return {"result" : "OK", "version" : temp[:-1].strip(b'\0x00').decode('utf-8') }
        else :
            return {"result" : "FAIL"}
    
def setCharge( port : str, onoff : str ) -> dict:
    logging.debug(f'setCharge {port} {onoff}')

    enable = 0
    try :
        modbus = ModBusSerial.ModBusSerial(uart_id=uart)
        reply = modbus.read_holding_registers( 1, 0x110, 1)
        logging.debug( reply )
    except Exception as e:
        logging.error( e )
        modbus._uart.close()
        return {"result" : "FAIL"}
    else :
        if len(reply) == 1 :
            enable = reply[0]

    if port == "all" :
        if onoff == "on" :
            enable = 0x7FFF
        elif (onoff == 'off') :
            enable = 0x0000
        else :
            modbus._uart.close()
            return {'result' : 'unknown control'}
    elif int(port, 10) in range( 1, 16) :
        portNo = int(port, 10)-1
        if (onoff == 'on') :
            enable = enable  | (1<<portNo)
        elif (onoff == 'off') :
            enable = enable  & (~(1<<portNo))
        else :
            modbus._uart.close()
            return {'result' : 'unknown control'}

    reply = False
    try :
        reply = modbus.write_single_register( 1, 0x110, enable)
        modbus._uart.close()
    except Exception as e:
        logging.error( e )
        return {"result" : "FAIL"}
    else :
        if reply :
            return {"result" : "OK"}
        else :
            return {"result" : "FAIL"}

def getChargeData( port : str ) -> dict:
    logging.debug( f'getChargeData {port}')

    if port == "all" :
        port_start = 1
        port_end = 16
    elif int(port, 10) in range( 1, 16) :
        port_start = int( port, 10 )
        port_end = port_start+1
    else :
        return {'result' : 'Out of range'}

    try :
        modbus = ModBusSerial.ModBusSerial(uart_id=uart)
    except Exception as e :
        logging.error( e )
        return {"result" : "FAIL"}

    ret = {"result" : "", "charge_data" : [] }
    for portNo in range( port_start, port_end) :
        try :
            reply = modbus.read_input_registers(1, 0x117+(portNo-1)*3, 3 )
            logging.debug( reply )
            reply2 = modbus.read_input_registers(1, 0x153+(portNo-1), 1 )
            logging.debug( reply2 )
        except Exception as e:
            logging.error( e )
            return {"result" : "FAIL"}
        else :
            chargeData = { 
                "port" : portNo,
                "voltage" : 0.0,
                "current" : 0.0,
                "capacity" : 0,
                "status" : ""
            }
            if( len( reply ) == 3 ) :
                volt = round(reply[0] * 0.1, 1)
                curr = round(reply[1] * 0.01, 2)
                capacity = reply[2] * 10
                
                ret['result'] = "OK"
                chargeData['voltage'] = volt
                chargeData['current'] = curr
                chargeData['capacity'] = capacity
            else :
                modbus._uart.close()
                return {"result" : "FAIL"}

            if len( reply2 ) == 1 :
                status = reply2[0]
                if status == 0x00 :
                    chargeData['status'] = 'NONE'
                elif status == 0x01 : 
                    chargeData['status'] = 'Charging'
                elif status == 0x02 : 
                    chargeData['status'] = 'Charging'
                elif status == 0x04 :
                    chargeData['status'] = 'Complete'
                elif status >= 0x08:
                    chargeData['status'] = 'Disable'
                elif status == 0x18 :
                    chargeData['status'] = 'OCP'
                elif status == 0x28 :
                    chargeData['status'] = 'TCP'
                elif status == 0x58 :
                    chargeData['status'] = 'SCP'
            else :
                modbus._uart.close()
                return {"result" : "FAIL"}
            
            ret["charge_data"].append(chargeData)
    modbus._uart.close()
    return ret

if __name__ == "__main__" :
    args = sys.argv[1:]
    if len(args) > 0 :
        arg_idx = 0
        while arg_idx < len( args )  :
            if args[arg_idx] == 'getChargeData' :
                ret = getChargeData(args[arg_idx + 1])
                print( json.dumps(ret) )
                arg_idx += 2
            elif args[arg_idx] == 'setCharge' :
                ret = setCharge(args[arg_idx+1], args[arg_idx+2])
                print( json.dumps(ret) )
                arg_idx += 3
            elif args[arg_idx] == 'getVersion' :
                ret = getVersion()
                print(json.dumps(ret))
                arg_idx += 1
            elif args[arg_idx] == 'getModelName' :
                ret = getModelName()
                print(json.dumps(ret))
                arg_idx += 1
            elif args[arg_idx] == '-c' :
                uart = args[arg_idx + 1]
                arg_idx += 2
            else :
                print( json.dumps({'Command' : 'unknow'}))
                arg_idx += 1
    else :
        print("Usage : ")
        print("\tpython scmd15.py {-c com_port} getModelName")
        print("\tpython scmd15.py {-c com_port} getVersion")
        print("\tpython scmd15.py {-c com_port} setCharge #|all on|off")
        print("\tpython scmd15.py {-c com_port} getChargedata #|all")
        print("\twhere ")
        print("\tcom_port :\tuart prot name" )
        print("\t\t\t\"com1\" for windows default,")
        print("\t\t\t\"/dev/serial0\" for RPI default")
        print("\t#        :\tPort Number, 1~15")
        print("\tall        :\tAll Ports")

   
