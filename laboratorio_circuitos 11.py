"""
Laboratorio remoto virtual de circuitos eléctricos (Entrega 1 - versión consola)
Programación II - Universidad del Quindío


"""

import hashlib
import os
from datetime import datetime
from json import dumps, loads, JSONDecodeError
from random import randint

DIR_DATOS = "data"
ARCH_USUARIOS = os.path.join(DIR_DATOS, "usuarios.txt")
ARCH_ASIGNACIONES = os.path.join(DIR_DATOS, "asignaciones.txt")
DIR_CIRCUITOS = os.path.join(DIR_DATOS, "circuitos")
DIR_REPORTES = os.path.join(DIR_DATOS, "reportes")

# Laboratorios base (se crean como archivos .cir la primera vez)
CIRCUITOS_BASE = {
    "Voltage_Divider": "* Voltage Divider Circuit\nV1 in 0 10V\nR1 in out 9k\nR2 out 0 1k\n.op\n.end\n",
    "Current_Divider": "* Current Divider Circuit\nI1 0 a 10m\nR1 a 0 1k\nR2 a 0 2k\n.op\n.end\n",
    "Mesh_Analysis": "* Mesh Analysis Circuit\nV1 a 0 12V\nR1 a b 1k\nR2 b 0 2k\nV2 c b 6V\nR3 c 0 3k\n.op\n.end\n",
}

PREFIJOS = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3,
            "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
UNIDADES = {"R": "Ω", "V": "V", "I": "A"}


# ----------------------------------------------------------------------
# Persistencia: registros JSON (una línea por diccionario, como en test_files1)
# ----------------------------------------------------------------------
def preparar_directorios():
    for d in (DIR_DATOS, DIR_CIRCUITOS, DIR_REPORTES):
        os.makedirs(d, exist_ok=True)
    crear_circuitos_base()


def crear_circuitos_base():
    """Crea los laboratorios base si aún no existen."""
    for nombre, netlist in CIRCUITOS_BASE.items():
        ruta = os.path.join(DIR_CIRCUITOS, nombre + ".cir")
        if not os.path.exists(ruta):
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(netlist)


def leer_registros(ruta):
    """Lee un archivo de líneas JSON y retorna una lista de diccionarios."""
    registros = []
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            for linea in f:
                if linea.strip():
                    registros.append(loads(linea))
    except FileNotFoundError:
        pass                                  # primera ejecución: no hay datos
    except JSONDecodeError:
        print(f"Aviso: {ruta} tiene líneas dañadas; se ignora el resto.")
    return registros


def escribir_registros(ruta, registros):
    with open(ruta, "w", encoding="utf-8") as f:
        for r in registros:
            f.write(dumps(r, ensure_ascii=False) + "\n")


def agregar_registro(ruta, registro):
    with open(ruta, "a", encoding="utf-8") as f:      # modo 'a': añadir
        f.write(dumps(registro, ensure_ascii=False) + "\n")


# ----------------------------------------------------------------------
# Usuarios: lista de diccionarios {'name', 'role', 'salt', 'hash'}
# ----------------------------------------------------------------------
def hash_clave(clave, sal):
    return hashlib.sha256((sal + clave).encode("utf-8")).hexdigest()


def buscar_usuario(usuarios, name):
    for u in usuarios:
        if u["name"] == name:
            return u
    return None


def agregar_usuario(usuarios, name, clave, role):
    """Agrega un usuario (role: 'professor' o 'student'). False si ya existe."""
    if buscar_usuario(usuarios, name) is not None:
        return False
    sal = os.urandom(8).hex()
    usuario = {"name": name, "role": role, "salt": sal, "hash": hash_clave(clave, sal)}
    usuarios.append(usuario)
    agregar_registro(ARCH_USUARIOS, usuario)
    return True


def cargar_usuarios():
    usuarios = leer_registros(ARCH_USUARIOS)
    if not usuarios:
        agregar_usuario(usuarios, "profesor", "profesor123", "professor")
    return usuarios


def autenticar(usuarios, name, clave):
    u = buscar_usuario(usuarios, name)
    if u is not None and hash_clave(clave, u["salt"]) == u["hash"]:
        return u
    return None


