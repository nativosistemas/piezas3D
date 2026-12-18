#!/usr/bin/env python3
"""Genera la hoja para quien imprime el puntero láser: un solo HTML con los STL adentro.

    scripts/generar_hoja_impresion.py              antes de calibrar el 608 (3 piezas esperan)
    scripts/generar_hoja_impresion.py --calibrado  ya calibrado: sin probeta, se imprime todo
    scripts/generar_hoja_impresion.py --material pla   en PLA (guía, sección 1.1); se combina con lo anterior

Lee la tabla de piezas de docs/puntero_laser_guia.md (sección 1), las capturas de docs/img/ y los
STL de exports/. Escribe exports/puntero_laser_hoja_impresion.html. Necesita ffmpeg (miniaturas).
"""
import argparse
import base64
import html
import io
import os
import re
import subprocess
import sys
import zipfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SALIDA = "exports/puntero_laser_hoja_impresion.html"
PROBETA = "puntero_laser_probeta_ajuste_608"
# Piezas con alojamiento de 608: dependen de ajuste_608
DEPENDEN = {"puntero_laser_adaptador_tripode", "puntero_laser_brazo_horquilla_motor",
            "puntero_laser_brazo_horquilla_cable"}

# Avisos de la sección 1 de la guía que no están en la tabla
AVISOS = {"puntero_laser_brazo_horquilla_motor":
          "Aguja fina de 42 mm: velocidad normal y ventilador sin llegar al máximo en las últimas capas"}

# Ajustes por material (guía, secciones 1 y 1.1)
MATERIALES = {
    "petg": {"material": "PETG (unos 440 g)", "boquilla": "230–245 °C", "cama": "70–85 °C",
             "pie": "En una placa lisa, poner laca o pegamento en barra: el PETG se pega demasiado. "
                    "En la placa PEI texturizada no hace falta."},
    "pla": {"material": "PLA (unos 440 g)", "boquilla": "200–220 °C", "cama": "55–65 °C",
            "pie": "La probeta va del mismo rollo de PLA que las piezas. Las piezas terminadas no "
                   "aguantan el sol ni el interior de un auto: entregarlas apenas salgan."},
}

CSS = """
*{box-sizing:border-box}body{margin:0;background:#fff;color:#16202a;font:16px/1.5 system-ui,"Segoe UI",Roboto,sans-serif}
main,header>div{max-width:940px;margin:auto;padding:0 16px}header{background:#16406b;color:#fff;padding:28px 0}
h1{margin:0 0 6px;font-size:32px;line-height:1.1}header p{margin:0 0 18px}h2{margin:32px 0 4px;font-size:22px}
h2+p{margin:0 0 12px}a.b{display:inline-block;background:#ffd23f;color:#16202a;font-weight:700;padding:12px 20px;border-radius:6px;text-decoration:none}
a.b:focus-visible{outline:3px solid #fff;outline-offset:2px}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px 24px;margin:24px 0 0}
dt{font-size:14px;color:#50606f}dd{margin:0;font-weight:600}
.p{display:grid;grid-template-columns:120px minmax(0,1fr);gap:14px;align-items:center;border-top:1px solid #cfd7de;padding:10px 0;break-inside:avoid}
.p img{width:120px;height:90px;object-fit:cover;display:block}.p b{font-size:17px}.p div div{margin-top:2px}
.p code{font-size:13px;color:#50606f;overflow-wrap:anywhere}.x{background:#ffd23f;padding:1px 8px;border-radius:4px;margin-left:6px;font-weight:700}
footer{margin:28px 0 40px;color:#50606f}
@media print{header{background:none;color:#000;padding:0}a.b{display:none}body{font-size:12px}.p{padding:4px 0}.p img{width:80px;height:60px}.p{grid-template-columns:80px 1fr}.x{border:1px solid}h2{break-after:avoid;margin-top:16px}}
"""


def limpiar(celda):
    return re.sub(r"[*`]", "", celda).strip()


def leer_piezas():
    with open("docs/puntero_laser_guia.md", encoding="utf-8") as f:
        filas = re.findall(r"^\|(.*`puntero_laser_\w+\.stl`.*)\|$", f.read(), re.M)
    piezas = []
    for fila in filas:
        celdas = [limpiar(c) for c in fila.split("|")]
        if len(celdas) != 9:
            continue
        nombre, stl, cant, orient, relleno, perim, soporte, adher, _ = celdas
        if soporte != "No":
            sys.exit(f"{stl}: la hoja dice «sin soportes», pero la guía indica «{soporte}»")
        piezas.append(dict(nombre=nombre, id=stl[:-4], cant=int(cant), orient=orient,
                           relleno=relleno, perim=perim, adher=adher))
    en_disco = {a[:-4] for a in os.listdir("exports") if re.fullmatch(r"puntero_laser_\w+\.stl", a)}
    if en_disco != {p["id"] for p in piezas}:
        sys.exit(f"La tabla de la guía y exports/ no coinciden: {en_disco ^ {p['id'] for p in piezas}}")
    return piezas


