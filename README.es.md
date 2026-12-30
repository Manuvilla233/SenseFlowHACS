<p align="center">
  <img src="assets/logo.png" alt="SenseFlow" width="280">
</p>

<h1 align="center">SenseFlow para Home Assistant</h1>

<p align="center">
  <a href="README.md">English</a> · <strong>Español</strong>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Manuvilla233&repository=SenseFlowHACS&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Añadir a HACS">
  </a>
</p>

Integración no oficial para controlar los difusores de fragancia **SenseFlow** desde Home Assistant. Usa la misma nube que la app oficial: API REST para el login y MQTT por WebSocket para el control. El estado llega al momento, sin consultas periódicas.

Probada con el modelo **SF101S** (firmware 1.0.67).

## Entidades

Por cada difusor de tu cuenta:

| Entidad | Tipo | Qué hace |
|---|---|---|
| *(nombre del difusor)* | `switch` | Encender / apagar |
| Intensidad | `number` | Nivel de 1 a 9 |
| Luz | `light` | Encender / apagar y brillo |
| Pausa entre pulverizaciones | `sensor` | Segundos entre pulverizaciones (solo encendido) |
| Contador de uso | `sensor` (diagnóstico) | Contador acumulado que da el difusor |
| Señal wifi | `sensor` (diagnóstico) | Señal que informa el difusor |

Al encender el difusor, el propio aparato enciende también su luz, y al apagarlo la apaga.

## Instalación

### Con HACS (recomendado)

Pulsa el botón **Añadir a HACS** de arriba, o hazlo a mano:

1. HACS → menú ⋮ → *Repositorios personalizados* → añade `https://github.com/Manuvilla233/SenseFlowHACS` con tipo **Integración**.
2. Busca **SenseFlow**, instálala y reinicia Home Assistant.

### Manual

Copia la carpeta `custom_components/senseflow` en la carpeta `config/custom_components/` de tu Home Assistant y reinicia.

## Configuración

*Ajustes → Dispositivos y servicios → Añadir integración → SenseFlow*, e introduce el email y la contraseña de la app SenseFlow.

> **Uso junto con la app oficial:** el servidor de SenseFlow solo permite una sesión MQTT activa por cuenta (`app_<user_id>`). Si abres la app oficial con la misma cuenta, Home Assistant cede la conexión durante 60 segundos para no interferir y reconecta automáticamente después. Si quieres usar la app y Home Assistant a la vez sin cortes, comparte el difusor desde la app oficial con una segunda cuenta de SenseFlow y configura esa cuenta en Home Assistant.

## Aviso

No es una integración oficial ni está relacionada con SenseFlow. Si cambian su API, puede dejar de funcionar.