# ----------------------------------------------------------------------
# Asignación de laboratorios (tupla de labs + conjunto por estudiante)
# ----------------------------------------------------------------------
def cargar_asignaciones():
    asignaciones = leer_registros(ARCH_ASIGNACIONES)
    for a in asignaciones:
        a["lab_names"] = set(a["lab_names"])      # JSON guarda listas; volvemos a conjunto
    return asignaciones


def guardar_asignaciones(asignaciones):
    # Un conjunto no es serializable en JSON: se guarda como lista ordenada
    escribir_registros(ARCH_ASIGNACIONES,
                       [{**a, "lab_names": sorted(a["lab_names"])} for a in asignaciones])


def asignar_laboratorios(usuarios, profesor, cantidad=2):
    """Asigna aleatoriamente `cantidad` laboratorios distintos a cada estudiante."""
    labs = tuple(listar_circuitos())              # tupla inmutable de laboratorios
    if len(labs) < cantidad:
        raise ValueError(f"Se necesitan al menos {cantidad} circuitos cargados.")
    asignaciones = []
    for u in usuarios:
        if u["role"] == "student":
            lab = {"student": u["name"], "professor": profesor, "lab_names": set()}
            while len(lab["lab_names"]) < cantidad:       # el conjunto evita repetidos
                lab["lab_names"].add(labs[randint(0, len(labs) - 1)])
            asignaciones.append(lab)
    guardar_asignaciones(asignaciones)
    return asignaciones


def labs_de_estudiante(name):
    for a in cargar_asignaciones():
        if a["student"] == name:
            return sorted(a["lab_names"])
    return []


# ----------------------------------------------------------------------
# Netlist SPICE: lectura y análisis
# ----------------------------------------------------------------------
def parsear_valor(texto):
    """Convierte '9k', '10V', '4.7meg', '100u' en float."""
    t = texto.strip().lower()
    for sufijo in ("v", "a", "ohm", "Ω"):
        if t.endswith(sufijo.lower()) and len(t) > len(sufijo):
            t = t[: -len(sufijo)]
            break
    for pref in sorted(PREFIJOS, key=len, reverse=True):   # 'meg' antes que 'm'
        if t.endswith(pref) and len(t) > len(pref):
            return float(t[: -len(pref)]) * PREFIJOS[pref]
    return float(t)


def parsear_netlist(texto):
    """
    Devuelve (titulo, componentes, nodos, directivas)
      componentes: lista de tuplas (nombre, tipo, nodo_a, nodo_b, valor)
      nodos:       conjunto de nombres de nodo
      directivas:  conjunto de directivas (.op, .end ...)
    Lanza ValueError si la netlist es inválida.
    """
    titulo = ""
    componentes = []
    nodos = set()
    directivas = set()
    nombres_vistos = set()

    for n, linea in enumerate(texto.splitlines(), start=1):
        linea = linea.strip()
        if not linea:
            continue
        if linea.startswith("*"):
            if not titulo:
                titulo = linea.lstrip("* ").strip()
            continue
        if linea.startswith("."):
            directivas.add(linea.lower().split()[0])
            if linea.lower().startswith(".end"):
                break
            continue

        partes = linea.split()
        if len(partes) != 4:
            raise ValueError(f"Línea {n}: formato inválido -> '{linea}'")
        nombre, na, nb, valor = partes
        tipo = nombre[0].upper()
        if tipo not in UNIDADES:
            raise ValueError(f"Línea {n}: componente '{nombre}' no soportado (use R, V o I)")
        if nombre.upper() in nombres_vistos:
            raise ValueError(f"Línea {n}: componente duplicado '{nombre}'")
        try:
            v = parsear_valor(valor)
        except ValueError:
            raise ValueError(f"Línea {n}: valor inválido '{valor}'")
        if tipo == "R" and v <= 0:
            raise ValueError(f"Línea {n}: la resistencia debe ser positiva")

        nombres_vistos.add(nombre.upper())
        componentes.append((nombre.upper(), tipo, na, nb, v))
        nodos.update((na, nb))

    if not componentes:
        raise ValueError("La netlist no contiene componentes.")
    if "0" not in nodos:
        raise ValueError("El circuito necesita un nodo de tierra llamado '0'.")
    return titulo, componentes, nodos, directivas


