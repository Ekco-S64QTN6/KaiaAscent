"""The view: a grid of walls cast column by column, the whole screen width at once in numpy.

Coordinates: x runs east, y runs south, a cell is 1 across and the walls 1 high; the eye is at
half a wall. Angle 0 looks east and grows turning right. A ray's length is measured along the
view direction (perpendicular distance), so walls stand straight.

Doors sit on the middle plane of their cell and slide sideways into the wall; the sides of a
door's cell are its frame. A secret wall on the move is drawn as a box of its own.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..gfx.core import H, W, K

FOV = math.radians(74)
FOCAL = (W / 2) / math.tan(FOV / 2)
EYE = 0.5
MAX_STEPS = 72


@dataclass
class View:
    """What the camera sees through: the level's live grids and the moving parts."""
    grid: np.ndarray                 # int16 [h, w]: wall texture id (render id), 0 = open
    doorid: np.ndarray               # int16 [h, w]: index into the door arrays, -1 = none
    door_open: np.ndarray            # float32 [n]: 0 shut .. 1 open
    door_vert: np.ndarray            # bool [n]: the door's plane runs north-south (x = const)
    door_tex: np.ndarray             # int16 [n]
    jamb_tex: int
    floor_tex: np.ndarray            # int16 [h, w]: floor texture render id
    ceil_tex: np.ndarray             # int16 [h, w]
    movers: list = field(default_factory=list)   # (x, y, tex): a secret wall sliding, its corner at x, y
    outside_tex: int = 1


@dataclass
class Sprite:
    x: float
    y: float
    rgba: np.ndarray                 # float32 [h, w, 4]
    width: float                     # in world units
    height: float
    z: float = 0.0                   # the bottom's height above the floor
    light: float = 1.0
    flip: bool = False
    glow: bool = False               # drawn at full brightness through the fog
    key: object = None               # who this is, for hit tests


class Camera:
    def __init__(self, w=W, h=H, fov=FOV):
        self.w, self.h = w, h
        self.fov = fov
        self.f = (w / 2) / math.tan(fov / 2)
        self.camx = (2 * (np.arange(w, dtype=np.float32) + 0.5) / w - 1)
        half = h // 2
        # Rows below the horizon, and the floor's distance on each (the ceiling mirrors it).
        self.frows = np.arange(half, h)
        self.rowdist = (EYE * self.f / (self.frows + 0.5 - h / 2)).astype(np.float32)
        self.col_ang = np.arctan(self.camx * math.tan(fov / 2)).astype(np.float32)
        self.row_elev = np.arctan((h / 2 - np.arange(half) - 0.5) / self.f).astype(np.float32)

    def rays(self, a):
        d = np.array([math.cos(a), math.sin(a)], np.float32)
        p = np.array([-math.sin(a), math.cos(a)], np.float32) * math.tan(self.fov / 2)
        return d[0] + p[0] * self.camx, d[1] + p[1] * self.camx


