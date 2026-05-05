
from random import randint



# game_engine.py
# -------------------------------------------------
# You must implement ALL game logic in this file.
# You must design:
#   - Game state structure
#   - Board representation
#   - Player representation
#   - Turn control
# -------------------------------------------------

# Each function should return a dictionary including a "message_type" field indicating if the message is a "broadcast" (to be sent to all players)
# or a "unicast" (to be sent only to the requesting player), and the relevant data fields for the client(s) to update their state.


# Pieces colors for two players
COLORS=["red","blue"]
# Game states: waiting for players, defining turn order, in progress, finished
GAME_STATES=["waiting_for_players","defining_turn_order","in_progress","finished"]

# Function to generate random dice rolls
def random_dices(): 
       return randint(1, 6),randint(1, 6)

# Only used during turn order definition phase
first_turn={"draw":set(),"rolls" :0,"dice_value":0,"turn":None}

# You should add more fields to board_state to represent the complete state of the board, such as the position of the pieces, the state of each player, etc. 
# For now, only the players, the current player, the dice value, and the game state are included.
board_state={    
    "players":[],
    "current_player": None,
    "dices_value": (0,0),
    "game_state": GAME_STATES[0]  
}







# =================================================
# GESTIÓN DE JUGADORES
# =================================================

def agregar_jugador(nombre_jugador, id_jugador):
    """
    Agrega un nuevo jugador a la partida.
    - Máximo 4 jugadores
    - Asigna color automático
    - Inicializa fichas en -1 (en cárcel)
    """
    global estado_tablero
    
    if len(estado_tablero["jugadores"]) >= MAXIMO_JUGADORES:
        return {
            "tipo_mensaje": "broadcast",
            "estado": "error",
            "mensaje": f"Máximo {MAXIMO_JUGADORES} jugadores permitidos",
            "estado_tablero": estado_tablero
        }
    
    # Verifica si el jugador ya existe
    for jugador in estado_tablero["jugadores"]:
        if jugador["id"] == id_jugador:
            return {
                "tipo_mensaje": "broadcast",
                "estado": "error",
                "mensaje": "El jugador ya existe",
                "estado_tablero": estado_tablero
            }
    
    color = COLORES[len(estado_tablero["jugadores"])]
    
    nuevo_jugador = {
        "id": id_jugador,
        "nombre": nombre_jugador,
        "color": color,
        "fichas": [-1, -1, -1, -1],
        "puntuacion": 0,
        "finalizado": False
    }
    
    estado_tablero["jugadores"].append(nuevo_jugador)
    
    # Si ya hay 2 jugadores, cambiar a fase de determinación de turno
    if len(estado_tablero["jugadores"]) == 2:
        estado_tablero["estado_juego"] = ESTADOS_JUEGO[1]
        estado_tablero["jugador_actual"] = estado_tablero["jugadores"][0]["id"]
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "mensaje": f"Jugador {nombre_jugador} ({color}) se unió al juego",
        "estado_tablero": estado_tablero
    }


def obtener_mi_id(id_jugador):
    """
    Retorna el ID del jugador solicitante.
    """
    jugador = None
    for j in estado_tablero["jugadores"]:
        if j["id"] == id_jugador:
            jugador = j
            break
    
    return {
        "tipo_mensaje": "unicast",
        "estado": "ok",
        "id": id_jugador,
        "info_jugador": jugador
    }


def obtener_jugadores():
    """
    Retorna lista de todos los jugadores y sus estados.
    """
    info_jugadores = []
    for jugador in estado_tablero["jugadores"]:
        info_jugadores.append({
            "id": jugador["id"],
            "nombre": jugador["nombre"],
            "color": jugador["color"],
            "fichas": jugador["fichas"],
            "finalizado": jugador["finalizado"],
            "puntuacion": jugador["puntuacion"]
        })
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "jugadores": info_jugadores,
        "total": len(info_jugadores)
    }


def eliminar_jugador(id_jugador):
    """
    Elimina un jugador de la partida.
    """
    global estado_tablero
    
    estado_tablero["jugadores"] = [j for j in estado_tablero["jugadores"] if j["id"] != id_jugador]
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "mensaje": f"Jugador {id_jugador} eliminado",
        "estado_tablero": estado_tablero
    }


# =================================================
# GESTIÓN DE TURNOS
# =================================================