def resolver_sistema(A, b):
    """Eliminación de Gauss con pivoteo parcial (sin librerías externas)."""
    n = len(b)
    M = [fila[:] + [b[i]] for i, fila in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-15:
            raise ValueError("El circuito no tiene solución única "
                             "(nodo flotante, fuente en cortocircuito o lazo de fuentes).")
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][k] * x[k] for k in range(i + 1, n))) / M[i][i]
    return x


def simular_dc(componentes, nodos):
    """
    Análisis nodal modificado (punto de operación DC).
    Retorna un diccionario con voltajes de nodo, corrientes y potencias.
    """
    nodos_libres = sorted(nodos - {"0"})
    idx = {nodo: i for i, nodo in enumerate(nodos_libres)}      # nodo -> fila
    fuentes_v = [c for c in componentes if c[1] == "V"]
    n = len(nodos_libres)
    m = len(fuentes_v)
    A = [[0.0] * (n + m) for _ in range(n + m)]
    b = [0.0] * (n + m)

    for nombre, tipo, na, nb, val in componentes:
        if tipo == "R":
            g = 1.0 / val
            for x, y in ((na, na), (nb, nb)):
                if x != "0":
                    A[idx[x]][idx[y]] += g
            if na != "0" and nb != "0":
                A[idx[na]][idx[nb]] -= g
                A[idx[nb]][idx[na]] -= g
        elif tipo == "I":          # corriente fluye de na a nb dentro de la fuente
            if na != "0":
                b[idx[na]] -= val
            if nb != "0":
                b[idx[nb]] += val

    for k, (nombre, tipo, na, nb, val) in enumerate(fuentes_v):
        fila = n + k
        if na != "0":
            A[idx[na]][fila] += 1
            A[fila][idx[na]] += 1
        if nb != "0":
            A[idx[nb]][fila] -= 1
            A[fila][idx[nb]] -= 1
        b[fila] = val

    x = resolver_sistema(A, b)

    voltajes = {"0": 0.0}
    for nodo, i in idx.items():
        voltajes[nodo] = x[i]

    corrientes = {}   # corriente que va de na a nb a través del componente
    potencias = {}    # potencia > 0 : disipa / < 0 : entrega
    for nombre, tipo, na, nb, val in componentes:
        vab = voltajes[na] - voltajes[nb]
        if tipo == "R":
            corrientes[nombre] = vab / val
        elif tipo == "I":
            corrientes[nombre] = val
        else:
            k = [f[0] for f in fuentes_v].index(nombre)
            corrientes[nombre] = x[n + k]
        potencias[nombre] = vab * corrientes[nombre]

    return {"voltajes": voltajes, "corrientes": corrientes, "potencias": potencias}


# ----------------------------------------------------------------------
# Formato de salida y visualización
# ----------------------------------------------------------------------
def fmt(valor, unidad):
    """Formato con prefijo de ingeniería: 0.0012 A -> '1.2 mA'."""
    if valor == 0:
        return f"0 {unidad}"
    escalas = [(1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""),
               (1e-3, "m"), (1e-6, "µ"), (1e-9, "n")]
    for factor, pref in escalas:
        if abs(valor) >= factor:
            return f"{valor / factor:.4g} {pref}{unidad}"
    return f"{valor:.3e} {unidad}"


def dibujar_circuito(titulo, componentes, nodos):
    """Visualización en texto: lista de componentes y conectividad por nodo."""
    lineas = [f"Circuito: {titulo or '(sin título)'}", "=" * 50,
              f"{'Comp.':<7}{'Tipo':<12}{'Nodo A':<9}{'Nodo B':<9}Valor", "-" * 50]
    nombres_tipo = {"R": "Resistencia", "V": "Fuente V", "I": "Fuente I"}
    for nombre, tipo, na, nb, val in componentes:
        lineas.append(f"{nombre:<7}{nombres_tipo[tipo]:<12}{na:<9}{nb:<9}{fmt(val, UNIDADES[tipo])}")

    conexiones = {nodo: set() for nodo in nodos}         # diccionario de conjuntos
    for nombre, _, na, nb, _ in componentes:
        conexiones[na].add(nombre)
        conexiones[nb].add(nombre)
    lineas += ["", "Conectividad por nodo:"]
    for nodo in sorted(conexiones):
        etiqueta = "0 (tierra)" if nodo == "0" else nodo
        lineas.append(f"  [{etiqueta}] --- {', '.join(sorted(conexiones[nodo]))}")

    lineas += ["", "Diagrama:"]
    for nombre, tipo, na, nb, val in componentes:
        simbolo = {"R": "-/\\/\\/-", "V": "-|(+)|-", "I": "-(->)--"}[tipo]
        lineas.append(f"  ({na}) {simbolo} ({nb})   {nombre} = {fmt(val, UNIDADES[tipo])}")
    return "\n".join(lineas)


