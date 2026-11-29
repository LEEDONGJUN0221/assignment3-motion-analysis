"""원영상과 세 골격을 같은 프레임 번호로 PNG 또는 MP4에 그린다."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 360, 520
PANEL_NAMES = ("raw", "ground", "smooth")
BLUE = (142, 93, 34)
ORANGE = (35, 104, 224)
PURPLE = (180, 48, 139)
RIGHT_ARM = [12, 14, 16]
CHAINS = (
    (11, 13, 15, 19), (12, 14, 16, 20), (11, 12, 24, 23, 11),
    (23, 25, 27, 29, 31, 27), (24, 26, 28, 30, 32, 28),
)


def project(points):
    angle = np.deg2rad(15)
    horizontal = np.cos(angle) * points[..., 0] + np.sin(angle) * points[..., 2]
    return np.stack((horizontal, points[..., 1]), axis=-1)


def camera(motions):
    all_points = np.concatenate([project(motions[key]).reshape(-1, 2) for key in PANEL_NAMES])
    low, high = all_points.min(axis=0), all_points.max(axis=0)
    low[1], high[1] = min(low[1], 0), max(high[1], 0)
    span = np.maximum(high - low, 0.01)
    scale = min((WIDTH - 38) / span[0], (HEIGHT - 38) / span[1])
    center = (low + high) / 2
    return center, scale


def draw_right_arm(panel, pixels, thickness):
    arm = np.asarray(pixels[RIGHT_ARM], dtype=np.int32)
    cv2.polylines(panel, [arm], False, (255, 255, 255), thickness + 2, cv2.LINE_AA)
    cv2.polylines(panel, [arm], False, PURPLE, thickness, cv2.LINE_AA)
    for point in arm:
        cv2.circle(panel, point, thickness + 2, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(panel, point, thickness, PURPLE, -1, cv2.LINE_AA)


def skeleton_panel(points, view, right_arm=False):
    center, scale = view
    origin = np.array([WIDTH / 2 - scale * center[0], HEIGHT / 2 + scale * center[1]])
    floor = int(round(origin[1]))
    panel = np.full((HEIGHT, WIDTH, 3), 255, dtype=np.uint8)
    panel[floor:] = (247, 247, 245)
    cv2.line(panel, (8, floor), (WIDTH - 9, floor), (138, 147, 149), 2, cv2.LINE_AA)
    if points is None:
        cv2.putText(panel, 'No pose', (110, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.8, BLUE, 2)
        return panel

    xy = np.rint(project(points) * [scale, -scale] + origin).astype(np.int32)
    for chain in CHAINS:
        cv2.polylines(panel, [xy[list(chain)]], False, BLUE, 3, cv2.LINE_AA)
    for index in (11, 12, 13, 14, 15, 16, 19, 20, 23, 24, 25, 26, 27, 28, 29, 30):
        cv2.circle(panel, xy[index], 3, BLUE, -1, cv2.LINE_AA)
    ears = (xy[7] + xy[8]) // 2
    shoulders = (xy[11] + xy[12]) // 2
    cv2.line(panel, shoulders, ears, BLUE, 3, cv2.LINE_AA)
    radius = max(4, round(0.072 * scale))
    cv2.ellipse(panel, ears, (radius, round(radius * 1.25)), 0, 0, 360, (250, 251, 250), -1, cv2.LINE_AA)
    cv2.ellipse(panel, ears, (radius, round(radius * 1.25)), 0, 0, 360, BLUE, 2, cv2.LINE_AA)
    cv2.circle(panel, xy[0], 2, BLUE, -1, cv2.LINE_AA)
    for index in (31, 32):
        cv2.circle(panel, xy[index], 6, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(panel, xy[index], 4, ORANGE, -1, cv2.LINE_AA)
    if right_arm:
        draw_right_arm(panel, xy, 3)
    return panel


def fit_source(frame):
    h, w = frame.shape[:2]
    ratio = min(WIDTH / w, HEIGHT / h)
    w, h = round(w * ratio), round(h * ratio)
    panel = np.full((HEIGHT, WIDTH, 3), 255, np.uint8)
    x, y = (WIDTH - w) // 2, (HEIGHT - h) // 2
    panel[y:y+h, x:x+w] = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    return panel


def headings(right_arm=False, overlay=False):
    header = Image.new("RGB", (WIDTH * 4, 50), "white")
    draw = ImageDraw.Draw(header)
    try:
        font = ImageFont.truetype("malgun.ttf", 22)
        source = "원영상 · 오른팔 2D 추정" if right_arm else "원영상"
        if overlay:
            source = "원영상 · 2D 키포인트"
        labels = (source, "추출 직후", "높이 보정", "3프레임 평균 후 높이 보정")
    except OSError:
        font = ImageFont.truetype("DejaVuSans.ttf", 20)
        source = "Video + right arm (2D)" if right_arm else "Video"
        if overlay:
            source = "Video + 2D keypoints"
        labels = (source, "Raw", "Ground corrected", "3-frame mean + ground")
    for column, label in enumerate(labels):
        draw.text(((column + 0.5) * WIDTH, 25), label, fill="#233e50", font=font, anchor="mm")
    return cv2.cvtColor(np.asarray(header), cv2.COLOR_RGB2BGR)


def save_png(path, frame):
    ok, encoded = cv2.imencode('.png', frame)
    if not ok:
        raise OSError(f"PNG 인코딩 실패: {path}")
    encoded.tofile(str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('motion', type=Path, help='motion_compare.py가 생성한 motion.npz')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--time', type=float, help='PNG로 저장할 시점(초)')
    mode.add_argument('--start', type=float, help='MP4 시작 시점(초)')
    parser.add_argument('--duration', type=float, default=5, help='MP4 길이(초)')
    parser.add_argument('--speed', type=float, default=1.0, help='MP4 재생 배속. 0.25면 4배 느리게 재생')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--panels-dir', type=Path, help='PNG 모드에서 원본과 개별 골격을 추가 저장')
    parser.add_argument('--right-arm', action='store_true', help='원영상과 세 골격에 모델이 추정한 오른팔을 표시')
    parser.add_argument('--overlay', action='store_true', help='원영상에 팔·몸통·다리의 2D 키포인트와 발끝을 표시')
    args = parser.parse_args()
    still = args.time is not None
    suffix = '.png' if still else '.mp4'
    if args.output.suffix.lower() != suffix or (args.panels_dir and not still):
        parser.error('--time은 PNG, --start는 MP4로 저장합니다. --panels-dir는 PNG에서 사용하세요.')
    if not np.isfinite(args.speed) or args.speed <= 0 or (still and args.speed != 1.0):
        parser.error('--speed는 MP4에 사용할 양수여야 합니다.')

    with np.load(args.motion) as data:
        motions = {key: data[key] for key in PANEL_NAMES}
        indices = {int(frame): i for i, frame in enumerate(data['frames'])}
        fps = float(data['fps'])
        total = int(data['total_frames'])
        first = int(data['first_frame']) if 'first_frame' in data else 0
        end = int(data['end_frame_exclusive']) if 'end_frame_exclusive' in data else total
        visibility = data['visibility']
        image_xy = data['image_xy'] if args.right_arm or args.overlay else None
    start = round((args.time if still else args.start) * fps)
    stop = start + (1 if still else round(args.duration * fps))
    if not first <= start < min(end, stop):
        parser.error('시작 시점과 영상 길이를 확인하세요.')

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened() or round(cap.get(cv2.CAP_PROP_FRAME_COUNT)) != total or abs(cap.get(cv2.CAP_PROP_FPS) - fps) > 0.05:
        cap.release()
        raise ValueError('원본 영상과 npz의 프레임 수 및 fps를 확인하세요.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    writer = None
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        view = camera(motions)
        header = headings(args.right_arm, args.overlay)
        if not still:
            writer = cv2.VideoWriter(str(args.output), cv2.VideoWriter_fourcc(*'mp4v'), fps * args.speed, (WIDTH*4, HEIGHT+96))
            if not writer.isOpened():
                raise OSError('MP4 파일을 열 수 없습니다.')
        for frame_id in range(start, min(stop, end)):
            ok, frame = cap.read()
            if not ok:
                raise OSError(f'원영상 프레임 {frame_id} 읽기 실패')
            pos = indices.get(frame_id)
            if image_xy is not None and pos is not None:
                h, w = frame.shape[:2]
                pixels = np.rint(image_xy[pos] * [w, h]).astype(np.int32)
                thickness = max(2, round(min(w, h) / 260))
                if args.overlay:
                    for chain in CHAINS:
                        cv2.polylines(frame, [pixels[list(chain)]], False, (255, 255, 255), thickness + 2, cv2.LINE_AA)
                        cv2.polylines(frame, [pixels[list(chain)]], False, BLUE, thickness, cv2.LINE_AA)
                    for toe in (31, 32):
                        cv2.circle(frame, pixels[toe], thickness + 2, ORANGE, -1, cv2.LINE_AA)
                if args.right_arm:
                    draw_right_arm(frame, pixels, max(2, round(min(w, h) / 140)))
            panels = [skeleton_panel(motions[key][pos] if pos is not None else None, view, args.right_arm)
                      for key in PANEL_NAMES]
            footer = np.full((46, WIDTH*4, 3), 252, np.uint8)
            text = f'{frame_id/fps:0.2f} s     frame {frame_id}     |     orange: toe tips     |     line: y = 0'
            if not still and args.speed != 1.0:
                text += f'     |     {args.speed:g}x'
            if args.right_arm:
                text += '     |     purple: estimated right arm'
                if pos is not None:
                    text += f' (wrist visibility {visibility[pos,16]:.2f})'
            elif pos is not None:
                text += f'     |     toe visibility (L/R): {visibility[pos,31]:.2f} / {visibility[pos,32]:.2f}'
            cv2.putText(footer, text, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (64, 72, 77), 1, cv2.LINE_AA)
            sheet = np.vstack((header, np.hstack([fit_source(frame)] + panels), footer))
            if still:
                save_png(args.output, sheet)
                if args.panels_dir:
                    args.panels_dir.mkdir(parents=True, exist_ok=True)
                    save_png(args.panels_dir / 'source.png', frame)
                    for name, panel in zip(PANEL_NAMES, panels):
                        save_png(args.panels_dir / f'{name}.png', panel)
            else:
                writer.write(sheet)
    finally:
        cap.release()
        if writer is not None:
            writer.release()


if __name__ == '__main__':
    main()