def obtener_jugador_actual():
    """
    Retorna el ID del jugador actual.
    """
    return estado_tablero["jugador_actual"]


def siguiente_turno():
    """
    Avanza al siguiente turno del próximo jugador elegible.
    """
    global estado_tablero
    
    indice_actual = None
    for i, jugador in enumerate(estado_tablero["jugadores"]):
        if jugador["id"] == estado_tablero["jugador_actual"]:
            indice_actual = i
            break
    
    if indice_actual is None:
        return {"tipo_mensaje": "broadcast", "estado": "error", "mensaje": "Jugador actual no encontrado"}
    
    siguiente_indice = (indice_actual + 1) % len(estado_tablero["jugadores"])
    intentos = 0
    
    while estado_tablero["jugadores"][siguiente_indice]["finalizado"] and intentos < len(estado_tablero["jugadores"]):
        siguiente_indice = (siguiente_indice + 1) % len(estado_tablero["jugadores"])
        intentos += 1
    
    estado_tablero["jugador_actual"] = estado_tablero["jugadores"][siguiente_indice]["id"]
    estado_tablero["contador_turnos"] += 1
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "mensaje": f"Turno de {estado_tablero['jugadores'][siguiente_indice]['nombre']}",
        "jugador_actual": estado_tablero["jugador_actual"],
        "estado_tablero": estado_tablero
    }


def es_turno_jugador(id_jugador):
    """
    Verifica si es el turno del jugador especificado.
    """
    return estado_tablero["jugador_actual"] == id_jugador
   




# =================================================
# LÓGICA DE DADOS
# =================================================

def lanzar_dados(id_jugador):
    """
    Lanza los dados. Maneja la fase de determinación de turno y el juego normal.
    """
    global estado_tablero, primer_turno
    
    # Fase de determinación de turno
    if estado_tablero["estado_juego"] == ESTADOS_JUEGO[1]:
        if not es_turno_jugador(id_jugador):
            return {
                "tipo_mensaje": "broadcast",
                "estado": "error",
                "mensaje": "No es tu turno"
            }
        
        dado1, dado2 = dados_aleatorios()
        primer_turno["lanzamientos"] += 1
        suma_dados = dado1 + dado2
        
        if suma_dados > primer_turno["valor_dado"]:
            primer_turno["empate"].clear()
            primer_turno["empate"].add(id_jugador)
            primer_turno["turno"] = id_jugador
            primer_turno["valor_dado"] = suma_dados
        elif suma_dados == primer_turno["valor_dado"]:
            primer_turno["empate"].add(id_jugador)
        
        estado_tablero["ultimo_dado"] = (dado1, dado2)
        
        if primer_turno["lanzamientos"] < len(estado_tablero["jugadores"]):
            indice_actual = None
            for i, j in enumerate(estado_tablero["jugadores"]):
                if j["id"] == id_jugador:
                    indice_actual = i
                    break
            siguiente_indice = (indice_actual + 1) % len(estado_tablero["jugadores"])
            estado_tablero["jugador_actual"] = estado_tablero["jugadores"][siguiente_indice]["id"]
        
        if primer_turno["lanzamientos"] == len(estado_tablero["jugadores"]):
            if len(primer_turno["empate"]) == 1:
                estado_tablero["jugador_actual"] = primer_turno["turno"]
                estado_tablero["estado_juego"] = ESTADOS_JUEGO[2]
                estado_tablero["ultimo_dado"] = (0, 0)
                
                return {
                    "tipo_mensaje": "broadcast",
                    "estado": "ok",
                    "mensaje": f"Comienza el juego. Turno de {primer_turno['turno']}",
                    "dados": (dado1, dado2),
                    "estado_tablero": estado_tablero
                }
            else:
                primer_turno["lanzamientos"] = 0
                primer_turno["turno"] = None
                primer_turno["empate"] = set()
                primer_turno["valor_dado"] = 0
                estado_tablero["jugador_actual"] = estado_tablero["jugadores"][0]["id"]
                
                return {
                    "tipo_mensaje": "broadcast",
                    "estado": "ok",
                    "mensaje": "Empate en dados. Lanzando nuevamente...",
                    "dados": (dado1, dado2),
                    "estado_tablero": estado_tablero
                }
        
        return {
            "tipo_mensaje": "broadcast",
            "estado": "ok",
            "mensaje": f"Dados: {dado1} + {dado2}",
            "dados": (dado1, dado2),
            "estado_tablero": estado_tablero
        }
    
    # Fase de juego en progreso
    if estado_tablero["estado_juego"] == ESTADOS_JUEGO[2]:
        if not es_turno_jugador(id_jugador):
            return {
                "tipo_mensaje": "broadcast",
                "estado": "error",
                "mensaje": "No es tu turno"
            }
        
        dado1, dado2 = dados_aleatorios()
        estado_tablero["ultimo_dado"] = (dado1, dado2)
        
        return {
            "tipo_mensaje": "broadcast",
            "estado": "ok",
            "mensaje": f"Dados: {dado1} + {dado2}",
            "dados": (dado1, dado2),
            "estado_tablero": estado_tablero
        }
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "error",
        "mensaje": "Estado de juego inválido"
    }


