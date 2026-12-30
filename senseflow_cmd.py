#!/usr/bin/env python3
"""
SenseFlow - Paso 3: mandar un comando a NUESTRO difusor y ver la respuesta.

Imita lo que hace la app: publica en dev/<vendor>/<sn>/command/request un JSON
{"cmd": N, "user": "app_<user_id>", "data": {...}} y escucha /command/reply.

Uso:
  .venv/bin/python senseflow_cmd.py 3                                  # leer estado completo
  .venv/bin/python senseflow_cmd.py 5                                  # info del aparato
  .venv/bin/python senseflow_cmd.py 6 '{"state": {"lighton": true}}'   # encender luz
"""

import json
import sys
import time

import paho.mqtt.client as mqtt

HOST = "www.aiot.senseflowlab.com"

with open("senseflow_respuestas.json", encoding="utf-8") as f:
    respuestas = json.load(f)

mqtt_info = respuestas["POST /mqtt/userinfo"]["data"]
dispositivo = respuestas["POST /device/list"]["data"][0]["devices"][0]
base = f"dev/{dispositivo['vendor']}/{dispositivo['sn']}/command"

# Lo que vamos a mandar, a partir de los argumentos de la línea de comandos
cmd = int(sys.argv[1])
mensaje = {"cmd": cmd, "user": f"app_{mqtt_info['user_id']}"}
if len(sys.argv) > 2:
    mensaje["data"] = json.loads(sys.argv[2])


def al_conectar(cliente, userdata, flags, codigo, propiedades):
    # Primero nos suscribimos a las respuestas y luego publicamos la orden,
    # para no perdernos una respuesta que llegue muy rápido.
    cliente.subscribe(f"{base}/reply")
    cliente.publish(f"{base}/request", json.dumps(mensaje))
    print(f"→ {json.dumps(mensaje, ensure_ascii=False)}")


def al_recibir(cliente, userdata, msg):
    print(f"← {msg.payload.decode()}")


cliente = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"app_{mqtt_info['user_id']}",
    transport="websockets",
    protocol=mqtt.MQTTv5,
)
cliente.ws_set_options(path="/ws/iot1/")
cliente.tls_set()
cliente.username_pw_set(mqtt_info["username"], mqtt_info["password"])
cliente.on_connect = al_conectar
cliente.on_message = al_recibir

cliente.connect(HOST, 443, keepalive=60)
cliente.loop_start()
time.sleep(5)  # damos 5 segundos para que lleguen las respuestas
cliente.loop_stop()
cliente.disconnect()
