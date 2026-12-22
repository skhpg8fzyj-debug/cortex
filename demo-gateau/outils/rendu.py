"""Rendu 3D du gâteau, image par image (Blender/Cycles).
   python rendu.py DOSSIER_SORTIE largeur echantillons images|vitrine
   images = "0-139", "0,40,80"... ; vitrine = les 4 photos produits."""
import bpy, sys, math, os
import numpy as np
from mathutils import Vector
OUT, W, SPP, WHAT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
os.makedirs(OUT, exist_ok=True)
N = 140

def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t

# ---------- scène ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
c = sc.cycles
c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 3; c.transmission_bounces = 4
c.caustics_reflective = c.caustics_refractive = False
sc.render.film_transparent = True
sc.render.resolution_x = W; sc.render.resolution_y = int(W * 1.1)
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'Standard'
sc.render.use_persistent_data = True

w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (1, .95, .9, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .36

def area(loc, target, size, power, col=(1, 1, 1), sy=None):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.size = size; l.color = col
    if sy: l.shape = 'RECTANGLE'; l.size_y = sy
    o = bpy.data.objects.new('l', l); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
area((-3.6, -2.6, 4.6), (0, 0, .6), 2.2, 245, (1, .96, .9))
area((4.2, -1.2, 2.6), (0, 0, .6), 1.0, 70, (1, .93, .88), 3.2)
area((-.6, 4.2, 5.6), (0, 0, .8), 1.7, 170, (1, .9, .8))

# ---------- matières ----------
def mat(name, col, rough=.4, sss=0, coat=0, bump=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Subsurface Weight'].default_value = sss
    p.inputs['Subsurface Radius'].default_value = (1, .35, .2); p.inputs['Subsurface Scale'].default_value = .08
    p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = .04
    return m
def baked(name, stops, scale, strength, pores):
    m = mat(name, (1, 1, 1), .55, .12); t = m.node_tree; n, L = t.nodes, t.links; p = n['Principled BSDF']
    co = n.new('ShaderNodeTexCoord')
    a = n.new('ShaderNodeTexNoise'); a.inputs['Scale'].default_value = scale; a.inputs['Detail'].default_value = 8; a.inputs['Roughness'].default_value = .62
    L.new(co.outputs['Object'], a.inputs['Vector'])
    # plus doré vers le haut et la base, plus clair sur les flancs
    sep = n.new('ShaderNodeSeparateXYZ'); L.new(co.outputs['Object'], sep.inputs[0])
    z = n.new('ShaderNodeValToRGB'); e = z.color_ramp.elements
    e[0].position = 0; e[0].color = (.42,)*3 + (1,); e[1].position = 1; e[1].color = (.40,)*3 + (1,)
    for pos, v in ((.18, .1), (.62, .0), (.86, .16)): k = e.new(pos); k.color = (v,)*3 + (1,)
    L.new(sep.outputs[2], z.inputs[0])
    s = n.new('ShaderNodeMath'); s.operation = 'ADD'; L.new(a.outputs['Fac'], s.inputs[0]); L.new(z.outputs[0], s.inputs[1])
    r = n.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1); e[1].position, e[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]: k = e.new(pos); k.color = (*col, 1)
    L.new(s.outputs[0], r.inputs[0]); L.new(r.outputs[0], p.inputs['Base Color'])
    f = n.new('ShaderNodeTexNoise'); f.inputs['Scale'].default_value = 26; f.inputs['Detail'].default_value = 6; f.inputs['Roughness'].default_value = .7
    v = n.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = pores
    L.new(co.outputs['Object'], f.inputs['Vector']); L.new(co.outputs['Object'], v.inputs['Vector'])
    mx = n.new('ShaderNodeMath'); mx.operation = 'MULTIPLY_ADD'; mx.inputs[1].default_value = .45
    L.new(v.outputs['Distance'], mx.inputs[0]); L.new(f.outputs['Fac'], mx.inputs[2])
    b = n.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength; b.inputs['Distance'].default_value = .03
    L.new(mx.outputs[0], b.inputs['Height']); L.new(b.outputs[0], p.inputs['Normal'])
    return m
M = dict(
    crust=baked('crust', [(.3, (.98, .56, .10)), (.55, (.90, .38, .035)), (.80, (.60, .17, .012)), (1, (.30, .065, .006))], 3.2, .95, 30),
    crumb=baked('crumb', [(.2, (.95, .70, .27)), (.6, (.86, .52, .13)), (1, (.72, .36, .07))], 7, .9, 22),
    rasp=mat('rasp', (.80, .06, .15), .16, .25, .5),
    choc=mat('choc', (.050, .0125, .0045), .16, 0, .12),
    berry=mat('berry', (.62, .012, .035), .24, .35, .35),
    plate=mat('plate', (.86, .80, .74), .18, 0, .6),
)

# ---------- géométrie ----------
M['choc'].node_tree.nodes['Principled BSDF'].inputs['Specular Tint'].default_value = (1, .62, .42, 1)
root = bpy.data.objects.new('root', None); sc.collection.objects.link(root)
objs = []
def mesh(name, v, f, m, parent=root, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if not isinstance(f, list) else f)
    if smooth: me.shade_smooth()
    me.materials.append(m); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if parent: o.parent = parent
    objs.append(o); return o
def clear():
    for o in objs:
        me = o.data; bpy.data.objects.remove(o)
        if me.users == 0: bpy.data.meshes.remove(me)
    objs.clear()
def grid(nu, nv, wrap):
    i = np.arange(nu if wrap else nu - 1)[:, None]; j = np.arange(nv - 1)[None]; k = (i + 1) % nu
    return np.stack([i*nv + j, k*nv + j, k*nv + j + 1, i*nv + j + 1], -1).reshape(-1, 4)
def curve(pts, n):
    """Catmull-Rom ré-échantillonnée à pas constant."""
    P = np.array(pts, float); P = np.vstack([2*P[0]-P[1], P, 2*P[-1]-P[-2]]); o = []
    for i in range(1, len(P) - 2):
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]; a, b, c_, d = P[i-1:i+3]
        o.append(.5*(2*b + (c_-a)*t + (2*a-5*b+4*c_-d)*t**2 + (3*b-a-3*c_+d)*t**3))
    o = np.vstack(o + [P[-2:-1]]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(o, axis=0).T))]
    q = np.linspace(0, s[-1], n); return np.c_[np.interp(q, s, o[:, 0]), np.interp(q, s, o[:, 1])], q
