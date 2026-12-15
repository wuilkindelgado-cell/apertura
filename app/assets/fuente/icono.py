"""Ícono de Apertura en 3D (Blender 5.x, Cycles).

Uso (sin abrir la ventana de Blender):
    blender -b -P app/assets/fuente/icono.py -- <carpeta_salida>

Genera en <carpeta_salida>: icon-only.png (completo), icon-foreground.png (solo la línea, fondo
transparente, para el ícono adaptativo de Android) e icon-background.png (solo el degradado).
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
escena.render.resolution_x = escena.render.resolution_y = 1024
escena.render.image_settings.file_format = "PNG"
escena.render.image_settings.color_mode = "RGBA"
escena.view_settings.view_transform = "AgX"
escena.view_settings.look = "AgX - Medium High Contrast"

mundo = bpy.data.worlds.new("Mundo")
escena.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.05, 0.08, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6


def material(nombre):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


# --- Fondo: degradado diagonal azul noche → verde azulado ----------------------------------------
bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, -0.3))
fondo = bpy.context.object
fondo.name = "Fondo"
m_fondo, n, l = material("Degradado")
for nodo in list(n):
    n.remove(nodo)
coord = n.new("ShaderNodeTexCoord")
mapeo = n.new("ShaderNodeMapping")
# Fac = 0.5 + 0.35·(x+y)/√2: 0 en la esquina inferior izquierda, 1 en la superior derecha.
mapeo.inputs["Scale"].default_value = (0.35, 0.35, 1)
mapeo.inputs["Rotation"].default_value = (0, 0, math.radians(-45))
mapeo.inputs["Location"].default_value = (0.5, 0, 0)
grad = n.new("ShaderNodeTexGradient")
rampa = n.new("ShaderNodeValToRGB")
rampa.color_ramp.elements[0].position = 0.35
rampa.color_ramp.elements[0].color = (0.012, 0.035, 0.09, 1)  # azul noche
rampa.color_ramp.elements[1].position = 1.0
rampa.color_ramp.elements[1].color = (0.0, 0.20, 0.19, 1)  # verde azulado
emision = n.new("ShaderNodeEmission")
emision.inputs["Strength"].default_value = 1.0
out = n.new("ShaderNodeOutputMaterial")
l.new(coord.outputs["Object"], mapeo.inputs["Vector"])
l.new(mapeo.outputs["Vector"], grad.inputs["Vector"])
l.new(grad.outputs["Fac"], rampa.inputs["Fac"])
l.new(rampa.outputs["Color"], emision.inputs["Color"])
l.new(emision.outputs["Emission"], out.inputs["Surface"])
fondo.data.materials.append(m_fondo)

# --- Línea de mercado: tubo con uniones redondas + punta de flecha -------------------------------
puntos = [(-0.54, -0.38), (-0.15, 0.13), (0.07, -0.07), (0.43, 0.32)]
grosor = 0.078

m_linea, n, l = material("Menta brillante")
bsdf = n["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.02, 0.85, 0.45, 1)
bsdf.inputs["Metallic"].default_value = 0.1
bsdf.inputs["Roughness"].default_value = 0.18
bsdf.inputs["Coat Weight"].default_value = 1.0
bsdf.inputs["Coat Roughness"].default_value = 0.05
bsdf.inputs["Emission Color"].default_value = (0.35, 1.0, 0.75, 1)
bsdf.inputs["Emission Strength"].default_value = 0.12

curva = bpy.data.curves.new("Linea", "CURVE")
curva.dimensions = "3D"
curva.bevel_depth = grosor
curva.bevel_resolution = 12
spline = curva.splines.new("POLY")
spline.points.add(len(puntos) - 1)
for p, (x, y) in zip(spline.points, puntos):
    p.co = (x, y, 0, 1)
linea = bpy.data.objects.new("Linea", curva)
escena.collection.objects.link(linea)
linea.data.materials.append(m_linea)

partes = [linea]
for x, y in puntos[:-1]:  # uniones redondas (la curva POLY deja esquinas en inglete)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=grosor, location=(x, y, 0), segments=48, ring_count=24)
    esfera = bpy.context.object
    bpy.ops.object.shade_smooth()
    esfera.data.materials.append(m_linea)
    partes.append(esfera)

# Punta de flecha: cono alineado con el último tramo
fin, antes = Vector((*puntos[-1], 0)), Vector((*puntos[-2], 0))
direccion = (fin - antes).normalized()
largo_punta = 0.24
bpy.ops.mesh.primitive_cone_add(
    vertices=64, radius1=grosor * 2.6, radius2=0, depth=largo_punta,
    location=fin + direccion * (largo_punta / 2 - 0.02),
)
punta = bpy.context.object
punta.rotation_mode = "QUATERNION"
punta.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(direccion)
bpy.ops.object.shade_smooth()
punta.data.materials.append(m_linea)
partes.append(punta)

# --- Luces de estudio ----------------------------------------------------------------------------
def luz(nombre, energia, ubicacion, tamano, color=(1, 1, 1)):
    datos = bpy.data.lights.new(nombre, "AREA")
    datos.energy, datos.size, datos.color = energia, tamano, color
    obj = bpy.data.objects.new(nombre, datos)
    obj.location = ubicacion
    escena.collection.objects.link(obj)
    restr = obj.constraints.new("TRACK_TO")
    restr.target = linea
    return obj


luz("Principal", 220, (-1.2, 1.4, 2.2), 1.6)
luz("Relleno", 60, (1.6, -0.6, 1.4), 2.0, (0.75, 0.95, 1.0))
luz("Contra", 140, (0.4, 1.8, -0.4), 0.8, (0.6, 1.0, 0.85))

# --- Cámara ortográfica de frente (el volumen lo dan las luces) ---------------------------
cam_datos = bpy.data.cameras.new("Camara")
cam_datos.type = "ORTHO"
cam_datos.ortho_scale = 2.0
camara = bpy.data.objects.new("Camara", cam_datos)
camara.location = (0, 0, 3.0)
escena.collection.objects.link(camara)
escena.camera = camara


def renderizar(nombre, ver_fondo, ver_linea, transparente):
    fondo.hide_render = not ver_fondo
    for parte in partes:
        parte.hide_render = not ver_linea
    escena.render.film_transparent = transparente
    escena.render.filepath = str(salida / nombre)
    bpy.ops.render.render(write_still=True)


renderizar("icon-only.png", True, True, False)
renderizar("icon-foreground.png", False, True, True)
renderizar("icon-background.png", True, False, False)
print("ICONO LISTO en", salida)
