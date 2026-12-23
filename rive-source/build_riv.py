"""Build character.riv from the layers cut out of the supplied picture.

Writes Rive's open runtime format (https://github.com/rive-app/rive-runtime) directly.
Usage: python build_riv.py web/assets.js web/character.riv
"""

import base64
import json
import math
import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

# ---- file format -----------------------------------------------------------

# type name: (type key, {property: (key, kind)}), copied from include/rive/generated
COMPONENT = {"name": (4, "s"), "parentId": (5, "u")}
TRANSFORM = COMPONENT | {
    "opacity": (18, "f"), "rotation": (15, "f"), "scaleX": (16, "f"), "scaleY": (17, "f"),
}
NODE = TRANSFORM | {"x": (13, "f"), "y": (14, "f")}
BONE = TRANSFORM | {"length": (89, "f"), "x": (90, "f"), "y": (91, "f")}
MATRIX = ("xx", "yx", "xy", "yy", "tx", "ty")
VERTEX = COMPONENT | {"x": (24, "f"), "y": (25, "f")}
TYPES = {
    "Backboard": (23, {}),
    "ImageAsset": (105, {"name": (203, "s"), "assetId": (204, "u"), "height": (207, "f"), "width": (208, "f")}),
    "FileAssetContents": (106, {"bytes": (212, "b")}),
    "Artboard": (1, {"name": (4, "s"), "width": (7, "f"), "height": (8, "f"), "clip": (196, "o"), "defaultStateMachineId": (236, "u")}),
    "Node": (2, NODE),
    "RootBone": (41, BONE),
    "Image": (100, NODE | {"assetId": (206, "u")}),
    "Mesh": (109, COMPONENT | {"triangleIndexBytes": (223, "b")}),
    "MeshVertex": (108, VERTEX | {"u": (215, "f"), "v": (216, "f")}),
    "Weight": (45, COMPONENT | {"values": (102, "u"), "indices": (103, "u")}),
    "Skin": (43, COMPONENT | {n: (104 + i, "f") for i, n in enumerate(MATRIX)}),
    "Tendon": (44, COMPONENT | {"boneId": (95, "u")} | {n: (96 + i, "f") for i, n in enumerate(MATRIX)}),
    "Shape": (3, NODE),
    "PointsPath": (16, NODE | {"isClosed": (32, "o")}),
    "CubicDetachedVertex": (6, VERTEX | {"inRotation": (84, "f"), "inDistance": (85, "f"), "outRotation": (86, "f"), "outDistance": (87, "f")}),
    "Ellipse": (4, NODE | {"width": (20, "f"), "height": (21, "f")}),
    "Fill": (20, COMPONENT),
    "SolidColor": (18, COMPONENT | {"colorValue": (37, "c")}),
    "ClippingShape": (42, COMPONENT | {"sourceId": (92, "u")}),
    "CubicEaseInterpolator": (28, {"x1": (63, "f"), "y1": (64, "f"), "x2": (65, "f"), "y2": (66, "f")}),
    "LinearAnimation": (31, {"name": (55, "s"), "fps": (56, "u"), "duration": (57, "u"), "loopValue": (59, "u")}),
    "KeyedObject": (25, {"objectId": (51, "u")}),
    "KeyedProperty": (26, {"propertyKey": (53, "u")}),
    "KeyFrameDouble": (30, {"frame": (67, "u"), "interpolationType": (68, "u"), "interpolatorId": (69, "u"), "value": (70, "f")}),
    "StateMachine": (53, {"name": (55, "s")}),
    "StateMachineNumber": (56, {"name": (138, "s"), "value": (140, "f")}),
    "StateMachineTrigger": (58, {"name": (138, "s")}),
    "StateMachineLayer": (57, {"name": (138, "s")}),
    "AnimationState": (61, {"animationId": (149, "u")}),
    "AnyState": (62, {}),
    "EntryState": (63, {}),
    "ExitState": (64, {}),
    "StateTransition": (65, {"stateToId": (151, "u"), "flags": (152, "u"), "duration": (158, "u"), "exitTime": (160, "u")}),
    "TransitionTriggerCondition": (68, {"inputId": (155, "u")}),
    "TransitionNumberCondition": (70, {"inputId": (155, "u"), "opValue": (156, "u"), "value": (157, "f")}),
}
LOOP, LINEAR, CUBIC, EXIT_AT_PERCENT = 1, 1, 2, 4 | 8


def varint(n):
    out = bytearray()
    while True:
        out.append(n & 127 | (128 if n > 127 else 0))
        n >>= 7
        if not n:
            return bytes(out)