def normals(p):
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    return np.c_[-t[:, 1], t[:, 0]]
def wob(th, z):
    return .010*np.sin(3*th+1) + .007*np.sin(5*th+z*4) + .005*np.sin(9*th-z*7+2)

# du centre du cratère, par-dessus le bord, jusqu'à la base
CAKE, _ = curve([(0,.70),(.22,.71),(.40,.80),(.53,.95),(.66,1.04),(.79,1.03),(.90,.94),(.955,.78),(.99,.5),(1.03,.2),(1.02,.06),(.94,0),(0,0)], 230)
COAT, CS = curve([(0,1.055),(.35,1.05),(.62,1.045),(.77,1.03),(.885,.95),(.945,.8),(.975,.55),(1.01,.28),(1.022,.1)], 260)
CN = normals(COAT); CN *= np.sign(CN[0, 1]) if CN[0, 1] else 1
RIM = float(CS[np.argmin(abs(COAT[:, 0] - .88))])
rng = np.random.default_rng(5)
ND = 17
DX = (np.arange(ND) + rng.uniform(-.24, .24, ND)) * 2*math.pi/ND
DL = rng.uniform(.28, .80, ND); DR = rng.uniform(.042, .066, ND); DD = rng.uniform(0, .35, ND)

def rev(th, P, amp=1):
    r = P[None, :, 0] * (1 + amp*wob(th[:, None], P[None, :, 1]) * np.clip(P[None, :, 0]*1.6, 0, 1)); z = np.repeat(P[None, :, 1], len(th), 0)
    return np.stack([r*np.cos(th)[:, None], r*np.sin(th)[:, None], z], -1)

