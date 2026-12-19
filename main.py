import math
import os
import random
import shutil
import subprocess
import sys
import time

FACE_CHARS = " .:-=+*#%@"
EDGE_CHARS = "+=#%@"
STAR_CHARS = (".", "+", "*")
PS_FLAG = "--in-powershell"

# 6 граней: коды 256-цветовой палитры ANSI (тёмный, средний, яркий)
FACE_PALETTES = (
    (23, 37, 87),     # +Z (передняя): бирюзовый / циан
    (54, 93, 135),    # -Z (задняя): сиреневый / фиолетовый
    (130, 208, 220),  # +X (правая): оранжевый / янтарный
    (24, 33, 75),     # -X (левая): глубокий синий
    (28, 77, 120),    # +Y (верхняя): зелёный / изумрудный
    (88, 161, 204),   # -Y (нижняя): малиновый / розовый
)

# Светлые акцентные коды для рёбер (тёмный, средний, яркий)
EDGE_PALETTE = (102, 229, 231)


def enable_windows_vt_and_utf8() -> None:
    """Включает UTF-8 и обработку ANSI-последовательностей в консоли Windows / PowerShell."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            h_out = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(h_out, ctypes.byref(mode)):
                # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                kernel32.SetConsoleMode(h_out, mode.value | 0x0004)
        except Exception:
            pass


def relaunch_in_powershell() -> bool:
    """Открывает новое окно PowerShell и запускает в нём этот скрипт."""
    if os.name != "nt" or PS_FLAG in sys.argv:
        return False

    script_path = os.path.abspath(__file__)
    if not os.path.exists(script_path):
        return False

    python_exe = sys.executable
    extra_args = [arg for arg in sys.argv[1:] if arg != PS_FLAG]
    quoted_args = " ".join(f'"{a}"' for a in [script_path, *extra_args])
    ps_command = f'& "{python_exe}" {quoted_args} {PS_FLAG}'

    try:
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoExit",
                "-WindowStyle",
                "Maximized",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                ps_command,
            ],
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        )
        return True
    except Exception:
        return False


def _linspace(start: float, stop: float, count: int) -> list[float]:
    if count <= 1:
        return [start]
    step = (stop - start) / (count - 1)
    return [start + step * i for i in range(count)]


def build_cube_points(half_size: float = 1.0, face_res: int = 24, edge_res: int = 72):
    """Возвращает список кортежей (x, y, z, nx, ny, nz, face_id, is_edge)."""
    lin_f = _linspace(-half_size, half_size, face_res)
    points = []

    face_defs = (
        (0.0, 0.0, 1.0, 0),   # +Z
        (0.0, 0.0, -1.0, 1),  # -Z
        (1.0, 0.0, 0.0, 2),   # +X
        (-1.0, 0.0, 0.0, 3),  # -X
        (0.0, 1.0, 0.0, 4),   # +Y
        (0.0, -1.0, 0.0, 5),  # -Y
    )

    for u in lin_f:
        for v in lin_f:
            # +Z и -Z
            points.append((u, v, half_size, 0.0, 0.0, 1.0, 0, False))
            points.append((u, v, -half_size, 0.0, 0.0, -1.0, 1, False))
            # +X и -X
            points.append((half_size, u, v, 1.0, 0.0, 0.0, 2, False))
            points.append((-half_size, u, v, -1.0, 0.0, 0.0, 3, False))
            # +Y и -Y
            points.append((u, half_size, v, 0.0, 1.0, 0.0, 4, False))
            points.append((u, -half_size, v, 0.0, -1.0, 0.0, 5, False))

    s_vals = _linspace(-half_size, half_size, edge_res)
    coords = (-half_size, half_size)

    for a in coords:
        for b in coords:
            for s in s_vals:
                for ex, ey, ez in ((s, a, b), (a, s, b), (a, b, s)):
                    en_len = math.sqrt(ex * ex + ey * ey + ez * ez)
                    if en_len == 0.0:
                        enx = eny = enz = 0.0
                    else:
                        enx = ex / en_len
                        eny = ey / en_len
                        enz = ez / en_len
                    points.append((ex, ey, ez, enx, eny, enz, 0, True))

    return points


CUBE_POINTS = build_cube_points(half_size=1.0, face_res=24, edge_res=72)


class Starfield:
    """Детерминированное мерцающее звёздное поле под текущий размер экрана."""

    def __init__(self, cols: int, rows: int, density: float = 0.035, seed: int = 42):
        self.cols = cols
        self.rows = rows
        rng = random.Random(seed + cols * 7919 + rows * 104729)
        count = max(1, int(cols * rows * density))

        dim_choices = (236, 238, 240)
        bright_choices = (245, 250, 255)

        self.stars = []
        for _ in range(count):
            x = rng.randrange(0, cols)
            y = rng.randrange(0, rows)
            glyph = rng.choice(STAR_CHARS)
            phase = rng.uniform(0.0, 2.0 * math.pi)
            speed = rng.uniform(1.5, 5.0)
            dim_col = rng.choice(dim_choices)
            bright_col = rng.choice(bright_choices)
            self.stars.append((x, y, glyph, phase, speed, dim_col, bright_col))

    def draw(self, char_fb: list[list[str]], color_fb: list[list[int]], t: float) -> None:
        for x, y, glyph, phase, speed, dim_col, bright_col in self.stars:
            twinkle = 0.5 + 0.5 * math.sin(t * speed + phase)
            col = bright_col if twinkle > 0.65 else dim_col
            char_fb[y][x] = glyph
            color_fb[y][x] = col


def _clamp(val: float, low: float, high: float) -> float:
    return low if val < low else (high if val > high else val)


def render_scene(
    cols: int,
    rows: int,
    angle_a: float,
    angle_b: float,
    elapsed: float,
    starfield: Starfield,
    cam_dist: float = 4.4,
    aspect: float = 2.0,
) -> str:
    char_fb = [[" "] * cols for _ in range(rows)]
    color_fb = [[-1] * cols for _ in range(rows)]

    # 1. Мерцающий звёздный фон
    starfield.draw(char_fb, color_fb, elapsed)

    # 2. Поворот и перспективная проекция куба с рёбрами и гранями
    ca, sa = math.cos(angle_a), math.sin(angle_a)
    cb, sb = math.cos(angle_b), math.sin(angle_b)

    lx, ly, lz = -0.55, 0.75, -0.45
    norm_l = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx /= norm_l
    ly /= norm_l
    lz /= norm_l

    fov_scale = min(cols * 0.5, rows * aspect * 0.5) * 1.55
    half_cols = cols // 2
    half_rows = rows // 2

    n_face_chars = len(FACE_CHARS) - 1
    n_edge_chars = len(EDGE_CHARS) - 1

    projected = []
    for x0, y0, z0, nx0, ny0, nz0, face_id, is_edge in CUBE_POINTS:
        y1 = y0 * ca - z0 * sa
        z1 = y0 * sa + z0 * ca

        x2 = x0 * cb - y1 * sb
        y2 = x0 * sb + y1 * cb
        z2 = z1 + cam_dist - (0.015 if is_edge else 0.0)

        if z2 <= 0.2:
            continue

        inv_z = 1.0 / z2
        xp = int(x2 * inv_z * fov_scale) + half_cols
        yp = int(-y2 * inv_z * fov_scale / aspect) + half_rows

        if xp < 0 or xp >= cols or yp < 0 or yp >= rows:
            continue

        ny1 = ny0 * ca - nz0 * sa
        nz1 = ny0 * sa + nz0 * ca
        nx2 = nx0 * cb - ny1 * sb
        ny2 = nx0 * sb + ny1 * cb
        nz2 = nz1

        lum = nx2 * lx + ny2 * ly + nz2 * lz
        norm_lum = _clamp((lum + 1.0) * 0.5, 0.0, 1.0)

        if is_edge:
            idx = int(_clamp(norm_lum * n_edge_chars, 0.0, float(n_edge_chars)))
            glyph = EDGE_CHARS[idx]
        else:
            idx = int(_clamp(norm_lum * n_face_chars, 0.0, float(n_face_chars)))
            glyph = FACE_CHARS[idx]

        shade_tier = 0 if norm_lum < 0.35 else (1 if norm_lum < 0.72 else 2)
        col = EDGE_PALETTE[shade_tier] if is_edge else FACE_PALETTES[face_id][shade_tier]

        # Сортируем от дальних (больший z2) к ближним (меньший z2), чтобы ближние рисовали поверх
        projected.append((z2, xp, yp, glyph, col))

    projected.sort(key=lambda item: item[0], reverse=True)

    for _, xp, yp, glyph, col in projected:
        char_fb[yp][xp] = glyph
        color_fb[yp][xp] = col

    # 3. Сборка строки с минимальным числом ANSI-переключений цвета
    out_lines = []
    for r in range(rows):
        row_chars = char_fb[r]
        row_cols = color_fb[r]
        parts = []
        active_color = -1

        for c in range(cols):
            ch = row_chars[c]
            col = row_cols[c]
            if ch == " ":
                if active_color != -1:
                    parts.append("\x1b[0m")
                    active_color = -1
                parts.append(" ")
            else:
                if col != active_color:
                    parts.append(f"\x1b[38;5;{col}m")
                    active_color = col
                parts.append(ch)

        if active_color != -1:
            parts.append("\x1b[0m")
        out_lines.append("".join(parts))

    return "\n".join(out_lines)


def main(fps: int = 30) -> None:
    enable_windows_vt_and_utf8()
    sys.stdout.write("\x1b[?25l\x1b[2J")
    sys.stdout.flush()

    t0 = time.perf_counter()
    frame_time = 1.0 / fps
    starfield = None
    last_size = None

    try:
        while True:
            start = time.perf_counter()
            elapsed = start - t0

            size = shutil.get_terminal_size((80, 24))
            cols = max(size.columns, 20)
            rows = max(size.lines - 1, 10)

            if (cols, rows) != last_size or starfield is None:
                starfield = Starfield(cols=cols, rows=rows)
                last_size = (cols, rows)

            frame = render_scene(
                cols=cols,
                rows=rows,
                angle_a=elapsed * 0.9,
                angle_b=elapsed * 0.6,
                elapsed=elapsed,
                starfield=starfield,
            )
            sys.stdout.write("\x1b[H" + frame)
            sys.stdout.flush()

            spent = time.perf_counter() - start
            if spent < frame_time:
                time.sleep(frame_time - spent)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if relaunch_in_powershell():
        sys.exit(0)
    main()