"""«Лира показывает» (1.0.95): образы, которых не хватало в коллекции Morph. Проверка на типичных вопросах
(«почему / как / что такое…») показала пробелы: тело (лёгкие, кровь, клетка, зуб), микромир (бактерия, молекула),
техника (интернет, Wi-Fi, двигатель, ноутбук), стихии (землетрясение, ураган), космос (Солнечная система, планеты).
Тот же язык деталей, что у модели Morph (ui/assets/holo/morph-core.js): координаты — Y вверх, земля y=0, «лицом» вправо.
    python3 tools/holo/more.py   → data/holo/more.json  (затем python3 tools/holo_lib.py)"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib_helpers import *  # noqa: E402,F403  (A, sph, cloud, box, cyl, cone, tor, disk, plane, tube, loft, lathe, poly, helix, M, rep, both)

ROOT = Path(__file__).resolve().parent.parent.parent


def ring_arc(R, r, arc, rot, **k):
    return part("torus", R=R, r=r, arc=arc, rot=rot, **k)


# ───────── тело ─────────
def lungs():
    P = [tube([[0, 1.55, 0], [0, 1.25, 0], [0, 1.08, 0]], .055, c="#d8e6ff", d=2.6)]          # трахея
    for s in (1, -1):
        P.append(tube([[0, 1.08, 0], [s * .16, .98, 0], [s * .3, .86, 0]], .04, r2=.03, c="#d8e6ff", d=2.6))
        lobe = sph(.42, [s * .42, .66, 0], sc=[.78, 1.32, .62], c="#ff8fa3", d=1.15, m=M("pulse", amp=.05, speed=.8))
        P.append(lobe)
        for k, (dx, dy) in enumerate(((.12, -.22), (.2, .05), (.08, .28), (.24, -.05))):       # бронхи внутри доли
            x0, y0 = s * .3, .86
            P.append(tube([[x0, y0, 0], [x0 + s * dx * .6, y0 + dy * .5 - .08, .03], [x0 + s * dx, y0 + dy - .14, .05]], .018, r2=.006, c="#ffd0da", d=3))
    return P


def blood():
    P = []
    spots = [(-.55, .25, .1, 20), (.1, .5, -.2, 70), (.6, .1, .15, -30), (-.2, -.25, -.1, 40), (.35, -.45, .2, 10), (-.7, -.5, 0, 80)]
    for i, (x, y, z, a) in enumerate(spots):
        P.append(tor(.17, .075, [x, y, z], c="#ff4d5e", d=1.6, rot=[a, a * .5, 0], m=M("bob", amp=.05, speed=.6 + i * .1, phase=i)))
        P.append(disk(.12, [x, y, z], c="#c8233a", d=.8, rot=[a + 90, a * .5, 0]))
    P.append(sph(.2, [.05, -.05, .3], c="#f2f6ff", d=1.4, m=M("pulse", amp=.06, speed=.9)))     # лейкоцит
    P.append(cloud(.17, [.05, -.05, .3], c="#c9d8ff", d=.8))
    return P


def cell():
    P = [sph(.95, [0, 0, 0], c="#7fd8ff", d=.55), cloud(.9, [0, 0, 0], c="#2f8fd8", d=.25, plain=True)]
    P.append(sph(.33, [.12, .06, 0], c="#c58cff", d=1.6, m=M("pulse", amp=.04, speed=.7)))         # ядро
    P.append(sph(.11, [.17, .1, .05], c="#ffffff", d=3))
    for i, (x, y, z, a) in enumerate(((-.45, .35, .2, 30), (-.35, -.4, -.1, -40), (.5, -.35, .25, 70), (-.6, -.05, -.3, 0))):
        P.append(sph(.12, [x, y, z], sc=[2.1, .8, .8], rot=[0, 0, a], c="#ffb066", d=2))          # митохондрии
    for i in range(3):
        r = .48 + i * .08
        P.append(ring_arc(r, .012, 200, [0, 0, 30 + i * 25], c="#9cffc6", d=2.2, pos=[.12, .06, 0]))   # сеть мембран
    return P


def bacteria():
    P = [loft([[-.6, 0, 0], [-.3, 0, 0], [.3, 0, 0], [.6, 0, 0]], [[.12, .12], [.24, .24], [.24, .24], [.12, .12]], c="#8cff9e", d=1.5)]
    P += [sph(.2, [-.55, 0, 0], c="#8cff9e", d=1.2), sph(.2, [.55, 0, 0], c="#8cff9e", d=1.2)]
    P.append(cloud(.14, [0, 0, 0], sc=[2.4, 1, 1], c="#e8ffb0", d=1.2))
    for i, a in enumerate((-35, 0, 35)):
        r = math.radians(a)
        P.append(tube([[-.72, math.sin(r) * .08, 0], [-1.0, math.sin(r) * .35 + .1, .05], [-1.3, math.sin(r) * .5 - .1, 0], [-1.6, math.sin(r) * .7 + .08, 0]],
                      .014, c="#c8ffd0", d=3, m=M("wave", amp=.08, speed=3, axis=[0, 1, 0], pivot=[-.72, 0, 0])))
    return P


def molecule():
    O = [0, .1, 0]
    P = [sph(.34, O, c="#ff5a5a", d=1.6)]
    for s in (1, -1):
        h = [s * .52, -.32, 0]
        P.append(sph(.22, h, c="#eef4ff", d=1.6))
        P.append(tube([O, [s * .26, -.11, 0], h], .045, c="#ffd0d0", d=2.4))
    P.append(cloud(.75, [0, 0, 0], c="#5fb8ff", d=.25, plain=True))
    return P


# ───────── техника ─────────
def internet():
    C = "#5fe6ff"
    P = [sph(.78, [0, 0, 0], c="#2f6fd8", d=.35)]
    for i in range(6):
        P.append(tor(.78, .006, [0, 0, 0], c=C, d=1.6, rot=[90, i * 30, 0]))                    # меридианы
    for y in (-.45, 0, .45):
        R = math.sqrt(max(.01, .78 ** 2 - y ** 2))
        P.append(tor(R, .006, [0, y, 0], c=C, d=1.6))                                             # параллели
    for i, (R, a, sp) in enumerate(((1.05, 20, .5), (1.15, -35, -.35), (.98, 70, .42))):
        P.append(tor(R, .004, [0, 0, 0], c="#c9b8ff", d=1.2, rot=[a, 0, 20]))
        P.append(sph(.05, [R, 0, 0], c="#ffffff", d=5, rot=[a, 0, 20], m=M("spin", speed=sp, axis=[0, 1, 0], pivot=[0, 0, 0])))
    for p in ((.3, .55, .45), (-.5, .2, .5), (.1, -.4, .66), (.6, -.1, .45), (-.2, .62, -.38)):
        P.append(sph(.045, list(p), c="#ffffff", d=5, m=M("pulse", amp=.4, speed=2)))              # узлы сети
    return P


def wifi():
    P = [sph(.09, [0, 0, 0], c="#5fe6ff", d=4, m=M("pulse", amp=.2, speed=1.6))]
    for i, R in enumerate((.35, .65, .95)):
        P.append(ring_arc(R, .045, 90, [-90, 0, 45], c="#5fe6ff", d=2.2, m=M("pulse", amp=.05, speed=1.6, phase=i * .7)))
    return P


def engine():
    M1, A1 = "#b8c4d6", "#ffb066"
    P = [box(1.3, .62, .6, [0, .31, 0], c=M1, d=1.1)]
    for i in range(4):
        x = -.45 + i * .3
        P.append(cyl(.1, .42, [x, .82, 0], c=A1, d=1.8, m=M("bob", amp=.08, speed=4, phase=i * 1.6)))
        P.append(tube([[x, .62, 0], [x, .74, 0]], .025, c="#ffd9a8", d=2))
    P.append(tube([[-.65, .4, .3], [-.85, .35, .3], [-.95, .1, .3]], .05, c="#8fa3c0", d=1.8))          # выхлоп
    P.append(tor(.28, .045, [.85, .35, 0], c="#d0dbec", d=2, rot=[90, 0, 0], m=M("spin", speed=1.4, axis=[0, 0, 1], pivot=[.85, .35, 0])))
    P.append(sph(.08, [.85, .35, 0], c="#ffffff", d=3))
    return P


def laptop():
    C = "#c9d4ff"
    P = [box(1.3, .05, .85, [0, .025, 0], c=C, d=1.3)]
    P.append(box(1.3, .8, .03, [0, .47, -.42], rot=[-14, 0, 0], c=C, d=1.1))
    for i, w in enumerate((.9, .7, .82, .5, .66)):
        P.append(box(w, .028, .01, [-(1 - w) * .4, .74 - i * .11, -.37], rot=[-14, 0, 0], c=["#5fe6ff", "#c9b8ff"][i % 2], d=3))
    P.append(box(.36, .01, .2, [0, .055, .2], c="#8fa3c0", d=1.2))                                  # тачпад
    return P


# ───────── стихии ─────────
def earthquake():
    G = "#c9a77a"
    P = [plane(1.25, 1.4, [-.66, 0, 0], c=G, d=1.1, rot=[0, 0, 5]), plane(1.25, 1.4, [.66, -.08, 0], c=G, d=1.1, rot=[0, 0, -7])]
    zig = [[-.02, .02, -.7], [.08, .02, -.4], [-.06, .02, -.12], [.07, .02, .16], [-.05, .02, .42], [.04, .02, .7]]
    P.append(tube(zig, .035, c="#ff7a3a", d=3.4, m=M("pulse", amp=.3, speed=3)))
    for i, R in enumerate((.35, .7, 1.05)):                                                       # волны толчков
        P.append(tor(R, .008, [0, .02, 0], c="#ffb066", d=1.4, plain=True, m=M("pulse", amp=.12, speed=2.2, phase=i * .9)))
    for x, z, a in ((-.75, .25, 9), (-.4, -.35, 6), (.45, .3, -12), (.8, -.3, -15)):              # домики качаются
        sw = M("swing", amp=4, speed=8, axis=[0, 0, 1], pivot=[x, .04, z])
        P.append(box(.2, .2, .2, [x, .14, z], rot=[0, 0, a], c="#e6ecff", d=1.6, m=sw))
        P.append(cone(.17, .14, [x - a * .004, .31, z], rot=[0, 45, a], c="#ff9a8a", d=1.6, m=sw))
    return P


def hurricane():
    P = [tor(.14, .03, [0, 0, 0], c="#ffffff", d=2.4)]
    for k in range(3):
        a0 = k * 120
        path = []
        for i in range(14):
            t = i / 13
            a = math.radians(a0 + t * 300)
            r = .16 + t * .95
            path.append([round(r * math.cos(a), 3), round(math.sin(t * 3) * .05, 3), round(r * math.sin(a), 3)])
        P.append(tube(path, .09, r2=.03, c="#c9e6ff", d=1.4, m=M("spin", speed=.7, axis=[0, 1, 0], pivot=[0, 0, 0])))
    P.append(cloud(1.05, [0, 0, 0], sc=[1, .18, 1], c="#7fa8d8", d=.35, m=M("spin", speed=.5, axis=[0, 1, 0], pivot=[0, 0, 0])))
    return P


# ───────── космос ─────────
def solar_system():
    P = [sph(.3, [0, 0, 0], c="#ffcf5a", d=2.2, m=M("pulse", amp=.03, speed=.8)), cloud(.42, [0, 0, 0], c="#ff9a3a", d=.6)]
    planets = ((.55, .06, "#c9b8a8", 1.4), (.8, .09, "#f3d28a", 1.0), (1.08, .1, "#4fa8ff", .8), (1.34, .08, "#ff7a5a", .6),
               (1.72, .2, "#d9a066", .35), (2.1, .16, "#f0d9a0", .25))
    for i, (R, r, c, sp) in enumerate(planets):
        P.append(tor(R, .004, [0, 0, 0], c="#8fa3d8", d=.9, plain=True))
        a = i * 1.1
        pos = [round(R * math.cos(a), 3), 0, round(R * math.sin(a), 3)]
        P.append(sph(r, pos, c=c, d=2.4, m=M("spin", speed=sp, axis=[0, 1, 0], pivot=[0, 0, 0])))
        if i == 5:
            P.append(tor(r * 1.9, .01, pos, c="#f7e6b8", d=2, rot=[20, 0, 0], m=M("spin", speed=sp, axis=[0, 1, 0], pivot=[0, 0, 0])))
    return P


def banded(base, bands, spot=None):
    P = [sph(.8, [0, 0, 0], c=base, d=1.4)]
    for y, c in bands:
        R = math.sqrt(max(.01, .8 ** 2 - y ** 2)) * 1.01
        P.append(tor(R, .035, [0, y, 0], c=c, d=1.8))
    if spot:
        P.append(sph(.12, spot, sc=[1.6, .8, .5], c="#ff6a4a", d=2.4))
    return P


def venus():
    return [sph(.78, [0, 0, 0], c="#f3d28a", d=1.3), cloud(.86, [0, 0, 0], c="#ffe6b0", d=.55, m=M("spin", speed=.15, axis=[0, 1, 0], pivot=[0, 0, 0]))]


def mercury():
    P = [sph(.7, [0, 0, 0], c="#b0a8a0", d=1.5)]
    for x, y, z, r in ((.3, .3, .55, .1), (-.2, -.25, .62, .08), (.45, -.2, .45, .06), (-.4, .35, .45, .07)):
        P.append(tor(r, .015, [x, y, z], c="#e8e0d8", d=3, rot=[math.degrees(math.atan2(y, z)) + 90, math.degrees(math.atan2(x, z)), 0]))
    return P


def neptune():
    return [sph(.75, [0, 0, 0], c="#4a7dff", d=1.5), tor(.76, .02, [0, .25, 0], c="#8fc0ff", d=1.6), tor(1.15, .006, [0, 0, 0], c="#8fa3d8", d=1.2, rot=[18, 0, 0])]


A("lungs", "лёгкие", "lungs", "легкие дыхание дышать воздух вдох выдох бронхи трахея", "тело", lungs(), anchor="center", size=1.0)
A("blood", "кровь", "blood", "кровь эритроциты эритроцит кровяные тельца лейкоциты сосуды", "тело", blood(), anchor="center", size=1.0)
A("cell", "клетка", "cell", "клетка живая клетка ядро митохондрии биология организм", "наука", cell(), anchor="center", size=1.0)
A("bacteria", "бактерия", "bacteria", "бактерия микроб бактерии микробы инфекция", "наука", bacteria(), anchor="center", size=.9)
A("molecule", "молекула", "molecule", "молекула вода кислород водород атомы химия h2o", "наука", molecule(), anchor="center", size=.8)
A("internet", "интернет", "internet", "интернет сеть сайт онлайн всемирная паутина связь", "наука", internet(), anchor="center", size=1.0)
A("wifi", "Wi-Fi", "wifi", "вайфай wifi беспроводная сеть роутер сигнал", "наука", wifi(), anchor="center", size=.8)
A("engine", "двигатель", "engine", "двигатель мотор поршни цилиндры механизм", "техника", engine(), anchor="bottom", size=1.0)
A("laptop", "ноутбук", "laptop", "ноутбук лаптоп компьютер работа", "техника", laptop(), anchor="bottom", size=.9)
A("tooth", "зуб", "tooth", "зуб зубы стоматолог кариес эмаль", "тело",
  [sph(.4, [0, .66, 0], sc=[1.15, .78, .95], c="#f2f6ff", d=1.5)] + [sph(.1, [x, .86, z], sc=[1, .7, 1], c="#ffffff", d=2) for x, z in ((-.2, -.14), (.2, -.14), (-.2, .14), (.2, .14))] +
  [loft([[-.18, .5, 0], [-.22, .25, 0], [-.18, .02, 0]], [[.16, .16], [.11, .11], [.04, .04]], c="#e6ecff", d=1.4),
   loft([[.18, .5, 0], [.22, .25, 0], [.18, .02, 0]], [[.16, .16], [.11, .11], [.04, .04]], c="#e6ecff", d=1.4)], anchor="bottom", size=.7)
# землетрясение — нарисовать не удалось красиво (разлом и домики читаются плохо); вернуться, когда будет время
if False: A("earthquake", "землетрясение", "earthquake", "землетрясение толчки сейсмика разлом трещина", "природа", earthquake(), anchor="bottom", size=1.2)
A("hurricane", "ураган", "hurricane", "ураган тайфун циклон шторм вихрь", "природа", hurricane(), anchor="center", size=1.1, rot=[58, 0, 0])
A("solar_system", "Солнечная система", "solar system", "солнечная система планеты орбиты", "космос", solar_system(), anchor="center", size=1.2, rot=[40, 0, 0])
A("jupiter", "Юпитер", "jupiter", "юпитер газовый гигант", "космос",
  banded("#d9a066", [(-.55, "#f0d9b0"), (-.3, "#b8784a"), (-.08, "#f3e0c0"), (.15, "#c08a5a"), (.4, "#f0d9b0"), (.62, "#b8784a")], [.35, -.22, .62]), anchor="center", size=.9)
A("venus", "Венера", "venus", "венера утренняя звезда", "космос", venus(), anchor="center", size=.8)
A("mercury", "Меркурий", "mercury", "меркурий", "космос", mercury(), anchor="center", size=.7)
A("neptune", "Нептун", "neptune", "нептун уран ледяной гигант", "космос", neptune(), anchor="center", size=.8)

if __name__ == "__main__":
    save(str(ROOT / "data/holo/more.json"))