def coat_field(th, spread, drip):
    """Champ de distance (bandeau + coulures) -> épaisseur arrondie du nappage."""
    s = CS[None]; x = th[:, None]
    f = spread + .03*np.sin(4*x+1)*(spread > .2) + .018*np.sin(7*x) - s
    k = .045
    for i in range(ND):
        g = float(sm(DD[i], 1, drip))
        if g <= 0: continue
        L = RIM + .12 + DL[i]*g; d = (x - DX[i] + math.pi) % (2*math.pi) - math.pi
        px = d * .98; py = np.maximum(s - (L - DR[i]), 0)
        rr = DR[i] * (1 + .28*np.exp(-((s - L + DR[i])/.09)**2))
        e = rr - np.hypot(px, py)
        h = np.clip(.5 + .5*(f - e)/k, 0, 1); f = e*(1-h) + f*h + k*h*(1-h)
    q = np.clip(f/.055, 0, 1)
    return np.where(f > 0, .012 + .048*np.sqrt(1 - (1-q)**2), -.05*np.clip(-f/.02, 0, 1) + .012*np.clip(1+f/.004, 0, 1))
def coat_verts(th, spread, drip, H=None):
    H = coat_field(th, spread, drip) if H is None else H
    a = rev(th, COAT); n = np.stack([CN[None,:,0]*np.cos(th)[:,None], CN[None,:,0]*np.sin(th)[:,None], np.repeat(CN[None,:,1], len(th), 0)], -1)
    return a + n*H[..., None]

def fill_profile(level, peak=0):
    r = np.linspace(0, .72, 60); z = level + .045*(1 - (r/.6)**2) + peak*np.exp(-(r/.075)**2) + peak*.35*np.exp(-(r/.2)**2)
    return np.c_[r, z]

def cap(name, poly, th, m, off, parent):
    e = np.array([math.cos(th), math.sin(th), 0]); n = np.array([-math.sin(th), math.cos(th), 0])
    v = poly[:, :1]*e + poly[:, 1:]*np.array([0, 0, 1]) + n*off
    mesh(name, v, [list(range(len(v)))], m, parent, False)

A0, A1 = math.radians(-66), math.radians(-4)       # la part découpée
def piece(a, b, parent, level, spread, drip, cut, peak, mats):
    full = not cut
    nt = 420 if full else max(60, int(420*(b-a)/(2*math.pi)))
    th = np.linspace(a, b, nt, endpoint=not full)
    mesh('cake', rev(th, CAKE).reshape(-1, 3), grid(nt, len(CAKE), full), mats['crust'], parent)
    if level > .7:
        P = fill_profile(level, peak); mesh('fill', rev(th, P, 0).reshape(-1, 3), grid(nt, len(P), full), mats['rasp'], parent)
    if spread > 0:
        nc = 1000 if full else max(150, int(1000*(b-a)/(2*math.pi)))
        tc = np.linspace(a, b, nc, endpoint=not full)
        mesh('coat', coat_verts(tc, spread, drip).reshape(-1, 3), grid(nc, len(COAT), full), mats['choc'], parent)
    if cut:
        inner = CAKE[4:] - 0
        nrm = normals(CAKE); sgn = -1 if nrm[60, 1] > 0 else 1
        inn = CAKE + sgn*nrm*.035; inn[:, 0] = np.maximum(inn[:, 0], 0)
        t = np.linspace(-math.pi/2, .25, 30)
        core = np.vstack([np.c_[.60*np.cos(t), .56 + .30*np.sin(t)], fill_profile(level)[:49][::-1]])
        core = np.vstack([[0, .26], core])
        for ang, s in ((a, -1), (b, 1)):
            cap('c1', CAKE*np.array([1 + 0*ang, 1]), ang, mats['crust'], 0, parent)
            cap('c2', inn, ang, mats['crumb'], s*.004, parent)
            cap('c3', core, ang, mats['rasp'], s*.009, parent)
            H = coat_field(np.array([ang]), spread, drip)[0]; on = H > 0
            top = COAT + CN*H[:, None]
            cap('c4', np.vstack([(COAT - CN*.02)[on], top[on][::-1]]), ang, mats['choc'], s*.006, parent)

def stream(level, top, bot, r0, m):
    if top - bot < .05: return
    z = np.r_[np.linspace(bot, min(bot+.4, top), 50), np.linspace(min(bot+.4, top), top, 60)[1:]]
    land = max(0, 1 - (bot - level)*6)
    r = r0*(1 + .25*np.clip(z - level, 0, 4)/3) + land*.15*np.exp(-(z-level)/.06) 
    if not land: r = r*np.sqrt(np.clip((z-bot)/.12, 0, 1))*(1 + .5*np.exp(-((z-bot-.1)/.1)**2))
    r = r*np.sqrt(np.clip((top - z)/.3, 0, 1)) if top < 4.4 else r
    th = np.linspace(0, 2*math.pi, 48, endpoint=False)
    cx = .012*np.sin(z*3.1); cy = .010*np.cos(z*2.3)
    v = np.stack([r*np.cos(th)[:, None]+cx, r*np.sin(th)[:, None]+cy, np.repeat(z[None], 48, 0)], -1)
    mesh('stream', v.reshape(-1, 3), grid(48, len(z), True), m)