def base64_de(datos):
    return base64.b64encode(datos).decode()


def miniatura(id_pieza):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", f"docs/img/{id_pieza}.png", "-vf",
                        "scale=240:-1", "-frames:v", "1", "-f", "mjpeg", "-"],
                       stdin=subprocess.DEVNULL, capture_output=True, check=True)
    return "data:image/jpeg;base64," + base64_de(r.stdout)


def ficha(p):
    e = html.escape
    datos = [f"Relleno {p['relleno']}"]
    if p["perim"] != "—":
        datos.append(f"{p['perim']} perímetros" if p["perim"].isdigit()
                     else p["perim"].replace(";", " perímetros;", 1))
    if p["adher"] != "—":
        datos.append(p["adher"])
    if p["id"] in AVISOS:
        datos.append(AVISOS[p["id"]])
    veces = f'<span class="x">Imprimir {p["cant"]}</span>' if p["cant"] > 1 else ""
    return (f'<div class="p"><img src="{miniatura(p["id"])}" alt=""><div><b>{e(p["nombre"])}</b>{veces}'
            f'<div>Apoyo en la cama: {e(p["orient"][0].lower() + p["orient"][1:])}</div>'
            f'<div>{e(" · ".join(datos))}</div><code>{e(p["id"])}.stl</code></div></div>')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--calibrado", action="store_true", help="ajuste_608 ya calibrado")
    ap.add_argument("--material", choices=sorted(MATERIALES), default="petg", help="filamento (petg por omisión)")
    args = ap.parse_args()
    calibrado = args.calibrado
    m = MATERIALES[args.material]
    os.chdir(RAIZ)
    piezas = leer_piezas()
    libres = [p for p in piezas if p["id"] != PROBETA and p["id"] not in DEPENDEN]
    if calibrado:
        grupos = [("Piezas", "Se pueden imprimir en cualquier orden.", "",
                   [p for p in piezas if p["id"] != PROBETA])]
    else:
        grupos = [
            ("1. Imprimir primero: la probeta", "Entregámela apenas salga: con ella pruebo el rodamiento.",
             "1_primero/", [p for p in piezas if p["id"] == PROBETA]),
            ("2. Se pueden imprimir ya", "No dependen de la probeta.", "2_se_pueden_imprimir_ya/", libres),
            ("3. Esperar mi confirmación",
             "No las imprimas todavía: según la probeta, puede que te mande archivos nuevos.",
             "3_esperar_confirmacion/", [p for p in piezas if p["id"] in DEPENDEN])]

    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
        for _, _, carpeta, lista in grupos:
            for p in lista:
                z.write(f"exports/{p['id']}.stl", f"puntero_laser/{carpeta}{p['id']}.stl")
    total = sum(p["cant"] for g in grupos for p in g[3])
    archivos = sum(len(g[3]) for g in grupos)
    cuerpo = "".join(f"<h2>{t}</h2><p>{s}</p>" + "".join(map(ficha, lista)) for t, s, _, lista in grupos)
    pagina = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Puntero láser: hoja de impresión</title><style>{CSS}</style></head><body>
<header><div><h1>Puntero láser: hoja de impresión</h1>
<p>{archivos} archivos STL, {total} piezas. Ninguna lleva soportes.</p>
<a class="b" download="puntero_laser_stl.zip" href="data:application/zip;base64,{base64_de(memoria.getvalue())}">Descargar los STL (ZIP)</a>
</div></header><main>
<dl><div><dt>Material</dt><dd>{m["material"]}</dd></div>
<div><dt>Boquilla</dt><dd>0,4 mm, a {m["boquilla"]}</dd></div>
<div><dt>Cama</dt><dd>{m["cama"]}</dd></div>
<div><dt>Altura de capa</dt><dd>0,2 mm (polea de altura: 0,16 mm)</dd></div>
<div><dt>Capas superiores e inferiores</dt><dd>5 y 5</dd></div>
<div><dt>Escala</dt><dd>100 %, en milímetros. No escalar</dd></div>
<div><dt>Soportes y alisado (ironing)</dt><dd>No</dd></div>
<div><dt>Color</dt><dd>Cualquiera; el disco de la escala, claro</dd></div></dl>
{cuerpo}
<footer>{m["pie"]}</footer>
</main></body></html>
"""
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(pagina)
    print(f"{SALIDA}: {archivos} STL, {total} piezas, {len(pagina) // 1024} KB")


if __name__ == "__main__":
    main()
