"""Constantes de la integración SenseFlow."""

DOMAIN = "senseflow"

# API REST (solo se usa al arrancar: login, credenciales MQTT y lista de difusores)
API_BASE = "https://www.aiot.senseflowlab.com/iot1"
API_CODE_OK = 0
API_CODE_BAD_CREDENTIALS = -18

# Broker MQTT por WebSocket seguro (wss), en el mismo puerto que https
MQTT_HOST = "www.aiot.senseflowlab.com"
MQTT_PORT = 443
MQTT_WS_PATH = "/ws/iot1/"

# Números de comando ("cmd") del protocolo
CMD_GET_STATE = 3  # pedir el estado completo
CMD_STATE_CHANGED = 4  # el difusor avisa de lo que ha cambiado
CMD_GET_INFO = 5  # pedir firmware, wifi y señal
CMD_SET_STATE = 6  # cambiar algo: {"state": {"poweron": true}}

# Intensidad ("level")
LEVEL_MIN = 1
LEVEL_MAX = 9

# Brillo de la luz tal y como lo entiende el difusor
BRIGHTNESS_RANGE = (1, 100)