def uvs(n, m):
    a = np.linspace(0, 2*math.pi, n, endpoint=False); b = np.linspace(0, math.pi, m)
    return np.stack([np.sin(b)*np.cos(a)[:, None], np.sin(b)*np.sin(a)[:, None], np.repeat(np.cos(b)[None], n, 0)], -1).reshape(-1, 3), grid(n, m, True)
SV, SF = uvs(20, 12)
def berry(loc, m, tilt=.22):
    V, F, k = [], [], 0; r2 = np.random.default_rng(2)
    rows = [(.02, 13, .175), (.10, 14, .196), (.18, 13, .190), (.255, 11, .163), (.32, 8, .117), (.365, 4, .058), (.385, 1, 0)]
    for i, (z, n, R) in enumerate(rows):
        for j in range(n):
            a = 2*math.pi*(j + .5*(i % 2))/n + r2.uniform(-.05, .05); s = .053*r2.uniform(.94, 1.1)
            V.append(SV*np.array([s, s, s*1.02]) + [R*math.cos(a), R*math.sin(a), z]); F.append(SF + k); k += len(SV)
    V.append(SV*np.array([.165, .165, .19]) + [0, 0, .17]); F.append(SF + k)
    V = np.vstack(V)*1.12; ct, st = math.cos(tilt), math.sin(tilt)
    V = np.c_[V[:, 0]*ct + V[:, 2]*st, V[:, 1], -V[:, 0]*st + V[:, 2]*ct]
    mesh('berry', V + np.array(loc), np.vstack(F), m)

PZ = .15
def plate(x):
    P, _ = curve([(0, PZ), (1.15, PZ), (1.45, PZ+.01), (1.85, PZ+.07), (2.13, PZ+.13), (2.16, PZ+.11), (1.85, PZ+.02), (1.3, .02), (1.2, 0), (0, .02)], 160)
    th = np.linspace(0, 2*math.pi, 160, endpoint=False)
    v = np.stack([P[:, 0]*np.cos(th)[:, None]+x, P[:, 0]*np.sin(th)[:, None], np.repeat(P[:, 1][None], 160, 0)], -1)
    mesh('plate', v.reshape(-1, 3), grid(160, 160, True), M['plate'], None)

def puddle(g):
    """Coulis qui s'échappe du coeur et s'étale dans l'assiette."""
    if g <= 0: return
    n = 260; X, Y = np.meshgrid(np.linspace(-1.3, 1.7, n), np.linspace(-1.6, .6, n), indexing='ij')
    f = np.full_like(X, -9.); k = .16
    for x, y, R, d in ((.1, -.08, .34, 0), (.42, -.30, .30, .05), (.70, -.62, .36, .2), (.35, -.98, .30, .35), (1.05, -.88, .22, .5), (-.05, -1.20, .15, .6)):
        q = float(sm(d, min(1, d+.55), g)); 
        if q <= 0: continue
        e = R*q - np.hypot(X-x, Y-y) + .012*np.sin(X*9+Y*5); h = np.clip(.5+.5*(f-e)/k, 0, 1); f = e*(1-h)+f*h+k*h*(1-h)
    q = np.clip(f/.11, 0, 1); H = np.where(f > 0, .055*np.sqrt(1-(1-q)**2), -.03)
    rho = np.hypot(X, Y); H = H + (f > 0)*q*.50*float(sm(0, .5, g))*np.exp(-(rho/.42)**2)
    r_ = np.hypot(X, Y); H = H + np.clip(r_-1.45, 0, 1)*.15
    F = grid(n, n, False); F = F[(f.reshape(-1)[F] > -.02).any(1)]
    mesh('puddle', np.stack([X, Y, H + PZ], -1).reshape(-1, 3), F, M['rasp'], None)

ground = None
def floor():
    global ground
    me = bpy.data.meshes.new('g'); me.from_pydata([(-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0)], [], [(0,1,2,3)])
    ground = bpy.data.objects.new('g', me); sc.collection.objects.link(ground); ground.is_shadow_catcher = True
