"""Ícono de Oráculo Bursátil en 3D (Blender 5.x, Cycles).

Una bola de cristal sobre una base dorada; dentro, velas de bolsa que suben y una línea brillante.

Uso (sin abrir la ventana de Blender):
    blender -b -P app/assets/fuente/icono.py -- <carpeta_salida>

Genera en <carpeta_salida>: icon-only.png (completo), icon-foreground.png (sin fondo, para el ícono
adaptativo de Android) e icon-background.png (solo el degradado).
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

salida = Path(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else ".").resolve()
salida.mkdir(parents=True, exist_ok=True)

# --- Escena limpia -------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
escena.render.engine = "CYCLES"
escena.cycles.device = "CPU"
escena.cycles.samples = 96
escena.cycles.use_denoising = True
escena.cycles.max_bounces = 16
escena.cycles.transmission_bounces = 16
escena.render.resolution_x = escena.render.resolution_y = 1024
escena.render.image_settings.file_format = "PNG"
escena.render.image_settings.color_mode = "RGBA"
escena.view_settings.view_transform = "AgX"
escena.view_settings.look = "AgX - Punchy"

mundo = bpy.data.worlds.new("Mundo")
escena.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.03, 0.06, 0.10, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5


def material(nombre):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def principled(nombre, color, metal=0.0, rugosidad=0.3, emision=None, fuerza=0.0):
    m, n, _ = material(nombre)
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rugosidad
    if emision:
        b.inputs["Emission Color"].default_value = (*emision, 1)
        b.inputs["Emission Strength"].default_value = fuerza
    return m


partes = []


def agregar(obj, mat, suave=True):
    if suave:
        bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    partes.append(obj)
    return obj


# --- Fondo: degradado diagonal índigo → verde azulado (color de la marca) -----------------------
bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, -1.2))
fondo = bpy.context.object
m_fondo, n, l = material("Degradado")
for nodo in list(n):
    n.remove(nodo)
coord = n.new("ShaderNodeTexCoord")
mapeo = n.new("ShaderNodeMapping")
mapeo.inputs["Scale"].default_value = (0.35, 0.35, 1)
mapeo.inputs["Rotation"].default_value = (0, 0, math.radians(-45))
mapeo.inputs["Location"].default_value = (0.5, 0, 0)
grad = n.new("ShaderNodeTexGradient")
rampa = n.new("ShaderNodeValToRGB")
rampa.color_ramp.elements[0].position = 0.3
rampa.color_ramp.elements[0].color = (0.02, 0.02, 0.08, 1)  # índigo noche
rampa.color_ramp.elements[1].position = 1.0
rampa.color_ramp.elements[1].color = (0.0, 0.22, 0.20, 1)  # verde azulado
emision = n.new("ShaderNodeEmission")
out = n.new("ShaderNodeOutputMaterial")
l.new(coord.outputs["Object"], mapeo.inputs["Vector"])
l.new(mapeo.outputs["Vector"], grad.inputs["Vector"])
l.new(grad.outputs["Fac"], rampa.inputs["Fac"])
l.new(rampa.outputs["Color"], emision.inputs["Color"])
l.new(emision.outputs["Emission"], out.inputs["Surface"])
fondo.data.materials.append(m_fondo)

# --- Bola de cristal --------------------------------------------------------------------------
CENTRO = Vector((0, 0.1, 0))
RADIO = 0.5
m_vidrio, n, _ = material("Cristal")
b = n["Principled BSDF"]
b.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1)
b.inputs["Roughness"].default_value = 0.0
b.inputs["IOR"].default_value = 1.04  # bajo: el gráfico de adentro se lee sin deformarse
b.inputs["Transmission Weight"].default_value = 1.0
bpy.ops.mesh.primitive_uv_sphere_add(radius=RADIO, location=CENTRO, segments=96, ring_count=48)
bola = agregar(bpy.context.object, m_vidrio)

# Interior oscuro con un leve brillo verde azulado: da contraste a las velas.
m_interior, n, l = material("Interior")
for nodo in list(n):
    n.remove(nodo)
coord_i = n.new("ShaderNodeTexCoord")
grad_i = n.new("ShaderNodeTexGradient")
grad_i.gradient_type = "SPHERICAL"
rampa_i = n.new("ShaderNodeValToRGB")
rampa_i.color_ramp.elements[0].position = 0.0
rampa_i.color_ramp.elements[0].color = (0.005, 0.01, 0.03, 1)
rampa_i.color_ramp.elements[1].position = 0.9
rampa_i.color_ramp.elements[1].color = (0.02, 0.28, 0.25, 1)
emi_i = n.new("ShaderNodeEmission")
emi_i.inputs["Strength"].default_value = 1.0
out_i = n.new("ShaderNodeOutputMaterial")
mapeo_i = n.new("ShaderNodeMapping")
mapeo_i.inputs["Scale"].default_value = (1 / (RADIO * 0.95),) * 3
l.new(coord_i.outputs["Object"], mapeo_i.inputs["Vector"])
l.new(mapeo_i.outputs["Vector"], grad_i.inputs["Vector"])
l.new(grad_i.outputs["Fac"], rampa_i.inputs["Fac"])
l.new(rampa_i.outputs["Color"], emi_i.inputs["Color"])
l.new(emi_i.outputs["Emission"], out_i.inputs["Surface"])
bpy.ops.mesh.primitive_circle_add(vertices=128, radius=RADIO * 0.95, fill_type="NGON", location=CENTRO - Vector((0, 0, 0.32)))
niebla = agregar(bpy.context.object, m_interior, suave=False)

# --- Velas de bolsa dentro de la bola ----------------------------------------------------------
verde = principled("Vela verde", (0.0, 0.6, 0.2), rugosidad=0.35, emision=(0.0, 0.9, 0.3), fuerza=0.9)
rojo = principled("Vela roja", (0.7, 0.03, 0.05), rugosidad=0.35, emision=(1, 0.05, 0.08), fuerza=0.9)
# (x, abajo, arriba, mecha_abajo, mecha_arriba, color): tendencia al alza con un día rojo.
velas = [
    (-0.24, -0.24, -0.04, -0.3, 0.02, verde),
    (-0.08, -0.14, -0.01, -0.2, 0.05, rojo),
    (0.08, -0.08, 0.14, -0.13, 0.2, verde),
    (0.24, 0.04, 0.3, -0.01, 0.35, verde),
]
ANCHO = 0.11
for x, abajo, arriba, m_abajo, m_arriba, mat in velas:
    alto = arriba - abajo
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, CENTRO.y + (abajo + arriba) / 2, 0))
    cuerpo = bpy.context.object
    cuerpo.scale = (ANCHO, alto, ANCHO * 0.6)
    biselado = cuerpo.modifiers.new("Bisel", "BEVEL")
    biselado.width, biselado.segments = 0.012, 4
    agregar(cuerpo, mat, suave=False)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.008, depth=m_arriba - m_abajo, location=(x, CENTRO.y + (m_abajo + m_arriba) / 2, 0)
    )
    mecha = bpy.context.object
    mecha.rotation_euler = (math.radians(90), 0, 0)
    agregar(mecha, mat)

# Línea de tendencia brillante que cruza las velas y termina en flecha.
m_linea = principled("Tendencia", (0.7, 1, 0.95), emision=(0.6, 1, 0.9), fuerza=2.0)
puntos = [(-0.34, -0.22), (-0.08, -0.03), (0.08, 0.07), (0.27, 0.27)]
curva = bpy.data.curves.new("Linea", "CURVE")
curva.dimensions = "3D"
curva.bevel_depth = 0.014
curva.bevel_resolution = 8
spline = curva.splines.new("POLY")
spline.points.add(len(puntos) - 1)
for p, (x, y) in zip(spline.points, puntos):
    p.co = (x, CENTRO.y + y, 0.07, 1)
linea = bpy.data.objects.new("Linea", curva)
escena.collection.objects.link(linea)
linea.data.materials.append(m_linea)
partes.append(linea)
fin = Vector((puntos[-1][0], CENTRO.y + puntos[-1][1], 0.07))
antes = Vector((puntos[-2][0], CENTRO.y + puntos[-2][1], 0.07))
direccion = (fin - antes).normalized()
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.04, radius2=0, depth=0.09, location=fin + direccion * 0.035)
punta = bpy.context.object
punta.rotation_mode = "QUATERNION"
punta.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(direccion)
agregar(punta, m_linea)

# --- Base dorada -------------------------------------------------------------------------------
oro = principled("Oro", (1.0, 0.72, 0.32), metal=1.0, rugosidad=0.22)
base_y = CENTRO.y - RADIO - 0.04
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.36, depth=0.14, location=(0, base_y - 0.06, 0))
pie = bpy.context.object
pie.rotation_euler = (math.radians(90), 0, 0)
bis = pie.modifiers.new("Bisel", "BEVEL")
bis.width, bis.segments = 0.03, 6
agregar(pie, oro)
bpy.ops.mesh.primitive_torus_add(major_radius=0.27, minor_radius=0.045, location=(0, base_y + 0.03, 0), major_segments=96)
aro = bpy.context.object
aro.rotation_euler = (math.radians(90), 0, 0)
agregar(aro, oro)


# --- Luces de estudio ----------------------------------------------------------------------------
def luz(nombre, energia, ubicacion, tamano, color=(1, 1, 1)):
    datos = bpy.data.lights.new(nombre, "AREA")
    datos.shape = "DISK"
    datos.energy, datos.size, datos.color = energia, tamano, color
    obj = bpy.data.objects.new(nombre, datos)
    obj.location = ubicacion
    escena.collection.objects.link(obj)
    restr = obj.constraints.new("TRACK_TO")
    restr.target = bola
    return obj


luz("Principal", 200, (-1.3, 1.5, 2.2), 0.6)
luz("Relleno", 50, (1.6, -0.8, 1.6), 1.2, (0.75, 0.95, 1.0))
luz("Contra", 160, (0.5, 1.9, -0.6), 0.8, (0.6, 1.0, 0.9))

# --- Cámara ortográfica de frente --------------------------------------------------------------
cam_datos = bpy.data.cameras.new("Camara")
cam_datos.type = "ORTHO"
cam_datos.ortho_scale = 2.0
camara = bpy.data.objects.new("Camara", cam_datos)
camara.location = (0, 0, 3.0)
escena.collection.objects.link(camara)
escena.camera = camara


def renderizar(nombre, ver_fondo, ver_figura, transparente, escala=2.0):
    # escala menor = más cerca. Android recorta en círculo: su capa delantera va con margen (2.0).
    cam_datos.ortho_scale = escala
    fondo.hide_render = not ver_fondo
    for parte in partes:
        parte.hide_render = not ver_figura
    escena.render.film_transparent = transparente
    escena.render.filepath = str(salida / nombre)
    bpy.ops.render.render(write_still=True)


renderizar("icon-only.png", True, True, False, escala=1.72)
renderizar("icon-foreground.png", False, True, True)
renderizar("icon-background.png", True, False, False)
print("ICONO LISTO en", salida)
