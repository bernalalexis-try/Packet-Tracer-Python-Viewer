import argparse
import contextlib
import io
import os
import re
import sys

from viewers import (
    accessPointViewer,
    bridgeViewer,
    cableModemViewer,
    cloudViewer,
    dslModemViewer,
    firewallViewer,
    homeWirelessRouterViewer,
    hubViewer,
    iotViewer,
    ipPhoneViewer,
    pcViewer,
    powerDistributionDeviceViewer,
    printerViewer,
    repeaterViewer,
    routerViewer,
    serverViewer,
    smartphoneTabletViewer,
    switchViewer,
    tvViewer,
)
from viewers.comun import encontrar_xml


def cargar_categorias(ruta_xml):
    """Parsea el XML y devuelve (titulo, prompt, dispositivos, menu, todo) por categoría."""
    leases = pcViewer.parsear_leases_dhcp(ruta_xml)

    def con_leases(funcion):
        return lambda nombre, datos: funcion(nombre, datos, leases)

    categorias = [
        ("Routers", "Router", routerViewer.parsear_routers, routerViewer.menu_router, routerViewer.mostrar_todo),
        ("Switches", "Switch", switchViewer.parsear_switches, switchViewer.menu_switch, switchViewer.mostrar_todo),
        (
            "PCs / Laptops", "PC/Laptop", pcViewer.parsear_hosts,
            con_leases(pcViewer.menu_host), con_leases(pcViewer.mostrar_todo),
        ),
        ("Servers", "Server", serverViewer.parsear_servers, serverViewer.menu_server, serverViewer.mostrar_todo),
        (
            "Access Points", "Access Point", accessPointViewer.parsear_access_points,
            accessPointViewer.menu_ap, accessPointViewer.mostrar_todo,
        ),
        ("Hubs", "Hub", hubViewer.parsear_dispositivos, hubViewer.menu_dispositivo, hubViewer.mostrar_todo),
        ("Bridges", "Bridge", bridgeViewer.parsear_dispositivos, bridgeViewer.menu_dispositivo, bridgeViewer.mostrar_todo),
        (
            "Firewalls", "Firewall", firewallViewer.parsear_dispositivos,
            firewallViewer.menu_dispositivo, firewallViewer.mostrar_todo,
        ),
        ("Clouds", "Cloud", cloudViewer.parsear_dispositivos, cloudViewer.menu_dispositivo, cloudViewer.mostrar_todo),
        (
            "DSL Modems", "DSL Modem", dslModemViewer.parsear_dispositivos,
            dslModemViewer.menu_dispositivo, dslModemViewer.mostrar_todo,
        ),
        (
            "Power Distribution Devices", "Power Distribution Device",
            powerDistributionDeviceViewer.parsear_dispositivos,
            powerDistributionDeviceViewer.menu_dispositivo, powerDistributionDeviceViewer.mostrar_todo,
        ),
        (
            "Cable Modems", "Cable Modem", cableModemViewer.parsear_dispositivos,
            cableModemViewer.menu_dispositivo, cableModemViewer.mostrar_todo,
        ),
        (
            "Home Wireless Routers", "Home Wireless Router", homeWirelessRouterViewer.parsear_dispositivos,
            homeWirelessRouterViewer.menu_dispositivo, homeWirelessRouterViewer.mostrar_todo,
        ),
        (
            "Repeaters", "Repeater", repeaterViewer.parsear_dispositivos,
            repeaterViewer.menu_dispositivo, repeaterViewer.mostrar_todo,
        ),
        (
            "Printers", "Printer", printerViewer.parsear_dispositivos,
            printerViewer.menu_dispositivo, printerViewer.mostrar_todo,
        ),
        (
            "IP Phones", "IP Phone", ipPhoneViewer.parsear_dispositivos,
            ipPhoneViewer.menu_dispositivo, ipPhoneViewer.mostrar_todo,
        ),
        ("TVs", "TV", tvViewer.parsear_dispositivos, tvViewer.menu_dispositivo, tvViewer.mostrar_todo),
        (
            "Smartphones / Tablets", "Smartphone/Tablet", smartphoneTabletViewer.parsear_hosts,
            con_leases(smartphoneTabletViewer.menu_host), con_leases(smartphoneTabletViewer.mostrar_todo),
        ),
        (
            "Dispositivos IoT", "Dispositivo IoT", iotViewer.parsear_dispositivos,
            iotViewer.menu_dispositivo, iotViewer.mostrar_todo,
        ),
    ]

    return [
        (titulo, prompt, parsear(ruta_xml), menu, todo)
        for titulo, prompt, parsear, menu, todo in categorias
    ]


