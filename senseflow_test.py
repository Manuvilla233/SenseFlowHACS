#!/usr/bin/env python3
"""
SenseFlow - Paso 1: probar la API REST.

Qué hace:
  1. Hace login en /user/login (prueba la contraseña tal cual y, si falla, en MD5).
  2. Con el token, consulta /user/userinfo, /mqtt/userinfo y /device/list.
  3. Muestra las respuestas por pantalla con tokens y contraseñas ocultos
     (esa salida es la que puedes pegar en el chat).
  4. Guarda las respuestas completas, sin ocultar, en senseflow_respuestas.json
     (NO compartas ese archivo: lleva tus tokens).

Uso:
  python3 senseflow_test.py
"""

import getpass
import hashlib
import json

import requests

BASE = "https://www.aiot.senseflowlab.com/iot1"

# Cualquier clave que contenga alguna de estas palabras se oculta al imprimir
PALABRAS_SENSIBLES = ("password", "pwd", "token", "secret", "authorization")

respuestas_completas = {}


def ocultar(obj):
    """Recorre el JSON y sustituye los valores sensibles por '***'."""
    if isinstance(obj, dict):
        return {
            k: "***" if any(p in k.lower() for p in PALABRAS_SENSIBLES) else ocultar(v)
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [ocultar(x) for x in obj]
    return obj


def mostrar(titulo, resp):
    """Imprime el código HTTP y el cuerpo de la respuesta (ocultando lo sensible)."""
    print(f"\n=== {titulo} → HTTP {resp.status_code} ===")
    try:
        datos = resp.json()
        respuestas_completas[titulo] = datos
        print(json.dumps(ocultar(datos), indent=2, ensure_ascii=False))
        return datos
    except ValueError:
        # No era JSON: mostramos el principio del texto
        print(resp.text[:500])
        return None


def peticion(metodo, ruta, token=None, cuerpo=None):
    cabeceras = {"Content-Type": "application/json"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    return requests.request(
        metodo, BASE + ruta, json=cuerpo, headers=cabeceras, timeout=15
    )


def buscar_token(obj):
    """Busca recursivamente 'access_token' o 'token' en la respuesta del login."""
    if isinstance(obj, dict):
        for clave in ("access_token", "accessToken", "token"):
            if isinstance(obj.get(clave), str) and obj[clave]:
                return obj[clave]
        for v in obj.values():
            encontrado = buscar_token(v)
            if encontrado:
                return encontrado
    return None


def login(cuenta, contrasena):
    md5 = hashlib.md5(contrasena.encode()).hexdigest()
    # Solo 2 intentos como máximo, para no arriesgarnos a un bloqueo de cuenta
    for descripcion, pw in (("contraseña tal cual", contrasena), ("contraseña en MD5", md5)):
        # El servidor espera "email" (con "account" responde "invalid parameters")
        resp = peticion("POST", "/user/login", cuerpo={"email": cuenta, "password": pw})
        datos = mostrar(f"Login ({descripcion})", resp)
        token = buscar_token(datos)
        if token:
            print(f"\n✔ Login correcto usando {descripcion}")
            return token
    return None


def consultar(ruta, token):
    """No sabemos si cada endpoint es POST o GET: probamos POST y, si no vale, GET."""
    resp = peticion("POST", ruta, token=token, cuerpo={})
    if resp.status_code in (404, 405):
        resp = peticion("GET", ruta, token=token)
        mostrar(f"GET {ruta}", resp)
    else:
        mostrar(f"POST {ruta}", resp)


def main():
    cuenta = input("Email de tu cuenta SenseFlow: ").strip()
    contrasena = getpass.getpass("Contraseña (no se ve al escribir): ")

    token = login(cuenta, contrasena)
    if not token:
        print("\n✘ No se ha podido hacer login. Pega la salida en el chat para revisarla.")
    else:
        for ruta in ("/user/userinfo", "/mqtt/userinfo", "/device/list"):
            consultar(ruta, token)

    with open("senseflow_respuestas.json", "w", encoding="utf-8") as f:
        json.dump(respuestas_completas, f, indent=2, ensure_ascii=False)
    print("\nRespuestas completas guardadas en senseflow_respuestas.json (no lo compartas).")


if __name__ == "__main__":
    main()