floor()
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 85; cam.data.sensor_width = 36; cam.data.sensor_fit = 'HORIZONTAL'
def camera(el, width, tx, tz, az=0):
    d = width*85/36; e, a = math.radians(el), math.radians(az); t = Vector((tx, 0, tz))
    cam.location = t + Vector((math.sin(a)*math.cos(e)*d, -math.cos(a)*math.cos(e)*d, math.sin(e)*d))
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()

# ---------- scénario ----------
def frame(i):
    clear(); f = float(i)
    # 1. nature : le gâteau tourne et se penche vers nous
    el = lerp(9, 34, sm(0, 22, f)); el = lerp(el, 24, sm(24, 40, f)); el = lerp(el, 19, sm(60, 84, f)); el = lerp(el, 27, sm(100, 124, f))
    width = lerp(3.05, 4.95, sm(98, 116, f)); tx = lerp(0, .14, sm(108, 122, f)); tz = lerp(.72, .60, sm(98, 116, f))
    camera(el, width, tx, tz)
    root.rotation_euler[2] = lerp(-1.5, 0, sm(0, 30, f))
    # 2. coulis
    lv = lerp(.66, 1.0, sm(29, 47, f)); peak = .10*sm(47, 50, f)*(1 - sm(51, 57, f)) + .0
    if 24 <= f < 53:
        bot = max(lv+.03, lerp(4.6, lv, min(1, (f-24)/4))); top = 4.6 if f < 47 else lerp(3.0, lv, (f-47)/5)
        stream(lv+.03, top, bot, .085, M['rasp'])
    # 3. chocolat puis framboise
    spread = 0 if f < 61 else float(lerp(.06, RIM+.17, sm(60, 77, f)**.8)); drip = float(np.clip((f-73)/17, 0, 1))
    if 57 <= f < 81:
        bot = max(1.1, lerp(4.6, 1.1, min(1, (f-57)/4))); top = 4.6 if f < 75 else lerp(3.0, 1.1, (f-75)/5)
        stream(1.1, top, bot, .055, M['choc'])
    if f >= 86:
        t = min(1, (f-86)/7); z = lerp(3.6, 1.095, t*t) + (.10*math.sin(min(1, max(0, (f-93)/4))*math.pi))
        berry((-.17, .06, z), M['berry'])
    # 4. assiette, part découpée, coeur coulant
    hop = float(sm(98, 103, f)); land = float(sm(107, 111, f)); root.location[2] = hop*lerp(.62, PZ, land)
    if f >= 98: plate(lerp(5.2, .0, float(sm(98, 108, f))))
    c_ = float(sm(113, 128, f))
    if f < 113: piece(0, 2*math.pi, root, lv, spread, drip, False, peak, M)
    else:
        piece(A1, A0 + 2*math.pi, root, lv, spread, drip, True, 0, M)
        s = bpy.data.objects.new('slice', None); sc.collection.objects.link(s); s.parent = root
        a = math.radians(-18); s.location = (.86*c_*math.cos(a), .86*c_*math.sin(a), .10*math.sin(c_*math.pi)); s.rotation_euler[2] = -.30*c_
        piece(A0, A1, s, lv, spread, drip, True, 0, M)
        puddle(float(np.clip((f-116)/22, 0, 1)))
def render(name):
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True)

if WHAT == 'vitrine':
    def glaze(col): return {**M, 'choc': mat('gl', col, .15, .15, .6)}
    root.rotation_euler[2] = 0
    for name, sp, dr, ma, b in (('nature', 0, 0, M, 0), ('chocolat', RIM+.17, 1, M, 1), ('pistache', RIM+.17, 1, glaze((.30, .42, .07)), 1), ('citron', RIM+.17, 1, glaze((.90, .58, .03)), 0)):
        clear(); camera(24, 3.0, 0, .62); piece(0, 2*math.pi, root, 1.0 if sp else .5, sp, dr, False, 0, ma)
        if b: berry((-.17, .06, 1.095), M['berry'])
        render(name + '.png')
else:
    L = []
    for p in WHAT.split(','):
        q = p.split('-'); L += range(int(q[0]), int(q[-1])+1)
    for i in L:
        p = os.path.join(OUT, f'{i:03d}.png')
        if os.path.exists(p): continue
        frame(i); render(f'{i:03d}.png')