def texto_resultados(resultado, componentes):
    lineas = ["Resultados (.op):", "-" * 50, "Voltajes de nodo:"]
    for nodo in sorted(resultado["voltajes"]):
        lineas.append(f"  V({nodo}) = {fmt(resultado['voltajes'][nodo], 'V')}")
    lineas += ["", "Corriente y potencia por componente:"]
    for nombre, tipo, *_ in componentes:
        i = resultado["corrientes"][nombre]
        p = resultado["potencias"][nombre]
        lineas.append(f"  {nombre:<5} I = {fmt(i, 'A'):<12} P = {fmt(p, 'W')}")
    return "\n".join(lineas)


# ----------------------------------------------------------------------
# Manejo de circuitos en archivos
# ----------------------------------------------------------------------
def listar_circuitos():
    return sorted(f[:-4] for f in os.listdir(DIR_CIRCUITOS) if f.endswith(".cir"))


def leer_circuito(nombre):
    ruta = os.path.join(DIR_CIRCUITOS, nombre + ".cir")
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read()


def guardar_circuito(nombre, texto):
    parsear_netlist(texto)                       # valida antes de guardar
    ruta = os.path.join(DIR_CIRCUITOS, nombre + ".cir")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)


def guardar_reporte(estudiante, circuito, resultado_txt, observaciones):
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = os.path.join(DIR_REPORTES, f"{estudiante}_{circuito}_{marca}.txt")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("REPORTE DE LABORATORIO\n")
        f.write(f"Estudiante : {estudiante}\n")
        f.write(f"Circuito   : {circuito}\n")
        f.write(f"Fecha      : {datetime.now():%Y-%m-%d %H:%M:%S}\n\n")
        f.write(resultado_txt + "\n\n")
        f.write("Observaciones del estudiante:\n" + observaciones + "\n")
    return ruta


# ----------------------------------------------------------------------
# Interfaz de consola
# ----------------------------------------------------------------------
def pedir_texto(mensaje):
    return input(mensaje).strip()


def elegir_circuito(lista=None):
    lista = listar_circuitos() if lista is None else lista
    if not lista:
        print("No hay circuitos disponibles.")
        return None
    for i, nombre in enumerate(lista, start=1):
        print(f"  {i}. {nombre}")
    try:
        return lista[int(pedir_texto("Elija el número del circuito: ")) - 1]
    except (ValueError, IndexError):
        print("Selección inválida.")
        return None


def accion_ver(nombre):
    titulo, comps, nodos, _ = parsear_netlist(leer_circuito(nombre))
    print("\n" + dibujar_circuito(titulo, comps, nodos))


def accion_simular(nombre):
    titulo, comps, nodos, _ = parsear_netlist(leer_circuito(nombre))
    res = simular_dc(comps, nodos)
    txt = texto_resultados(res, comps)
    print("\n" + txt)
    return txt


def accion_cargar_circuito():
    nombre = pedir_texto("Nombre del circuito (sin espacios): ").replace(" ", "_")
    print("Ingrese la netlist SPICE. Termine con una línea que diga .end")
    lineas = []
    while True:
        linea = input()
        lineas.append(linea)
        if linea.strip().lower() == ".end":
            break
    guardar_circuito(nombre, "\n".join(lineas))
    print(f"Circuito '{nombre}' guardado.")


def accion_importar_circuito():
    ruta = pedir_texto("Ruta del archivo .cir a importar: ")
    with open(ruta, "r", encoding="utf-8") as f:
        texto = f.read()
    guardar_circuito(os.path.splitext(os.path.basename(ruta))[0], texto)
    print("Circuito importado.")


def accion_crear_estudiante(usuarios):
    name = pedir_texto("Nombre de usuario del estudiante: ")
    clave = pedir_texto("Contraseña: ")
    if not name or not clave:
        print("Usuario y contraseña son obligatorios.")
    elif agregar_usuario(usuarios, name, clave, "student"):
        print("Estudiante creado.")
    else:
        print("Ese usuario ya existe.")