def obtener_ultimo_dado():
    """
    Retorna el último valor de dados lanzado.
    """
    return estado_tablero["ultimo_dado"][0] + estado_tablero["ultimo_dado"][1]


# =================================================
# GESTIÓN DE FICHAS
# =================================================

def obtener_fichas_jugador(id_jugador):
    """
    Retorna todas las fichas del jugador y sus posiciones.
    """
    for jugador in estado_tablero["jugadores"]:
        if jugador["id"] == id_jugador:
            fichas = []
            for i, pos in enumerate(jugador["fichas"]):
                fichas.append({
                    "id_ficha": i,
                    "posicion": pos,
                    "en_carcel": pos == -1,
                    "en_casa": pos >= TAMAÑO_TABLERO + RECTA_FINAL
                })
            return {
                "tipo_mensaje": "unicast",
                "estado": "ok",
                "id_jugador": id_jugador,
                "fichas": fichas
            }
    
    return {
        "tipo_mensaje": "unicast",
        "estado": "error",
        "mensaje": "Jugador no encontrado"
    }


def obtener_posicion_ficha(id_jugador, id_ficha):
    """
    Retorna la posición actual de una ficha específica.
    """
    for jugador in estado_tablero["jugadores"]:
        if jugador["id"] == id_jugador:
            if 0 <= id_ficha < MAXIMO_FICHAS:
                return {
                    "tipo_mensaje": "unicast",
                    "estado": "ok",
                    "id_ficha": id_ficha,
                    "posicion": jugador["fichas"][id_ficha]
                }
    
    return {
        "tipo_mensaje": "unicast",
        "estado": "error",
        "mensaje": "Ficha no encontrada"
    }


def puede_mover_ficha(id_jugador, id_ficha, valor_dado):
    """
    Valida si una ficha puede moverse.
    - En cárcel: necesita 5+ o dados dobles
    - No debe exceder la meta
    """
    jugador = None
    for j in estado_tablero["jugadores"]:
        if j["id"] == id_jugador:
            jugador = j
            break
    
    if not jugador or id_ficha < 0 or id_ficha >= MAXIMO_FICHAS:
        return False
    
    posicion_actual = jugador["fichas"][id_ficha]
    
    # Si está en cárcel
    if posicion_actual == -1:
        dado1, dado2 = estado_tablero["ultimo_dado"]
        if valor_dado >= 5 or (dado1 == dado2):
            return True
        return False
    
    nueva_posicion = posicion_actual + valor_dado
    
    # No puede exceder la meta
    if nueva_posicion > TAMAÑO_TABLERO + RECTA_FINAL:
        return False
    
    return True


