import numpy as np, trimesh, zipfile, os
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from shapely.geometry import Polygon, MultiPolygon, box, Point
from shapely.ops import unary_union
from shapely import affinity

OUT = os.path.dirname(os.path.abspath(__file__))
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'  # Helvetica-metric look-alike
fp = FontProperties(fname=FONT)

IN = 25.4
L, H_TARGET, D = 7 * IN, 2 * IN, 0.75 * IN   # length x face height x thickness (mm)
DEPTH = 1.0                         # inlay depth (mm)
# layout below is drawn at a reference scale, then scaled uniformly to fit L x H_TARGET
MX, MARGIN = 5.0, 2.8               # left margin, top/bottom margin (reference units)
STRIPE = 1.3

from fontTools.ttLib import TTFont
_tt = TTFont(FONT); _cmap = _tt.getBestCmap(); _hmtx = _tt['hmtx']; _upm = _tt['head'].unitsPerEm
TRACK = float(os.environ.get('TRACK', 0.03))   # extra letter spacing, em (keeps black gaps between white letters printable)
def glyph_poly(ch, size):
    tp = TextPath((0, 0), ch, size=size, prop=fp)
    g = None
    for p in tp.to_polygons():
        if len(p) < 3: continue
        r = Polygon(p).buffer(0)
        g = r if g is None else g.symmetric_difference(r)
    return g
def text_poly(s, size):
    x, out = 0.0, []
    for ch in s:
        if ch != ' ':
            g = glyph_poly(ch, size)
            if g is not None: out.append(affinity.translate(g, x, 0))
        x += _hmtx[_cmap[ord(ch)]][0] * size / _upm + TRACK * size
    return unary_union(out)

def place(g, x_left, y_base):
    minx, miny, _, _ = g.bounds
    return affinity.translate(g, x_left - minx, y_base)

# scale: line 2 width = 98 mm
w2 = text_poly("Madison Square Garden", 10).bounds
size = 10 * 98.0 / (w2[2] - w2[0])
cap = text_poly("N", size).bounds[3]
print('font size', size, 'cap', cap)

y_stripe_top = None
# vertical layout, built top-down with H unknown -> use offsets from top, then shift
t = 0.0
stripe_top = t; t -= STRIPE; stripe_bot = t
t -= 2.2; cap1_top = t; base1 = t - cap
pitch = 1.40 * cap
base2 = base1 - pitch
d = 1.30 * cap                      # circle diameter
circ_top = base2 - 1.9 - 0.0        # clear the q descender
circ_bot = circ_top - d
H_ref = -(circ_bot) + MARGIN + MARGIN   # top margin + content + bottom margin
shift = H_ref - MARGIN              # y of the top-of-stripe in face coords
Y = lambda v: v + shift
L_ref = MX + 98.0 + MX              # line 2 with equal left/right margins

white, red, blue = [], [], []
white.append(place(text_poly("34 Street-", size), MX, Y(base1)))
l2 = text_poly("Madison Square Garden", size)
white.append(place(l2, MX, Y(base2)))

gap = 0.12 * d
cy = Y(circ_top) - d / 2
for i, (ch, store) in enumerate([("N", red), ("Y", blue), ("K", red)]):
    cx = MX + d / 2 + i * (d + gap)
    store.append(Point(cx, cy).buffer(d / 2, 128))
for i, ch in enumerate("NYK"):
    cx = MX + d / 2 + i * (d + gap)
    g = text_poly(ch, size * 0.62)  # letter cap ~ 0.8*cap
    b = g.bounds
    g = affinity.translate(g, cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2)
    white.append(g)

# uniform scale to fit the target face, centred vertically
SC = min(L / L_ref, H_TARGET / H_ref)
H = H_TARGET
y_off = (H - H_ref * SC) / 2
sc = lambda g: affinity.translate(affinity.scale(g, SC, SC, origin=(0, 0)), 0, y_off)
white, red, blue = [sc(g) for g in white], [sc(g) for g in red], [sc(g) for g in blue]
white.insert(0, box(0, sc(Point(0, Y(stripe_bot))).y, L, sc(Point(0, Y(stripe_top))).y))
print('scale %.3f  cap height %.2f mm  disc %.2f mm  stripe %.2f mm  text right edge %.1f / %.1f mm'
      % (SC, cap * SC, d * SC, STRIPE * SC, unary_union(white[1:3]).bounds[2], L))