ENCODE = {
    "u": varint,
    "f": lambda v: struct.pack("<f", v),
    "c": lambda v: struct.pack("<I", v),
    "o": lambda v: bytes([v]),
    "b": lambda v: varint(len(v)) + v,
    "s": lambda v: varint(len(v.encode())) + v.encode(),
}


class Riv:
    def __init__(self):
        self.data = bytearray(b"RIVE" + varint(7) + varint(0) + varint(0) + varint(0))
        self.count = 0  # ids of objects inside the artboard

    def add(self, kind, **props):
        key, known = TYPES[kind]
        self.data += varint(key)
        for name, value in props.items():
            number, code = known[name]
            self.data += varint(number) + ENCODE[code](value)
        self.data += b"\0"

    def part(self, kind, **props):
        self.add(kind, **props)
        self.count += 1
        return self.count - 1


# ---- the character ---------------------------------------------------------

LEFT, TOP, WIDTH, HEIGHT = 258, 150, 1536, 1618  # area of the 2048 px picture that is shown
FEET, CHEST, NECK = (1010, 1740), (1010, 1180), (1045, 700)
SHOULDER, ELBOW, WRIST = (1310, 850), (1376, 926), (1445, 1012)  # of the arm on the right side of the picture
MIDDLE = 1026  # the lowered left arm is a mirror picture of the other arm
LOW_SHOULDER, LOW_ELBOW, LOW_WRIST = ((2 * MIDDLE - x, y) for x, y in (SHOULDER, ELBOW, WRIST))
GRID = 30