def accion_asignar(usuarios, profesor):
    for a in asignar_laboratorios(usuarios, profesor):
        print(f"  {a['student']}: {', '.join(sorted(a['lab_names']))}")


def accion_ver_asignaciones():
    asignaciones = cargar_asignaciones()
    if not asignaciones:
        print("Aún no hay asignaciones.")
    for a in asignaciones:
        print(f"  {a['student']} (prof. {a['professor']}): {', '.join(sorted(a['lab_names']))}")


def accion_ver_reportes():
    archivos = sorted(os.listdir(DIR_REPORTES))
    print("\n".join(" - " + a for a in archivos) if archivos else "No hay reportes.")


def accion_enviar_reporte(name, circuito):
    txt = accion_simular(circuito)
    obs = pedir_texto("\nObservaciones para el reporte: ")
    print(f"Reporte enviado y guardado en: {guardar_reporte(name, circuito, txt, obs)}")


def ejecutar(fn, *args):
    """Cada acción se protege para que un error no cierre el programa."""
    try:
        return fn(*args)
    except FileNotFoundError as e:
        print(f"Error: archivo no encontrado ({e.filename}).")
    except ValueError as e:
        print(f"Error: {e}")
    except OSError as e:
        print(f"Error de archivo: {e}")


def menu_profesor(usuarios, name):
    while True:
        print("\n--- MENÚ PROFESOR ---")
        print("1. Cargar circuito (escribir netlist)\n2. Importar circuito .cir")
        print("3. Crear estudiante\n4. Asignar laboratorios aleatoriamente")
        print("5. Ver asignaciones\n6. Ver circuito\n7. Simular circuito")
        print("8. Ver reportes recibidos\n0. Cerrar sesión")
        op = pedir_texto("Opción: ")
        if op == "0":
            return
        elif op == "1":
            ejecutar(accion_cargar_circuito)
        elif op == "2":
            ejecutar(accion_importar_circuito)
        elif op == "3":
            ejecutar(accion_crear_estudiante, usuarios)
        elif op == "4":
            ejecutar(accion_asignar, usuarios, name)
        elif op == "5":
            ejecutar(accion_ver_asignaciones)
        elif op in ("6", "7"):
            circuito = elegir_circuito()
            if circuito:
                ejecutar(accion_ver if op == "6" else accion_simular, circuito)
        elif op == "8":
            ejecutar(accion_ver_reportes)
        else:
            print("Opción inválida.")


def menu_estudiante(name):
    while True:
        print("\n--- MENÚ ESTUDIANTE ---")
        print("1. Ver mis laboratorios asignados\n2. Ver circuito")
        print("3. Simular circuito\n4. Simular y enviar reporte\n0. Cerrar sesión")
        op = pedir_texto("Opción: ")
        if op == "0":
            return
        mis_labs = labs_de_estudiante(name)
        if op == "1":
            print("Mis laboratorios:", ", ".join(mis_labs) or "(ninguno asignado todavía)")
        elif op in ("2", "3", "4"):
            circuito = elegir_circuito(mis_labs)
            if circuito:
                if op == "2":
                    ejecutar(accion_ver, circuito)
                elif op == "3":
                    ejecutar(accion_simular, circuito)
                else:
                    ejecutar(accion_enviar_reporte, name, circuito)
        else:
            print("Opción inválida.")


def main():
    preparar_directorios()
    usuarios = cargar_usuarios()
    print("=== LABORATORIO REMOTO VIRTUAL DE CIRCUITOS ===")
    print("(Usuario inicial: profesor / profesor123)")
    while True:
        name = pedir_texto("\nUsuario (vacío para salir): ")
        if not name:
            break
        usuario = autenticar(usuarios, name, pedir_texto("Contraseña: "))
        if usuario is None:
            print("Credenciales incorrectas.")
            continue
        print(f"Bienvenido, {usuario['name']} ({usuario['role']})")
        if usuario["role"] == "professor":
            menu_profesor(usuarios, usuario["name"])
        else:
            menu_estudiante(usuario["name"])
    print("Hasta pronto.")


if __name__ == "__main__":
    main()