def buscar_dispositivos(nombres, entrada):
    """Devuelve los nombres que coinciden con lo escrito, sin importar mayúsculas.

    Si alguno coincide exacto, se devuelve solo ese. Si no, todos los que
    contienen el texto (por ejemplo "r1" encuentra "R1" y "Router-R1").
    """
    buscado = entrada.lower()
    exacto = [n for n in nombres if n.lower() == buscado]
    if exacto:
        return exacto[:1]
    return [n for n in nombres if buscado in n.lower()]


def flujo_dispositivo(nombre_categoria, dispositivos, prompt, menu_func):
    if not dispositivos:
        print(f"No se encontraron {nombre_categoria} en el archivo XML.\n")
        return

    nombres = list(dispositivos.keys())

    while True:
        print(f"\n{nombre_categoria} disponibles:")
        for i, nombre in enumerate(nombres, start=1):
            print(f"{i}. {nombre}")
        print("0. Volver\n")

        entrada = input(prompt).strip()

        if entrada == "0" or entrada.lower() in ("volver", "salir"):
            return

        if entrada.isdigit():
            indice = int(entrada) - 1
            if 0 <= indice < len(nombres):
                menu_func(nombres[indice], dispositivos[nombres[indice]])
                continue
            print(f"No hay ninguna opción con el número '{entrada}'.\n")
            continue

        if not entrada:
            continue

        coincidencias = buscar_dispositivos(nombres, entrada)
        if not coincidencias:
            print(f"No se encontró '{entrada}'.\n")
            continue
        if len(coincidencias) > 1:
            print(f"Hay varios que coinciden con '{entrada}': {', '.join(coincidencias)}")
            print("Escribí el nombre completo o su número.\n")
            continue

        menu_func(coincidencias[0], dispositivos[coincidencias[0]])


def texto_de(mostrar_todo, nombre, datos):
    """Lo que imprime la sección "Todo" de un dispositivo, como texto."""
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        mostrar_todo(nombre, datos)
    return salida.getvalue()


def generar_reporte(categorias):
    """Devuelve en un solo texto la sección "Todo" de cada dispositivo."""
    partes = []
    for titulo, _, dispositivos, _, mostrar_todo in categorias:
        if not dispositivos:
            continue
        partes.append(f"\n{'#' * 60}\n# {titulo.upper()} ({len(dispositivos)})\n{'#' * 60}\n")
        for nombre, datos in dispositivos.items():
            partes.append(f"\n----- {nombre} -----\n")
            partes.append(texto_de(mostrar_todo, nombre, datos))
    return "".join(partes).lstrip("\n")