def mover_ficha(id_jugador, id_ficha):
    """
    Ejecuta el movimiento de una ficha.
    """
    global estado_tablero
    
    if not es_turno_jugador(id_jugador):
        return {
            "tipo_mensaje": "broadcast",
            "estado": "error",
            "mensaje": "No es tu turno"
        }
    
    jugador = None
    indice_jugador = None
    for i, j in enumerate(estado_tablero["jugadores"]):
        if j["id"] == id_jugador:
            jugador = j
            indice_jugador = i
            break
    
    if not jugador or id_ficha < 0 or id_ficha >= MAXIMO_FICHAS:
        return {
            "tipo_mensaje": "broadcast",
            "estado": "error",
            "mensaje": "Ficha inválida"
        }
    
    posicion_actual = jugador["fichas"][id_ficha]
    dado1, dado2 = estado_tablero["ultimo_dado"]
    valor_dado = dado1 + dado2
    
    # Si está en cárcel
    if posicion_actual == -1:
        if valor_dado < 5 and dado1 != dado2:
            return {
                "tipo_mensaje": "broadcast",
                "estado": "error",
                "mensaje": "Necesitas 5+ o dados dobles para salir de cárcel"
            }
        nueva_posicion = 0
    else:
        nueva_posicion = posicion_actual + valor_dado
    
    if nueva_posicion > TAMAÑO_TABLERO + RECTA_FINAL:
        return {
            "tipo_mensaje": "broadcast",
            "estado": "error",
            "mensaje": "El movimiento excede la meta"
        }
    
    jugador["fichas"][id_ficha] = nueva_posicion
    
    # Verificar captura
    capturada = verificar_captura(id_jugador, nueva_posicion, indice_jugador)
    
    # Verificar victoria
    if ha_ganado_jugador(id_jugador):
        jugador["finalizado"] = True
        estado_tablero["estado_juego"] = ESTADOS_JUEGO[3]
        estado_tablero["ganador"] = id_jugador
        return {
            "tipo_mensaje": "broadcast",
            "estado": "ok",
            "mensaje": f"¡{jugador['nombre']} ha ganado!",
            "id_ficha": id_ficha,
            "nueva_posicion": nueva_posicion,
            "capturada": capturada,
            "ganador": id_jugador,
            "estado_tablero": estado_tablero
        }
    
    # Si fueron dados dobles, turno adicional
    turno_adicional = (dado1 == dado2)
    
    if not turno_adicional:
        siguiente_turno()
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "mensaje": f"Ficha {id_ficha} movida de {posicion_actual} a {nueva_posicion}",
        "id_ficha": id_ficha,
        "nueva_posicion": nueva_posicion,
        "capturada": capturada,
        "turno_adicional": turno_adicional,
        "estado_tablero": estado_tablero
    }


# =================================================
# LÓGICA DEL TABLERO
# =================================================

def obtener_tablero():
    """
    Retorna representación completa del tablero con todas las fichas.
    """
    tablero = {}
    
    for i in range(TAMAÑO_TABLERO + RECTA_FINAL):
        tablero[i] = []
    
    for indice_jugador, jugador in enumerate(estado_tablero["jugadores"]):
        for indice_ficha, pos in enumerate(jugador["fichas"]):
            if pos >= 0:
                if pos not in tablero:
                    tablero[pos] = []
                tablero[pos].append({
                    "id_jugador": jugador["id"],
                    "color": jugador["color"],
                    "id_ficha": indice_ficha
                })
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "tablero": tablero,
        "casillas_seguras": CASILLAS_SEGURAS,
        "tamaño_tablero": TAMAÑO_TABLERO
    }


def es_casilla_segura(posicion):
    """
    Verifica si una casilla es segura.
    """
    return posicion in CASILLAS_SEGURAS


def detectar_bloqueo(posicion):
    """
    Detecta si hay un bloqueo (2+ fichas del mismo color) en una posición.
    """
    if posicion < 0 or posicion >= TAMAÑO_TABLERO:
        return False
    
    contador_fichas = {}
    for jugador in estado_tablero["jugadores"]:
        for posicion_ficha in jugador["fichas"]:
            if posicion_ficha == posicion:
                if jugador["id"] not in contador_fichas:
                    contador_fichas[jugador["id"]] = 0
                contador_fichas[jugador["id"]] += 1
    
    for cantidad in contador_fichas.values():
        if cantidad >= 2:
            return True
    
    return False


# =================================================
# CAPTURAS Y REGLAS
# =================================================

def verificar_captura(id_jugador, posicion, indice_jugador):
    """
    Verifica si ocurre una captura en la posición.
    Las fichas se capturan si están en casilla no segura.
    """
    if es_casilla_segura(posicion):
        return None
    
    fichas_capturadas = []
    
    for indice_j, jugador in enumerate(estado_tablero["jugadores"]):
        if jugador["id"] == id_jugador:
            continue
        
        for indice_ficha, posicion_ficha in enumerate(jugador["fichas"]):
            if posicion_ficha == posicion:
                jugador["fichas"][indice_ficha] = -1
                fichas_capturadas.append({
                    "id_jugador": jugador["id"],
                    "id_ficha": indice_ficha,
                    "color": jugador["color"]
                })
    
    return fichas_capturadas if fichas_capturadas else None