def cast(view: View, px, py, rdx, rdy):
    """Walk every ray through the grid. Returns perpendicular distance, texture, u and side."""
    n = len(rdx)
    gh, gw = view.grid.shape
    mx = np.full(n, int(math.floor(px)), np.int32)
    my = np.full(n, int(math.floor(py)), np.int32)
    with np.errstate(divide="ignore"):
        ddx = np.abs(1.0 / rdx).astype(np.float32)
        ddy = np.abs(1.0 / rdy).astype(np.float32)
    sx = np.where(rdx < 0, -1, 1).astype(np.int32)
    sy = np.where(rdy < 0, -1, 1).astype(np.int32)
    sdx = np.where(rdx < 0, (px - mx) * ddx, (mx + 1 - px) * ddx).astype(np.float32)
    sdy = np.where(rdy < 0, (py - my) * ddy, (my + 1 - py) * ddy).astype(np.float32)
    dist = np.full(n, 64.0, np.float32)
    tex = np.full(n, view.outside_tex, np.int32)
    u = np.zeros(n, np.float32)
    side = np.zeros(n, np.int8)
    act = np.arange(n)
    grid, doorid = view.grid, view.doorid
    with np.errstate(divide="ignore", invalid="ignore"):
        for _ in range(MAX_STEPS):
            if act.size == 0:
                break
            a = act
            xs = sdx[a] < sdy[a]
            tin = np.where(xs, sdx[a], sdy[a])
            mx[a] += np.where(xs, sx[a], 0)
            my[a] += np.where(xs, 0, sy[a])
            sdx[a] += np.where(xs, ddx[a], 0)
            sdy[a] += np.where(xs, 0, ddy[a])
            cx, cy = mx[a], my[a]
            oob = (cx < 0) | (cy < 0) | (cx >= gw) | (cy >= gh)
            cxc, cyc = np.clip(cx, 0, gw - 1), np.clip(cy, 0, gh - 1)
            g = grid[cyc, cxc].astype(np.int32)
            g[oob] = view.outside_tex
            did = doorid[cyc, cxc].astype(np.int32)
            did[oob] = -1
            sd = np.where(xs, 0, 1).astype(np.int8)
            hitw = g > 0
            done = hitw.copy()
            if hitw.any():
                i = a[hitw]
                t = tin[hitw]
                s = sd[hitw]
                wx = np.where(s == 0, py + t * rdy[i], px + t * rdx[i])
                uu = wx - np.floor(wx)
                flip = ((s == 0) & (rdx[i] < 0)) | ((s == 1) & (rdy[i] > 0))
                uu = np.where(flip, 1 - uu, uu)
                pxc = np.clip(cx[hitw] - np.where(s == 0, sx[i], 0), 0, gw - 1)
                pyc = np.clip(cy[hitw] - np.where(s == 1, sy[i], 0), 0, gh - 1)
                jamb = doorid[pyc, pxc] >= 0
                dist[i] = t
                side[i] = s
                u[i] = uu
                tex[i] = np.where(jamb, view.jamb_tex, g[hitw])
            isd = (did >= 0) & ~hitw
            if isd.any():
                k = np.nonzero(isd)[0]
                i = a[k]
                d = did[k]
                vert = view.door_vert[d]
                cxk, cyk = cx[k].astype(np.float32), cy[k].astype(np.float32)
                tp = np.where(vert, (cxk + 0.5 - px) / rdx[i], (cyk + 0.5 - py) / rdy[i])
                along = np.where(vert, py + tp * rdy[i], px + tp * rdx[i])
                lo = np.where(vert, cyk, cxk)
                frac = along - lo
                inside = (frac >= 0) & (frac < 1) & np.isfinite(tp) & (tp >= tin[k] - 1e-4)
                hd = inside & (frac >= view.door_open[d])
                if hd.any():
                    ii = i[hd]
                    dist[ii] = tp[hd]
                    side[ii] = np.where(vert[hd], 0, 1)
                    u[ii] = frac[hd] - view.door_open[d][hd]
                    tex[ii] = view.door_tex[d][hd]
                    done[k[hd]] = True
            act = a[~done]
    for bx, by, btex in view.movers:
        _box(px, py, rdx, rdy, bx, by, btex, dist, tex, u, side)
    return dist, tex, u, side


def _box(px, py, rdx, rdy, bx, by, btex, dist, tex, u, side):
    """A unit block with its corner at bx, by: the slab test, every ray at once."""
    with np.errstate(divide="ignore", invalid="ignore"):
        t1x, t2x = (bx - px) / rdx, (bx + 1 - px) / rdx
        t1y, t2y = (by - py) / rdy, (by + 1 - py) / rdy
        tminx, tmaxx = np.minimum(t1x, t2x), np.maximum(t1x, t2x)
        tminy, tmaxy = np.minimum(t1y, t2y), np.maximum(t1y, t2y)
        tmin = np.maximum(tminx, tminy)
        tmax = np.minimum(tmaxx, tmaxy)
        hit = (tmax >= tmin) & (tmin > 0.01) & (tmin < dist)
        if not hit.any():
            return
        sx = tminx >= tminy
        hx = px + tmin * rdx
        hy = py + tmin * rdy
        uu = np.where(sx, hy - np.floor(hy), hx - np.floor(hx))
        uu = np.where((sx & (rdx < 0)) | (~sx & (rdy > 0)), 1 - uu, uu)
        dist[hit] = tmin[hit]
        side[hit] = np.where(sx, 0, 1)[hit]
        u[hit] = uu[hit]
        tex[hit] = btex