def buscar_en_todo(categorias, buscado):
    """Busca un texto (una IP, una VLAN, un nombre...) en todos los dispositivos.

    Devuelve (categoría, dispositivo, línea) por cada línea que lo contiene,
    sin importar mayúsculas. El nombre del dispositivo también cuenta.
    """
    buscado = buscado.strip().lower()
    if not buscado:
        return []
    if re.fullmatch(r"[\d.]+", buscado):
        # Una IP o un número se busca entero: "192.168.1.1" no encuentra "192.168.1.10".
        patron = re.compile(rf"(?<![\d.]){re.escape(buscado)}(?!\.?\d)")
        coincide = lambda texto: patron.search(texto) is not None
    else:
        coincide = lambda texto: buscado in texto.lower()
    resultados = []
    for titulo, _, dispositivos, _, mostrar_todo in categorias:
        for nombre, datos in dispositivos.items():
            lineas = [l.strip() for l in texto_de(mostrar_todo, nombre, datos).splitlines()]
            encontradas = [l for l in lineas if coincide(l)]
            if not encontradas and coincide(nombre):
                encontradas = ["(coincide el nombre)"]
            resultados.extend((titulo, nombre, l) for l in encontradas)
    return resultados


def mostrar_busqueda(categorias, buscado):
    resultados = buscar_en_todo(categorias, buscado)
    if not resultados:
        print(f"No aparece '{buscado}' en ningún dispositivo.\n")
        return
    print(f"\n'{buscado}' aparece en:")
    anterior = None
    for titulo, nombre, linea in resultados:
        if (titulo, nombre) != anterior:
            print(f"\n  {nombre} ({titulo})")
            anterior = (titulo, nombre)
        print(f"    {linea}")
    print()


def exportar(categorias, ruta_salida):
    with open(ruta_salida, "w", encoding="utf-8") as f:
        f.write(generar_reporte(categorias))
    print(f"Reporte guardado en '{ruta_salida}'.")


def main():
    parser = argparse.ArgumentParser(description="Muestra los dispositivos de un .xml de Packet Tracer.")
    parser.add_argument("xml", nargs="?", help="archivo .xml descifrado con Unpacket")
    parser.add_argument("--exportar", metavar="ARCHIVO", help="guarda todo en un .txt y sale")
    parser.add_argument("--buscar", metavar="TEXTO", help="busca una IP, VLAN o nombre en todos los dispositivos y sale")
    args = parser.parse_args()

    ruta_xml = encontrar_xml(args.xml)
    categorias = cargar_categorias(ruta_xml)

    if args.exportar:
        exportar(categorias, args.exportar)
        return
    if args.buscar:
        mostrar_busqueda(categorias, args.buscar)
        return

    opcion_buscar = str(len(categorias) + 1)
    opcion_exportar = str(len(categorias) + 2)

    while True:
        print()
        for i, (titulo, _, dispositivos, _, _) in enumerate(categorias, start=1):
            print(f"{i}. {titulo} ({len(dispositivos)})")
        print(f"{opcion_buscar}. Buscar una IP, VLAN o nombre en todo")
        print(f"{opcion_exportar}. Exportar todo a un .txt")
        print("0. Salir\n")

        opcion = input("Selecciona una opción: ").strip()

        if opcion == "0":
            sys.exit(0)
        elif opcion == opcion_buscar:
            buscado = input("¿Qué buscás? (ej. 192.168.1.1): ").strip()
            if buscado:
                mostrar_busqueda(categorias, buscado)
        elif opcion == opcion_exportar:
            ruta_salida = input("Nombre del archivo (Enter = reporte.txt): ").strip() or "reporte.txt"
            if os.path.exists(ruta_salida):
                respuesta = input(f"'{ruta_salida}' ya existe. ¿Reemplazarlo? (s/N): ").strip().lower()
                if respuesta not in ("s", "si", "sí"):
                    print("No se guardó nada.\n")
                    continue
            exportar(categorias, ruta_salida)
        elif opcion.isdigit() and 1 <= int(opcion) <= len(categorias):
            titulo, prompt, dispositivos, menu, _ = categorias[int(opcion) - 1]
            flujo_dispositivo(titulo, dispositivos, f"{prompt}: ", menu)
        else:
            print("Opción inválida.\n")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C o Ctrl+Z/Ctrl+D: se sale sin mostrar el error de Python.
        print("\nHasta luego.")
        sys.exit(0)
