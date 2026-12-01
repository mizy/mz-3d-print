"""Encode FreeCAD tessellation in face order for offline CAD edge rendering."""
import array
import base64
import sys


def encode(typecode, values):
    data = array.array(typecode, values)
    if sys.byteorder != 'little':
        data.byteswap()
    return base64.b64encode(data.tobytes()).decode('ascii')


def encode_solid(solid, center, unit, deflection, kind, face_style=None):
    # Mesh the full solid first so neighbouring faces share the same edge sampling.
    solid.tessellate(deflection)
    coords, indices, ranges, colors = [], [], [], []
    for face in solid.Faces:
        tolerance, color = face_style(face) if face_style else (deflection, None)
        points, triangles = face.tessellate(tolerance)
        if not triangles:
            continue
        vertex_offset = len(coords) // 3
        start = len(indices) // 3
        coords.extend(round((x - c) / unit) for p in points
                      for x, c in zip((p.x, p.y, p.z), center))
        indices.extend(i + vertex_offset for triangle in triangles for i in triangle)
        ranges.extend((start, len(indices) // 3 - 1))
        if color is not None:
            colors.extend(color * len(points))
    if not ranges:
        raise ValueError('Empty STEP face tessellation')
    mesh = dict(v=encode('h', coords), i=encode('I', indices), n=len(indices) // 3,
                kind=kind, faces=encode('I', ranges))
    if colors:
        assert len(colors) == len(coords)
        mesh['rgb'] = base64.b64encode(bytes(colors)).decode('ascii')
    return mesh