def ease(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def weights(x, y):
    """How strongly each bone pulls on a point of the body, in the order of `bones` in build().
    The body picture has only the right arm. The left arm is its own picture."""
    head = (1 - ease(610, 800, y)) * ease(740, 880, x)
    # The edge between the arm and the body: along the chest, then between the hand and the hip.
    low = ease(960, 1110, y)
    edge = (1330 - (y - 900) * 0.25) * (1 - low) + (1294 + max(0, y - 1100) * 0.22) * low
    arm = ease(edge, edge + 190 - 145 * low, x) * (1 - ease(1300, 1400, y))
    total = max(1, arm + head)
    arm, head = arm / total, head / total
    along = lambda joint, reach: ease(-reach, reach, (x - joint[0]) * 0.62 + (y - joint[1]) * 0.78)
    below_elbow, hand = along(ELBOW, 80), along(WRIST, 60)
    rest, upper = 1 - arm - head, 1 - ease(1000, 1380, y)
    return rest * (1 - upper), rest * upper, head, arm * (1 - below_elbow), arm * below_elbow * (1 - hand), arm * hand, 0, 0, 0


def weights_low_arm(x, y):
    """The same for the picture of the left arm."""
    base, chest, head, *arm, _, _, _ = weights(2 * MIDDLE - x, y)
    return base, chest + head, 0, 0, 0, 0, *arm


def picture(uri):
    return Image.open(BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGBA")


def build(art):
    riv = Riv()
    images = [("Body", art["bodyDown"], art["box"]), ("Left arm", art["armDown"], art["armBox"])]
    images += [(n, e["src"], e["box"]) for n, e in zip(("Left eye", "Right eye"), art["eyes"])]
    images.append(("Smile", art["smile"]["src"], art["smile"]["box"]))


    riv.add("Backboard")
    for i, (name, uri, box) in enumerate(images):
        riv.add("ImageAsset", name=name, assetId=i, width=box[2] - box[0], height=box[3] - box[1])
        riv.add("FileAssetContents", bytes=base64.b64decode(uri.split(",", 1)[1]))

    root = riv.part("Artboard", name="Character", width=WIDTH, height=HEIGHT, clip=True, defaultStateMachineId=0)

    def bone(name, at, parent, origin):
        return riv.part("RootBone", name=name, parentId=parent, x=at[0] - origin[0], y=at[1] - origin[1], length=100)

    base = bone("Body", FEET, root, (LEFT, TOP))
    chest = bone("Chest", CHEST, base, FEET)
    head = bone("Head", NECK, chest, CHEST)
    other = bone("Right arm", SHOULDER, chest, CHEST)
    elbow = bone("Right elbow", ELBOW, other, SHOULDER)
    fore = bone("Right wrist", WRIST, elbow, ELBOW)
    low = bone("Left arm", LOW_SHOULDER, chest, CHEST)
    low_elbow = bone("Left elbow", LOW_ELBOW, low, LOW_SHOULDER)
    low_fore = bone("Left wrist", LOW_WRIST, low_elbow, LOW_ELBOW)
    bones = [(base, FEET), (chest, CHEST), (head, NECK), (other, SHOULDER), (elbow, ELBOW), (fore, WRIST), (low, LOW_SHOULDER), (low_elbow, LOW_ELBOW), (low_fore, LOW_WRIST)]

    def skinned(index, pull):
        name, uri, (x0, y0, x1, y1) = images[index]
        alpha = np.asarray(picture(uri))[..., 3]
        nx, ny = math.ceil((x1 - x0) / GRID), math.ceil((y1 - y0) / GRID)
        xs, ys = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
        used, triangles = {}, bytearray()
        for j in range(ny):
            for i in range(nx):
                cell = alpha[int(ys[j] - y0):math.ceil(ys[j + 1] - y0) + 1, int(xs[i] - x0):math.ceil(xs[i + 1] - x0) + 1]
                if not cell.any():
                    continue
                a, b, c, d = (used.setdefault(p, len(used)) for p in ((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)))
                for corner in (a, b, c, b, d, c):
                    triangles += varint(corner)
        image = riv.part("Image", name=name, parentId=root, assetId=index)
        mesh = riv.part("Mesh", parentId=image, triangleIndexBytes=bytes(triangles))
        for i, j in used:
            x, y = float(xs[i]), float(ys[j])
            vertex = riv.part("MeshVertex", parentId=mesh, x=x - LEFT, y=y - TOP, u=(x - x0) / (x1 - x0), v=(y - y0) / (y1 - y0))
            # A point can follow four bones at most.
            strongest = sorted(enumerate(pull(x, y), 1), key=lambda pull: -pull[1])[:4]
            total = sum(w for _, w in strongest) or 1
            pulls = [round(255 * w / total) for _, w in strongest]
            pulls[0] += 255 - sum(pulls)
            riv.part("Weight", parentId=vertex, values=sum(p << 8 * k for k, p in enumerate(pulls)), indices=sum(b << 8 * k for k, (b, _) in enumerate(strongest)))
        skin = riv.part("Skin", parentId=mesh)
        for target, (x, y) in bones:
            riv.part("Tendon", parentId=skin, boneId=target, tx=x - LEFT, ty=y - TOP)
        return image

    def on_head(index, parent, origin):
        name, _, (x0, y0, x1, y1) = images[index]
        return riv.part("Image", name=name, parentId=parent, assetId=index, x=(x0 + x1) / 2 - origin[0], y=(y0 + y1) / 2 - origin[1])

    def paint(shape, color):
        fill = riv.part("Fill", parentId=shape)
        riv.part("SolidColor", parentId=fill, colorValue=color)

    # Rive draws the first part on top, so the face comes before the body.
    eyes_at = (1055, 449)
    face_at, lips_at = (1055, 470), (1067, 506)
    face = riv.part("Node", name="Face", parentId=head, x=face_at[0] - NECK[0], y=face_at[1] - NECK[1])  # moves to turn the head
    eyes = riv.part("Node", name="Eyes", parentId=face, x=eyes_at[0] - face_at[0], y=eyes_at[1] - face_at[1])
    eye_l, eye_r = on_head(2, eyes, eyes_at), on_head(3, eyes, eyes_at)
    around = riv.part("Node", name="Lips", parentId=face, x=lips_at[0] - face_at[0], y=lips_at[1] - face_at[1])  # the mood shapes them
    smile = on_head(4, around, lips_at)

    # The open mouth is drawn 100 units wide each side and 100 deep, then scaled.
    mouth = riv.part("Node", name="Open mouth", parentId=around, x=1066 - lips_at[0], y=503 - lips_at[1], rotation=-0.1, opacity=0)
    inner = riv.part("Node", name="Teeth and tongue", parentId=mouth)
    lips = riv.count + 9  # drawn behind the teeth and tongue, so it is written after them
    riv.part("ClippingShape", parentId=inner, sourceId=lips)

    def oval(name, y, w, h, color):
        shape = riv.part("Shape", name=name, parentId=inner, y=y)
        riv.part("Ellipse", parentId=shape, width=w, height=h)
        paint(shape, color)
        return shape

    tongue = oval("Tongue", 102, 136, 80, 0xFFE792B4)
    teeth = oval("Teeth", -8, 160, 44, 0xFFFFFAF6)
    assert riv.part("Shape", name="Inside", parentId=mouth) == lips
    path = riv.part("PointsPath", parentId=lips, isClosed=True)
    points = [((-104, -2), (-104, 74), (-62, -14)), ((104, -2), (62, -14), (104, 74)), ((0, 104), (58, 104), (-58, 104))]
    for (x, y), a, b in points:
        polar = lambda p: (math.atan2(p[1] - y, p[0] - x), math.hypot(p[0] - x, p[1] - y))
        (ra, da), (rb, db) = polar(a), polar(b)
        riv.part("CubicDetachedVertex", parentId=path, x=x, y=y, inRotation=ra, inDistance=da, outRotation=rb, outDistance=db)
    paint(lips, 0xFF3B2358)
    skinned(0, weights)
    skinned(1, weights_low_arm)
    smooth = riv.part("CubicEaseInterpolator", x1=0.42, y1=0, x2=0.58, y2=1)

    # ---- animations: {(object, property): [(frame, value), ...]} at 60 frames a second

    names = []

    def animation(name, frames, tracks, loop=True):
        names.append(name)
        riv.add("LinearAnimation", name=name, fps=60, duration=frames, loopValue=LOOP if loop else 0)
        for target in dict.fromkeys(t for t, _ in tracks):
            riv.add("KeyedObject", objectId=target)
            for (owner, prop), keys in tracks.items():
                if owner != target:
                    continue
                riv.add("KeyedProperty", propertyKey=(BONE if owner in {b for b, _ in bones} else NODE)[prop][0])
                if isinstance(keys, tuple):  # an already smooth curve, one value every 3 frames
                    for i, value in enumerate(keys):
                        riv.add("KeyFrameDouble", frame=min(i * 3, frames), interpolationType=LINEAR, value=value)
                    continue
                for frame, value in keys if isinstance(keys, list) else [(0, keys)]:
                    riv.add("KeyFrameDouble", frame=frame, interpolationType=CUBIC, interpolatorId=smooth, value=value)

    def swing(frames, low, high, times=1, start=0.0):
        """Move between two values, `times` round trips in the loop, starting part-way round."""
        step = frames / times / 2
        middle, reach = (low + high) / 2, (high - low) / 2
        first = middle + reach * math.sin(start * math.tau)
        keys, k = [(0, first)], 0
        offset = (0.25 - start) % 1 * step * 2
        while offset + k * step < frames - 0.5:
            at = round(offset + k * step)
            if at > 0:
                keys.append((at, middle + (reach if k % 2 == 0 else -reach)))
            k += 1
        return keys + [(frames, first)]

    neck_y, base_y = NECK[1] - CHEST[1], FEET[1] - TOP
    eyes_x, eyes_y = eyes_at[0] - face_at[0], eyes_at[1] - face_at[1]
    face_x, face_y = face_at[0] - NECK[0], face_at[1] - NECK[1]
    hang, bend = 0.15, 0.1  # how far the arms hang down from the pose of the picture
    rest = {
        (base, "rotation"): 0, (base, "scaleX"): 1, (base, "scaleY"): 1, (chest, "rotation"): 0, (chest, "scaleY"): 1,
        (other, "rotation"): hang, (elbow, "rotation"): bend / 2, (fore, "rotation"): bend, (fore, "scaleX"): 1, (fore, "scaleY"): 1,
        (low, "rotation"): -hang, (low_elbow, "rotation"): -bend / 2, (low_fore, "rotation"): -bend, (low_fore, "scaleX"): 1, (low_fore, "scaleY"): 1,
        (head, "rotation"): 0, (head, "y"): neck_y, (head, "scaleY"): 1,
        (face, "x"): face_x, (face, "y"): face_y, (eyes, "x"): eyes_x, (eyes, "y"): eyes_y,
    }

    def glances(frames, *looks):
        """The eyes jump to a point and stay there, as real eyes do. looks: (part of the loop, right, down)."""
        across, down, x, y = [(0, eyes_x)], [(0, eyes_y)], 0, 0
        for part, right, below in looks + ((1, 0, 0),):
            at = round(part * frames)
            across += [(at - 7, eyes_x + x), (at, eyes_x + right)]
            down += [(at - 7, eyes_y + y), (at, eyes_y + below)]
            x, y = right, below
        return {(eyes, "x"): across, (eyes, "y"): down}

    # Long loops whose parts move at different speeds, so the same moment does not come back often.
    long = 1440
    idle = rest | {
        (base, "scaleY"): swing(long, 0.9955, 1.0045, 7), (base, "scaleX"): swing(long, 0.997, 1.003, 7, 0.5),
        (base, "rotation"): swing(long, -0.005, 0.005, 2), (chest, "rotation"): swing(long, -0.008, 0.008, 3, 0.3),
        (low, "rotation"): swing(long, -hang - 0.02, -hang + 0.025, 3), (low_fore, "rotation"): swing(long, -bend - 0.03, -bend + 0.03, 4, 0.2),
        (other, "rotation"): swing(long, hang - 0.02, hang + 0.02, 4, 0.25), (fore, "rotation"): swing(long, bend - 0.03, bend + 0.03, 5, 0.6),
        (head, "rotation"): swing(long, -0.025, 0.025, 3, 0.1), (face, "x"): swing(long, face_x - 5, face_x + 5, 2, 0.4),
    } | glances(long, (0.13, 7, 1), (0.21, 0, 0), (0.42, -8, -2), (0.5, -3, 2), (0.56, 0, 0), (0.78, 5, -4), (0.86, 0, 0))
    animation("idle", long, idle)
    animation("listening", long, idle | {
        (head, "rotation"): swing(long, 0.05, 0.1, 4), (chest, "rotation"): swing(long, 0.012, 0.024, 3),
        (other, "rotation"): swing(long, hang + 0.02, hang + 0.05, 3), (low, "rotation"): swing(long, -hang - 0.05, -hang - 0.02, 4, 0.3),
    } | glances(long, (0.3, 3, 2), (0.36, 0, 0), (0.7, -3, 1), (0.77, 0, 0)))
    animation("thinking", long, idle | {
        (head, "rotation"): swing(long, -0.09, -0.04, 5), (other, "rotation"): swing(long, hang, hang + 0.05, 4), (low, "rotation"): swing(long, -hang + 0.02, -hang + 0.1, 3), (low_fore, "rotation"): swing(long, -bend + 0.05, -bend + 0.2, 5),
        (face, "x"): swing(long, face_x + 2, face_x + 14, 4), (face, "y"): face_y - 8,
    } | glances(long, (0.01, 10, -9), (0.17, -8, -9), (0.3, 4, -11), (0.42, 11, -6), (0.6, -9, -8), (0.8, 9, -10)))
    animation("talking", long, idle | {
        (base, "rotation"): swing(long, -0.014, 0.014, 4), (chest, "rotation"): swing(long, -0.022, 0.022, 4, 0.62),
        (low, "rotation"): swing(long, -hang - 0.02, -hang + 0.08, 5), (low_fore, "rotation"): swing(long, -bend - 0.04, -bend + 0.1, 7, 0.4),
        (other, "rotation"): swing(long, hang - 0.08, hang + 0.02, 6, 0.2), (fore, "rotation"): swing(long, bend - 0.1, bend + 0.04, 8, 0.5),
        (head, "rotation"): swing(long, -0.045, 0.045, 5, 0.1), (head, "y"): swing(long, neck_y - 4, neck_y + 4, 13),
        (face, "x"): swing(long, face_x - 9, face_x + 9, 4, 0.7),
    } | glances(long, (0.1, 5, 0), (0.17, 0, 0), (0.35, -6, -3), (0.41, 0, 0), (0.6, 4, 3), (0.65, 0, 0), (0.83, -5, 0), (0.9, 0, 0)))
    animation("still", 60, rest)

    # ---- gestures, each played once over the pose. Times are in seconds, values are changes from the rest pose.

    gestures = {}

    def gesture(name, seconds, **parts):
        places = {
            "body": (base, "rotation"), "chest": (chest, "rotation"),
            "other": (other, "rotation"), "elbow": (elbow, "rotation"), "fore": (fore, "rotation"),
            "low": (low, "rotation"), "low_elbow": (low_elbow, "rotation"), "low_fore": (low_fore, "rotation"),
            "head": (head, "rotation"), "head_y": (head, "y"), "head_long": (head, "scaleY"),
            "face_x": (face, "x"), "face_y": (face, "y"), "eyes_x": (eyes, "x"), "eyes_y": (eyes, "y"),
        }
        frames = round(seconds * 60)

        def curve(keys, start, late=0.0, soft=5.0):
            """A flowing line through the keys. `late` lets a hand follow its arm, as a real one does."""
            keys = [(0, 0), *((t + late, v) for t, v in keys), (seconds, 0)]
            times, values = zip(*keys)
            line = np.zeros(frames + 1)
            for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
                for f in range(round(t0 * 60), min(frames, round(t1 * 60)) + 1):
                    line[f] = v0 + (v1 - v0) * ease(t0, t1, f / 60)
            reach = round(soft * 3)
            kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / soft) ** 2)
            line = np.convolve(np.pad(line, reach, mode="edge"), kernel / kernel.sum(), "valid")
            line *= [ease(0, 9, min(f, frames - f)) for f in range(frames + 1)]  # begins and ends at rest
            return tuple(start + float(line[min(f, frames)]) for f in range(0, frames + 3, 3))

        # The elbow shares the bend between the arm and the hand.
        for hand, joint in (("fore", "elbow"), ("low_fore", "low_elbow")):
            if hand in parts and joint not in parts:
                parts[joint] = [(t, v * 0.5) for t, v in parts[hand]]
                parts[hand] = [(t, v * 0.7) for t, v in parts[hand]]
        tracks = {}
        for part, keys in parts.items():
            if part in ("near", "low_near"):  # a bigger hand looks closer
                for side in ("scaleX", "scaleY"):
                    tracks[fore if part == "near" else low_fore, side] = curve(keys, 1, 0.05)
            elif part == "jump":
                tracks[base, "y"] = tuple(2 * base_y - v for v in curve(keys, base_y, soft=2))
            elif part in ("left_eye", "right_eye"):
                tracks[eye_l if part == "left_eye" else eye_r, "scaleY"] = curve(keys, 1, soft=1)
            else:
                late = {"elbow": 0.04, "low_elbow": 0.04, "fore": 0.1, "low_fore": 0.1, "face_x": -0.03}.get(part, 0)
                tracks[places[part]] = curve(keys, rest[places[part]], late, 1.5 if part.startswith("eyes") else 5)
        gestures[name] = seconds
        animation(name, frames, tracks, loop=False)

    def beats(first, gap, *values):
        return [(first + gap * i, v) for i, v in enumerate(values)]

    # Lifting: the left arm (low) turns with plus, the right arm (other) with minus. Both start from hanging down.
    gesture("wave", 3.4, low=[(0.18, -0.05), (0.75, 0.96), (1.1, 0.88), (1.5, 0.96), (1.9, 0.88), (2.35, 0.9)],
            low_elbow=[(0.25, 0.1), (0.75, 0.76), (1.0, 0.48), (1.3, 0.86), (1.6, 0.48), (1.9, 0.86), (2.2, 0.52), (2.45, 0.6)],
            low_fore=[(0.35, -0.1), (0.75, 0.42), (1.0, 0.1), (1.3, 0.56), (1.6, 0.1), (1.9, 0.56), (2.2, 0.15), (2.45, 0.25)],
            head=[(0.6, -0.06), (1.4, -0.03), (2.3, -0.05)], chest=[(0.2, -0.008), (0.8, 0.025), (2.2, 0.02)], body=[(0.8, 0.008), (2.2, 0.006)],
            face_x=[(0.6, -8), (2.3, -6)], other=[(0.8, 0.03), (2.2, 0.02)])
    gesture("nod", 1.3, head_y=beats(0.22, 0.2, 17, 0, 13, 0), head_long=beats(0.22, 0.2, -0.03, 0, -0.02, 0), face_y=beats(0.2, 0.2, 15, -3, 11, 0))
    gesture("shake", 1.5, face_x=beats(0.2, 0.24, 24, -24, 20, -12), head=beats(0.22, 0.24, 0.035, -0.035, 0.03, -0.015),
            eyes_x=beats(0.18, 0.24, 5, -5, 4, -2), fore=[(0.5, -0.2), (1.0, -0.16)], low_fore=[(0.5, 0.2), (1.0, 0.16)])
    gesture("open", 2.3, other=[(0.4, -0.45), (0.8, -0.38), (1.2, -0.46), (1.7, -0.38)], fore=[(0.45, -0.34), (0.85, -0.2), (1.25, -0.36), (1.7, -0.24)],
            low=[(0.45, 0.43), (0.85, 0.37), (1.25, 0.45), (1.7, 0.36)], low_fore=[(0.5, 0.32), (0.9, 0.18), (1.3, 0.35), (1.7, 0.22)],
            near=[(0.4, 0.06), (1.7, 0.05)], low_near=[(0.45, 0.06), (1.7, 0.05)], head=[(0.5, -0.04), (1.6, -0.03)], face_y=[(0.4, -5), (1.6, -3)])
    gesture("offer", 2.1, other=[(0.4, -0.2), (1.5, -0.17)], fore=[(0.4, 0), (0.8, -0.12), (1.5, -0.04)], near=[(0.45, 0.16), (1.5, 0.14)],
            chest=[(0.5, 0.025), (1.5, 0.02)], head=[(0.5, 0.08), (1.6, 0.07)], face_x=[(0.4, 7), (1.6, 6)], low=[(0.5, -0.03), (1.5, -0.02)])
    gesture("offer left", 2.1, low=[(0.4, 0.2), (1.5, 0.17)], low_fore=[(0.4, 0), (0.8, 0.12), (1.5, 0.04)], low_near=[(0.45, 0.16), (1.5, 0.14)],
            chest=[(0.5, -0.025), (1.5, -0.02)], head=[(0.5, -0.08), (1.6, -0.07)], face_x=[(0.4, -8), (1.6, -7)], other=[(0.5, 0.03), (1.5, 0.02)])
    gesture("shrug", 1.9, other=[(0.35, -0.38), (1.2, -0.35)], fore=[(0.35, -0.46), (1.2, -0.42)], low=[(0.35, 0.38), (1.2, 0.35)], low_fore=[(0.35, 0.46), (1.2, 0.42)],
            head_y=[(0.35, 16), (1.2, 14)], head=[(0.4, 0.1), (1.3, 0.09)], eyes_y=[(0.3, -6), (1.2, -5)])
    gesture("lean", 2.6, chest=[(0.7, 0.035), (1.9, 0.03)], head=[(0.7, 0.12), (1.9, 0.11)], head_y=[(0.7, 7), (1.9, 6)], other=[(0.7, 0.03), (1.9, 0.02)],
            fore=[(0.8, 0.12), (1.9, 0.1)], low=[(0.8, 0.06), (1.9, 0.05)], low_fore=[(0.8, -0.12), (1.9, -0.1)], low_near=[(0.8, 0.07), (1.9, 0.06)], face_y=[(0.7, 6), (1.9, 5)])
    gesture("cheer", 1.9, jump=[(0.12, -8), (0.38, 58), (0.62, 0), (0.88, 40), (1.12, 0), (1.32, 14), (1.5, 0)], other=beats(0.35, 0.25, -0.62, -0.46, -0.62, -0.46, -0.3),
            fore=beats(0.35, 0.25, -0.5, -0.26, -0.5, -0.26, -0.1), low=beats(0.35, 0.25, 0.62, 0.46, 0.62, 0.46, 0.3), low_fore=beats(0.35, 0.25, 0.5, 0.26, 0.5, 0.26, 0.1), face_y=[(0.35, -10), (1.3, -5)])
    gesture("idea", 1.8, low=[(0.3, 0.4), (0.55, 0.3), (0.8, 0.42), (1.3, 0.36)], low_fore=[(0.3, 0.55), (0.55, 0.35), (0.8, 0.56), (1.3, 0.48)], low_near=[(0.35, 0.05), (1.3, 0.04)],
            head=[(0.35, -0.06), (1.3, -0.05)], head_y=[(0.12, 8), (0.35, -9), (1.3, -5)], face_y=[(0.35, -9), (1.3, -6)],
            left_eye=[(0.3, 0.25), (1.3, 0.18)], right_eye=[(0.3, 0.25), (1.3, 0.18)])
    gesture("beat left", 1.5, low=[(0.28, 0.26), (0.5, 0.08), (0.78, 0.24), (1.0, 0.06)], low_fore=[(0.3, 0.32), (0.52, -0.04), (0.8, 0.28), (1.02, 0)],
            low_near=[(0.5, 0.07), (0.8, 0.02), (1.02, 0.05)], face_x=[(0.3, -10), (1.0, -7)], head_y=[(0.5, 6), (0.75, 0), (1.0, 5)])
    gesture("beat right", 1.5, other=[(0.28, -0.26), (0.5, -0.08), (0.78, -0.24), (1.0, -0.06)], fore=[(0.3, -0.32), (0.52, 0.04), (0.8, -0.28), (1.02, 0)],
            near=[(0.5, 0.07), (0.8, 0.02), (1.02, 0.05)], face_x=[(0.3, 11), (1.0, 8)], head_y=[(0.5, 6), (0.75, 0), (1.0, 5)])
    gesture("giggle", 1.6, head_y=beats(0.15, 0.13, 9, -2, 9, -2, 8, -1, 6, 0), chest=beats(0.2, 0.26, 0.014, -0.01, 0.014, -0.006), head=[(0.4, 0.07), (1.2, 0.06)],
            left_eye=[(0.2, -0.6), (1.15, -0.55)], right_eye=[(0.2, -0.6), (1.15, -0.55)], low_fore=beats(0.2, 0.26, -0.1, 0, -0.1, 0), fore=beats(0.2, 0.26, 0.1, 0, 0.1, 0))
    gesture("wink", 1.3, right_eye=[(0.25, 0), (0.36, -0.9), (0.62, -0.9), (0.76, 0)], head=[(0.35, 0.1), (0.9, 0.08)], face_x=[(0.35, -6), (0.9, -5)], low_fore=[(0.4, 0.2), (0.8, 0.15)])
    gesture("look", 2.4, eyes_x=[(0.12, 9), (0.95, 9), (1.1, -8), (1.8, -8), (1.95, 0)], face_x=[(0.4, 18), (0.95, 18), (1.45, -16), (1.8, -16)], head=[(0.45, 0.03), (0.95, 0.03), (1.45, -0.03), (1.8, -0.03)])

    blink = [(0, 1), (150, 1), (155, 0.08), (160, 1), (390, 1), (395, 0.08), (400, 1), (412, 1), (417, 0.08), (422, 1), (560, 1)]
    animation("blink", 560, {(eye_l, "scaleY"): blink, (eye_r, "scaleY"): blink})
    ground = {(base, "y"): base_y}
    def feeling(eye_width, eye_height, lip_width, lip_height, lip_tilt=0):
        return {(eyes, "scaleX"): eye_width, (eyes, "scaleY"): eye_height, (around, "scaleX"): lip_width, (around, "scaleY"): lip_height, (around, "rotation"): lip_tilt}

    animation("happy", 60, ground | feeling(1, 1, 1.08, 1.1))
    animation("excited", 60, ground | feeling(1.05, 1.14, 1.32, 1.35))
    animation("caring", 60, ground | feeling(1.02, 0.84, 0.84, 0.8, 0.05))
    animation("surprised", 60, ground | feeling(1.1, 1.3, 0.76, 1.25))
    shapes = {  # half width, depth, teeth, tongue
        "closed": None, "aa": (30, 40, 0.5, 1), "ah": (32, 30, 0.6, 0.8), "ee": (38, 19, 1, 0.3), "oh": (21, 33, 0, 0.6),
        "oo": (14, 19, 0, 0), "fv": (27, 10, 1, 0), "ll": (27, 22, 0.6, 1), "ss": (32, 11, 1, 0), "rr": (20, 17, 0, 0.3), "kk": (26, 17, 0.6, 0.5),
    }
    for name, shape in shapes.items():
        w, d, te, to = shape or (28, 4, 0, 0)
        animation(f"mouth {name}", 1, {
            (mouth, "scaleX"): w / 100, (mouth, "scaleY"): d / 100, (mouth, "opacity"): float(bool(shape)),
            (smile, "opacity"): float(not shape), (teeth, "opacity"): te, (tongue, "opacity"): to,
        }, loop=False)

    # ---- state machine

    riv.add("StateMachine", name="Chat")
    inputs = ["mode", "mood", "mouth", *gestures]
    for name in inputs[:3]:
        riv.add("StateMachineNumber", name=name, value=0)
    for name in gestures:
        riv.add("StateMachineTrigger", name=name)

    def choose(layer, field, animations, ms):
        """One state per animation, picked by the value of a number input."""
        riv.add("StateMachineLayer", name=layer)
        riv.add("AnyState")
        for i in range(len(animations)):
            riv.add("StateTransition", stateToId=i + 3, duration=ms)
            riv.add("TransitionNumberCondition", inputId=inputs.index(field), opValue=0, value=i)
        riv.add("EntryState")
        riv.add("StateTransition", stateToId=3)
        riv.add("ExitState")
        for name in animations:
            riv.add("AnimationState", animationId=names.index(name))

    choose("Pose", "mode", ["idle", "listening", "thinking", "talking", "still"], 700)
    choose("Mood", "mood", ["happy", "excited", "caring", "surprised"], 500)
    choose("Mouth", "mouth", [f"mouth {s}" for s in shapes], 45)
    riv.add("StateMachineLayer", name="Blink")
    riv.add("AnyState")
    riv.add("EntryState")
    riv.add("StateTransition", stateToId=3)
    riv.add("ExitState")
    riv.add("AnimationState", animationId=names.index("blink"))
    riv.add("StateMachineLayer", name="Gesture")
    riv.add("AnyState")
    for i, name in enumerate(gestures):
        riv.add("StateTransition", stateToId=i + 3, duration=250)
        riv.add("TransitionTriggerCondition", inputId=inputs.index(name))
    riv.add("EntryState")
    riv.add("ExitState")
    for name in gestures:
        riv.add("AnimationState", animationId=names.index(name))
        riv.add("StateTransition", stateToId=2, duration=600, flags=EXIT_AT_PERCENT, exitTime=100)
    return bytes(riv.data), gestures


if __name__ == "__main__":
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    riv, gestures = build(json.loads(source[source.index("{"):source.rindex("}") + 1]))
    Path(sys.argv[2]).write_bytes(riv)
    print(f"{sys.argv[2]}: {len(riv) // 1024} KB")
    print("GESTURES in web/character.js:", gestures)