def enviar_ficha_carcel(id_jugador, id_ficha):
    """
    Devuelve una ficha a cárcel.
    """
    for jugador in estado_tablero["jugadores"]:
        if jugador["id"] == id_jugador:
            if 0 <= id_ficha < MAXIMO_FICHAS:
                jugador["fichas"][id_ficha] = -1
                return {
                    "tipo_mensaje": "broadcast",
                    "estado": "ok",
                    "mensaje": f"Ficha {id_ficha} enviada a cárcel"
                }
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "error",
        "mensaje": "No se pudo enviar la ficha a cárcel"
    }


def puede_salir_carcel(id_jugador, valor_dado):
    """
    Valida si un jugador puede salir de cárcel.
    Requiere: valor >= 5 O dados dobles
    """
    dado1, dado2 = estado_tablero["ultimo_dado"]
    return valor_dado >= 5 or (dado1 == dado2)


# =================================================
# CONDICIÓN DE VICTORIA
# =================================================

def ha_ganado_jugador(id_jugador):
    """
    Verifica si un jugador ha ganado (todas las fichas en casa).
    """
    for jugador in estado_tablero["jugadores"]:
        if jugador["id"] == id_jugador:
            for posicion_ficha in jugador["fichas"]:
                if posicion_ficha < TAMAÑO_TABLERO + RECTA_FINAL:
                    return False
            return True
    
    return False


def verificar_juego_finalizado():
    """
    Verifica si la partida ha terminado.
    """
    return estado_tablero["estado_juego"] == ESTADOS_JUEGO[3]


# =================================================
# ESTADO DEL JUEGO
# =================================================

def obtener_estado_juego():
    """
    Retorna el estado actual de la partida.
    """
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "estado_juego": estado_tablero["estado_juego"],
        "jugador_actual": estado_tablero["jugador_actual"],
        "cantidad_jugadores": len(estado_tablero["jugadores"]),
        "maximo_jugadores": MAXIMO_JUGADORES
    }


def obtener_estado():
    """
    Retorna el estado COMPLETO de la partida.
    """
    info_jugadores = []
    for jugador in estado_tablero["jugadores"]:
        info_jugadores.append({
            "id": jugador["id"],
            "nombre": jugador["nombre"],
            "color": jugador["color"],
            "fichas": jugador["fichas"],
            "finalizado": jugador["finalizado"],
            "puntuacion": jugador["puntuacion"]
        })
    
    representacion_tablero = {}
    for i in range(TAMAÑO_TABLERO + RECTA_FINAL):
        representacion_tablero[i] = []
    
    for jugador in estado_tablero["jugadores"]:
        for indice_ficha, pos in enumerate(jugador["fichas"]):
            if pos >= 0:
                representacion_tablero[pos].append({
                    "id_jugador": jugador["id"],
                    "color": jugador["color"],
                    "id_ficha": indice_ficha
                })
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "jugadores": info_jugadores,
        "tablero": representacion_tablero,
        "estado_juego": estado_tablero["estado_juego"],
        "jugador_actual": estado_tablero["jugador_actual"],
        "ultimo_dado": estado_tablero["ultimo_dado"],
        "ganador": estado_tablero["ganador"],
        "contador_turnos": estado_tablero["contador_turnos"],
        "casillas_seguras": CASILLAS_SEGURAS,
        "tamaño_tablero": TAMAÑO_TABLERO,
        "recta_final": RECTA_FINAL
    }


def inicializar_juego():
    """
    Inicializa una nueva partida.
    """
    global estado_tablero, primer_turno
    
    estado_tablero = {    
        "jugadores": [],
        "jugador_actual": None,
        "ultimo_dado": (0, 0),
        "estado_juego": ESTADOS_JUEGO[0],
        "ganador": None,
        "contador_turnos": 0
    }
    
    primer_turno = {
        "empate": set(),
        "lanzamientos": 0,
        "valor_dado": 0,
        "turno": None
    }
    
    return {
        "tipo_mensaje": "broadcast",
        "estado": "ok",
        "mensaje": "Partida inicializada"
    }


def reiniciar_juego():
    """
    Reinicia la partida.
    """
    return inicializar_juego()