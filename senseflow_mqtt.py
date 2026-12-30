#!/usr/bin/env python3
"""
SenseFlow - Paso 2: escuchar el broker MQTT.

Qué hace:
  1. Lee las credenciales MQTT y el número de serie (sn) del difusor de
     senseflow_respuestas.json (el archivo que generó senseflow_test.py).
  2. Se conecta al broker por WebSocket seguro (wss://.../ws/iot1/).
  3. Se suscribe a varios topics candidatos. Aún no sabemos el formato exacto,
     así que probamos varios y miramos cuáles acepta el broker.
  4. Imprime cada mensaje que llegue. Mientras está en marcha, toca el difusor
     desde la app (encender, apagar, cambiar intensidad...) para ver qué se envía.

Uso:
  .venv/bin/python senseflow_mqtt.py            # escucha hasta pulsar Ctrl+C
  .venv/bin/python senseflow_mqtt.py 60         # escucha 60 segundos y sale
"""

import json
import sys
import time

import paho.mqtt.client as mqtt

HOST = "www.aiot.senseflowlab.com"
PUERTO = 443  # wss usa el mismo puerto que https
RUTA_WS = "/ws/iot1/"

# --- 1. Credenciales -------------------------------------------------------
with open("senseflow_respuestas.json", encoding="utf-8") as f:
    respuestas = json.load(f)

mqtt_info = respuestas["POST /mqtt/userinfo"]["data"]
usuario = mqtt_info["username"]
contrasena = mqtt_info["password"]
user_id = mqtt_info["user_id"]

# /device/list devuelve habitaciones, y cada habitación una lista de dispositivos.
MIS_DISPOSITIVOS = [
    (d["vendor"], d["sn"])
    for hab in respuestas["POST /device/list"]["data"]
    for d in hab["devices"]
]

# Formato de topic confirmado: dev/<vendor>/<sn>/command/{reply,request}
# Escuchamos reply (lo que informa el difusor) y request (las órdenes que
# manda la app), solo de nuestros propios aparatos.
TOPICS = []
for vendor, sn in MIS_DISPOSITIVOS:
    TOPICS.append(f"dev/{vendor}/{sn}/command/reply")
    TOPICS.append(f"dev/{vendor}/{sn}/command/request")

sn = MIS_DISPOSITIVOS[0][1]  # para el mensaje de "Difusor:" del final

# --- 3. Funciones que paho llama cuando ocurre algo ("callbacks") ----------
suscripciones = {}  # id de la petición -> topic, para saber a qué responde el broker


def al_conectar(cliente, userdata, flags, codigo, propiedades):
    if codigo.is_failure:
        print(f"✘ Conexión rechazada: {codigo}")
        return
    print("✔ Conectado al broker")
    for topic in TOPICS:
        _, mid = cliente.subscribe(topic, qos=0)
        suscripciones[mid] = topic


def al_suscribir(cliente, userdata, mid, codigos, propiedades):
    topic = suscripciones.get(mid, "?")
    codigo = codigos[0]
    estado = "rechazado" if codigo.is_failure else "aceptado"
    print(f"   suscripción {topic!r}: {estado} ({codigo})")


def al_recibir(cliente, userdata, msg):
    hora = time.strftime("%H:%M:%S")
    try:
        contenido = json.dumps(json.loads(msg.payload), ensure_ascii=False)
    except ValueError:
        contenido = msg.payload  # no es JSON: lo mostramos en bruto
    print(f"\n[{hora}] {msg.topic}\n   {contenido}")


def al_desconectar(cliente, userdata, flags, codigo, propiedades):
    print(f"Desconectado: {codigo}")


# --- 4. Conexión -----------------------------------------------------------
# El broker de SenseFlow exige exactamente app_<user_id> como client_id.
cliente = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"app_{user_id}",
    transport="websockets",
    protocol=mqtt.MQTTv5,
)
cliente.ws_set_options(path=RUTA_WS)
cliente.tls_set()  # cifrado TLS con los certificados normales del sistema
cliente.username_pw_set(usuario, contrasena)
cliente.on_connect = al_conectar
cliente.on_subscribe = al_suscribir
cliente.on_message = al_recibir
cliente.on_disconnect = al_desconectar

print(f"Difusor: {sn}  |  usuario MQTT: {usuario[:6]}…")
cliente.connect(HOST, PUERTO, keepalive=60)

segundos = int(sys.argv[1]) if len(sys.argv) > 1 else None
try:
    if segundos:
        cliente.loop_start()      # escucha en segundo plano...
        time.sleep(segundos)      # ...durante N segundos
        cliente.loop_stop()
    else:
        cliente.loop_forever()    # escucha hasta Ctrl+C
except KeyboardInterrupt:
    pass
finally:
    cliente.disconnect()