class Renderer:
    """Draws a View with a texture bank's arrays (walls, floors, sky) into an RGB float frame."""

    def __init__(self, bank, cam: Camera | None = None):
        self.bank = bank
        self.cam = cam or Camera()
        self.zbuf = np.full(self.cam.w, 64.0, np.float32)
        self.walltop = np.zeros(self.cam.w, np.float32)
        self.fog_color = K["bg"].copy()
        self.fog_density = 0.2
        self.sky = None              # an elevation x azimuth panorama, or None for a ceiling
        self.sky_max = math.radians(40)
        self.flash = 0.0             # lightning on the sky

    def fog(self, d):
        return np.clip(1.25 * np.exp(-self.fog_density * np.maximum(d - 0.4, 0)), 0.08, 1.25)

    def render(self, view: View, px, py, a, sprites=(), frame=0):
        cam = self.cam
        w, h = cam.w, cam.h
        half = h // 2
        rdx, rdy = cam.rays(a)
        img = np.empty((h, w, 3), np.float32)
        tex = self.bank.render_tex(frame)
        flo = self.bank.render_flat(frame)
        # Floor, and the ceiling as its mirror.
        rd = cam.rowdist[:, None]
        wx = px + rd * rdx[None, :]
        wy = py + rd * rdy[None, :]
        gh, gw = view.floor_tex.shape
        cxi = np.clip(np.floor(wx).astype(np.int32), 0, gw - 1)
        cyi = np.clip(np.floor(wy).astype(np.int32), 0, gh - 1)
        fu = ((wx - np.floor(wx)) * 128).astype(np.int32) & 127
        fv = ((wy - np.floor(wy)) * 128).astype(np.int32) & 127
        fs = self.fog(rd)[..., None]
        fc = self.fog_color
        floor = flo[view.floor_tex[cyi, cxi], fv, fu]
        img[half:] = floor * (fs * 0.92) + fc * (1 - fs)
        if self.sky is None:
            ceil = flo[view.ceil_tex[cyi, cxi], fv, fu]
            img[:half] = (ceil * fs + fc * (1 - fs))[::-1]
        else:
            pw = self.sky.shape[1]
            ang = (a + cam.col_ang) % (2 * math.pi)
            col = (ang / (2 * math.pi) * pw).astype(np.int32) % pw
            row = np.clip(((1 - cam.row_elev / self.sky_max) * (self.sky.shape[0] - 1)).astype(np.int32),
                          0, self.sky.shape[0] - 1)
            img[:half] = self.sky[row[:, None], col[None, :]]
            if self.flash > 0:
                img[:half] += self.flash * np.array([70, 80, 120], np.float32) * np.linspace(1, 0.3, half)[:, None, None]
        # Walls.
        dist, tid, u, side = cast(view, px, py, rdx, rdy)
        dist = np.maximum(dist, 0.02)
        f = cam.f
        top = h / 2 - (1 - EYE) * f / dist
        bot = h / 2 + EYE * f / dist
        self.walltop = top
        y0 = max(0, int(top.min()))
        y1 = min(h, int(math.ceil(bot.max())))
        if y1 > y0:
            ys = np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5
            v = (ys - top) / (bot - top)
            on = (v >= 0) & (v < 1)
            vi = np.clip((v * 128).astype(np.int32), 0, 127)
            ui = np.clip((u * 128).astype(np.int32), 0, 127)
            wall = tex[np.broadcast_to(tid, vi.shape), vi, np.broadcast_to(ui, vi.shape)]
            fd = self.fog(dist)
            shade = fd * np.where(side == 1, 0.76, 1.0)
            wall = wall * shade[None, :, None] + fc * (1 - fd)[None, :, None]
            band = img[y0:y1]
            band[on] = wall[on]
        self.zbuf = dist
        if sprites:
            self.draw_sprites(img, sprites, px, py, a)
        return img

    def draw_sprites(self, img, sprites, px, py, a):
        cam = self.cam
        w, f = cam.w, cam.f
        d = (math.cos(a), math.sin(a))
        e = (-math.sin(a), math.cos(a))
        todo = []
        for s in sprites:
            rx, ry = s.x - px, s.y - py
            dist = rx * d[0] + ry * d[1]
            if dist < 0.15:
                continue
            off = (rx * e[0] + ry * e[1]) / dist * f
            if abs(off) > w / 2 + s.width * f / dist:
                continue
            todo.append((dist, off, s))
        todo.sort(key=lambda x: -x[0])
        self.drawn = []
        for dist, off, s in todo:
            r = self.billboard(img, s, w / 2 + off, dist)
            if r is not None:
                self.drawn.append((s, dist, r))

    def billboard(self, img, s: Sprite, sx, dist):
        cam = self.cam
        w, h, f = cam.w, cam.h, cam.f
        pw, ph = s.width * f / dist, s.height * f / dist
        ybot = h / 2 + (EYE - s.z) * f / dist
        ytop = ybot - ph
        x0, x1 = int(math.floor(sx - pw / 2)), int(math.ceil(sx + pw / 2))
        cols = np.arange(max(0, x0), min(w, x1))
        rows = np.arange(max(0, int(ytop)), min(h, int(math.ceil(ybot))))
        if not len(cols) or not len(rows):
            return None
        sh, sw = s.rgba.shape[:2]
        su = np.clip(((cols + 0.5 - (sx - pw / 2)) / pw * sw).astype(np.int32), 0, sw - 1)
        if s.flip:
            su = sw - 1 - su
        sv = np.clip(((rows + 0.5 - ytop) / ph * sh).astype(np.int32), 0, sh - 1)
        vis = (self.zbuf[cols] > dist)[None, :] | (rows[:, None] < self.walltop[cols][None, :])
        if not vis.any():
            return None
        patch = s.rgba[sv[:, None], su[None, :]]
        al = (patch[..., 3:4] / 255) * vis[..., None]
        region = img[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        if s.glow:
            col = patch[..., :3] * s.light
        else:
            fd = float(self.fog(dist))
            col = patch[..., :3] * fd * s.light + self.fog_color * (1 - min(fd, 1.0))
        region[:] = region * (1 - al) + col * al
        return (cols[0], cols[-1], rows[0], rows[-1], vis)