white_u = unary_union(white)
# circle faces minus letters
letters = unary_union(white[3:])
red_u = unary_union(red).difference(white_u)
blue_u = unary_union(blue).difference(white_u)
# make sure letters fully inside circles
assert unary_union(red + blue).contains(letters.buffer(-0.01)), 'letters leak out of circle'
colored = unary_union([white_u, red_u, blue_u])

def extrude(geom, z0, z1):
    polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    ms = []
    for p in polys:
        if p.is_empty or p.area < 1e-4: continue
        m = trimesh.creation.extrude_polygon(p, z1 - z0, engine='earcut')
        m.apply_translation([0, 0, z0]); ms.append(m)
    return trimesh.util.concatenate(ms)

z0 = D - DEPTH
parts = {
    'white': extrude(white_u, z0, D),
    'red':   extrude(red_u, z0, D),
    'blue':  extrude(blue_u, z0, D),
}
blk = trimesh.creation.box(extents=[L, H, D]); blk.apply_translation([L / 2, H / 2, D / 2])
cut = extrude(colored, z0, D + 1.0)
black = trimesh.boolean.difference([blk, cut], engine='manifold')
parts = {'black': black, **parts}

for k, m in parts.items():
    m.merge_vertices()
    print(k, 'watertight', m.is_watertight, 'vol %.1f' % m.volume, 'tris', len(m.faces))
print('sum vol %.1f vs box %.1f' % (sum(m.volume for m in parts.values()), L * H * D))

# --- exports
colors = {'black': '#15171F', 'white': '#FFFFFF', 'red': '#E4412B', 'blue': '#2E8BD0'}
names = {'black': 'Black body', 'white': 'White text+stripe+letters', 'red': 'Red N and K discs', 'blue': 'Blue Y disc'}
for k, m in parts.items():
    m.export(f'{OUT}/knicks_sign_{k}.stl')
trimesh.util.concatenate(list(parts.values())).export(f'{OUT}/knicks_sign_all.stl')

def fmt(v): return '%.5f' % v
objs, items, mats = [], [], []
for i, (k, m) in enumerate(parts.items(), start=1):
    mats.append(f'<base name="{names[k]}" displaycolor="{colors[k]}FF"/>')
    vs = ''.join(f'<vertex x="{fmt(x)}" y="{fmt(y)}" z="{fmt(z)}"/>' for x, y, z in m.vertices)
    ts = ''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    objs.append(f'<object id="{i+1}" name="{names[k]}" type="model" pid="1" pindex="{i-1}"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
    items.append(f'<component objectid="{i+1}"/>')
model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
 '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
 '<metadata name="Title">34 St-Madison Square Garden Knicks subway sign</metadata>'
 f'<resources><basematerials id="1">{"".join(mats)}</basematerials>{"".join(objs)}'
 f'<object id="{len(parts)+2}" name="Knicks 34 St-MSG sign" type="model"><components>{"".join(items)}</components></object></resources>'
 f'<build><item objectid="{len(parts)+2}"/></build></model>')
ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
 '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
 '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
with zipfile.ZipFile(f'{OUT}/knicks_sign.3mf', 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml', ct); z.writestr('_rels/.rels', rels); z.writestr('3D/3dmodel.model', model)

# --- preview
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
def patch(g, c):
    polys = list(g.geoms) if hasattr(g, 'geoms') else [g]
    out = []
    for p in polys:
        v, cd = [], []
        for ring in [p.exterior, *p.interiors]:
            xy = np.array(ring.coords); v += list(xy); cd += [Path.MOVETO] + [Path.LINETO] * (len(xy) - 2) + [Path.CLOSEPOLY]
        out.append(PathPatch(Path(v, cd), fc=c, ec='none'))
    return out
fig, ax = plt.subplots(figsize=(12, 12 * H / L + .2))
ax.add_patch(plt.Rectangle((0, 0), L, H, fc=colors['black']))
for g, c in [(white_u, colors['white']), (red_u, colors['red']), (blue_u, colors['blue'])]:
    for p in patch(g, c): ax.add_patch(p)
ax.set_xlim(-1, L + 1); ax.set_ylim(-1, H + 1); ax.set_aspect('equal'); ax.axis('off')
fig.savefig(f'{OUT}/preview_face.png', dpi=120, bbox_inches='tight')

