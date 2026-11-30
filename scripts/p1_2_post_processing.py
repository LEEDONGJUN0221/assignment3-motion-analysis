"""추출한 관절 좌표의 높이를 보정하고 세 단계의 동작을 비교한다."""

import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import numpy as np
import viser
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent.parent
LEFT_TOE, RIGHT_TOE = 31, 32
LEFT_HIP, RIGHT_HIP = 23, 24
VISIBILITY_THRESHOLD = 0.5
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
CONNECTIONS = np.array([
    (7, 8), (7, 11), (8, 12), (11, 12), (11, 23), (12, 24), (23, 24),
    (11, 13), (13, 15), (12, 14), (14, 16), (23, 25), (25, 27),
    (24, 26), (26, 28), (27, 29), (29, 31), (28, 30), (30, 32),
])
STAGES = (('raw', '추출 직후'), ('ground', '높이 보정'), ('smooth', '이동평균 후 높이 보정'))


def load_raw_keypoints(npz_path, *, return_info=False):
    with np.load(npz_path) as archive:
        table = archive['data']
        video_info = {key: archive[key] for key in archive.files if key != 'data'} if return_info else {}
    if table.ndim != 2 or table.shape[1] != 6 or not len(table) or len(table) % 33:
        raise ValueError(f"키포인트의 여섯 열과 프레임당 관절 수를 확인하세요: {npz_path}")
    rows = table[np.lexsort((table[:, 1], table[:, 0]))].reshape(-1, 33, 6)
    frames = rows[:, 0, 0].astype(int)
    if not ((rows[:, :, 0] == frames[:, None]).all() and
            (rows[:, :, 1] == np.arange(33)).all() and (np.diff(frames) > 0).all()):
        raise ValueError(f"프레임 번호 또는 관절 번호가 일치하지 않습니다: {npz_path}")
    raw_seq = rows[:, :, 2:5]
    if return_info:
        return raw_seq, frames, rows[:, :, 5], video_info
    return raw_seq


def create_height_corrected_target(raw_seq):
    seq = raw_seq.copy()
    foot_y = np.minimum(seq[:, LEFT_TOE, 1], seq[:, RIGHT_TOE, 1])
    frame_ground = foot_y[:, None]
    seq[:, :, 1] -= frame_ground
    seq[:, :, 1] = np.maximum(seq[:, :, 1], 0)
    return seq


def export_unity_csv(motion, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['frame', 'landmark', 'x', 'y', 'z', 'visibility'])
        for t, pose in enumerate(motion):
            for landmark, (x, y, z) in enumerate(pose):
                writer.writerow([t, landmark, x, y, z, 1.0])


# [3] 한 프레임 사이의 발끝 높이 변화를 줄이기 위해 연속된 세 프레임의 관절 좌표를 평균했다.
def smooth_three_frames(raw, frames):
    filtered = raw.copy()
    for t in range(1, len(frames) - 1):
        if frames[t + 1] - frames[t - 1] == 2:
            filtered[t] = raw[t - 1:t + 2].mean(axis=0)
    return filtered


def summarize_foot_motion(seq, visible, valid_triples):
    left = seq[:, LEFT_TOE, 1]
    right = seq[:, RIGHT_TOE, 1]
    gap = left - right
    deviation = np.abs(gap[1:-1] - (gap[:-2] + gap[2:]) / 2)
    return {
        "mean_lower_toe_y_m": float(np.minimum(left, right).mean()),
        "toe_gap_deviation_cm": float(100 * deviation[valid_triples].mean())
        if valid_triples.any() else None,
        "toe_gap_p95_cm": float(100 * np.percentile(np.abs(gap[visible]), 95))
        if visible.any() else None,
    }


def write_frame_csv(path, frames, fps, visibility, motions):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        columns = ["frame", "time_s", "left_toe_visibility", "right_toe_visibility"]
        for name in motions:
            columns.extend([f"{name}_{part}_y_m" for part in ("left_toe", "right_toe", "lower_toe", "hip_mid")])
        writer.writerow(columns)
        for t, frame in enumerate(frames):
            row = [int(frame), frame / fps, visibility[t, LEFT_TOE], visibility[t, RIGHT_TOE]]
            for seq in motions.values():
                left, right = seq[t, [LEFT_TOE, RIGHT_TOE], 1]
                hip_mid = seq[t, [LEFT_HIP, RIGHT_HIP], 1].mean()
                row.extend([left, right, min(left, right), hip_mid])
            writer.writerow(row)


def save_comparison_results(name, data_dir, demo_dir, motions, frames, visibility, info):
    out = data_dir / 'processed'

    visible = visibility[:, [LEFT_TOE, RIGHT_TOE]].min(axis=1) >= VISIBILITY_THRESHOLD
    consecutive = frames[2:] - frames[:-2] == 2
    valid_triples = consecutive & visible[:-2] & visible[1:-1] & visible[2:]
    summary = {
        'video': name + '.mp4',
        'detected_frames': len(frames),
        'both_toes_visible_frames': int(visible.sum()),
        'both_toes_visible_pct': float(100 * visible.mean()),
        'valid_triples': int(valid_triples.sum()),
    }
    for stage, seq in motions.items():
        summary[stage] = summarize_foot_motion(seq, visible, valid_triples)

    # [4] 원본 영상과 세 골격을 같은 프레임에서 비교하고, 발끝 높이의 변화를 수치로 기록했다.
    np.savez_compressed(out / f'{name}_motion.npz', **motions, frames=frames, visibility=visibility, **info)
    if 'fps' in info:
        first = int(info['first_frame'])
        end = int(info['end_frame_exclusive'])
        fps = float(info['fps'])
        summary.update(fps=fps, total_frames=end-first, source_frames=int(info['total_frames']),
                       first_frame=first, end_frame_exclusive=end, x_range=info['x_range'].tolist(),
                       detection_pct=100 * len(frames) / (end-first))
        write_frame_csv(out / f'{name}_frames.csv', frames, fps, visibility, motions)
        video = data_dir / 'raw_videos' / (name + '.mp4')
        if video.is_file():
            save_comparison(video, demo_dir, motions, frames, visibility, info)
    with (out / f'{name}_summary.json').open('w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    print(f'{name}: {len(frames)}프레임, 보정 결과 저장: {out}')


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


def skeleton_panel(points, view):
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


def headings():
    header = Image.new("RGB", (WIDTH * 4, 50), "white")
    draw = ImageDraw.Draw(header)
    try:
        font = ImageFont.truetype("malgun.ttf", 22)
        labels = ["원본 영상 · 2D 키포인트"] + [label for _, label in STAGES]
    except OSError:
        font = ImageFont.truetype("DejaVuSans.ttf", 20)
        labels = ("Video + 2D keypoints", "Raw", "Ground corrected", "3-frame mean + ground")
    for column, label in enumerate(labels):
        draw.text(((column + 0.5) * WIDTH, 25), label, fill="#233e50", font=font, anchor="mm")
    return cv2.cvtColor(np.asarray(header), cv2.COLOR_RGB2BGR)


def save_png(path, frame):
    ok, encoded = cv2.imencode('.png', frame)
    if not ok:
        raise OSError(f"PNG 인코딩 실패: {path}")
    encoded.tofile(str(path))


def save_comparison(video, demo_dir, motions, frames, visibility, info):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened() or round(cap.get(cv2.CAP_PROP_FRAME_COUNT)) != int(info['total_frames']):
        cap.release()
        raise ValueError(f'추출에 사용한 원본 영상인지 확인하세요: {video}')
    fps = float(info['fps'])
    first, end = int(info['first_frame']), int(info['end_frame_exclusive'])
    sample = int(info['sample_frame'])
    indices = {int(frame): i for i, frame in enumerate(frames)}
    demo_dir.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(demo_dir / (video.stem + '.mp4')), cv2.VideoWriter_fourcc(*'mp4v'),
                             fps, (WIDTH * 4, HEIGHT + 96))
    try:
        if not writer.isOpened():
            raise OSError('비교 영상을 저장할 수 없습니다.')
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        view = camera(motions)
        header = headings()
        for frame in range(first, end):
            ok, image = cap.read()
            if not ok:
                raise OSError(f'원본 영상의 {frame}번 프레임을 읽을 수 없습니다.')
            i = indices.get(frame)
            if i is not None:
                h, w = image.shape[:2]
                pixels = np.rint(info['image_xy'][i] * [w, h]).astype(np.int32)
                thickness = max(2, round(min(w, h) / 260))
                for chain in CHAINS:
                    cv2.polylines(image, [pixels[list(chain)]], False, (255, 255, 255), thickness+2, cv2.LINE_AA)
                    cv2.polylines(image, [pixels[list(chain)]], False, BLUE, thickness, cv2.LINE_AA)
                for toe in (LEFT_TOE, RIGHT_TOE):
                    cv2.circle(image, pixels[toe], thickness+2, ORANGE, -1, cv2.LINE_AA)
                draw_right_arm(image, pixels, max(2, round(min(w, h) / 140)))
            panels = [fit_source(image)]
            for stage in PANEL_NAMES:
                points = motions[stage][i] if i is not None else None
                panels.append(skeleton_panel(points, view))
            footer = np.full((46, WIDTH * 4, 3), 252, np.uint8)
            label = (f'Source: {frame/fps:.2f} s, frame {frame}    |    orange: toe tips'
                     '    |    line: y = 0    |    purple: right arm')
            if i is not None:
                left, right = visibility[i, [LEFT_TOE, RIGHT_TOE]]
                label += f'    |    toe visibility (L/R): {left:.2f} / {right:.2f}'
            cv2.putText(footer, label, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (64, 72, 77), 1, cv2.LINE_AA)
            sheet = np.vstack((header, np.hstack(panels), footer))
            writer.write(sheet)
            if frame == sample:
                save_png(demo_dir / (video.stem + '.png'), sheet)
    finally:
        cap.release()
        writer.release()


def play_comparison(path, initial_frame, port):
    with np.load(path) as data:
        sequences = {key: data[key] for key, _ in STAGES}
        frame_index = {int(frame): i for i, frame in enumerate(data['frames'])}
        first = int(data['first_frame']) if 'first_frame' in data else min(frame_index)
        end = int(data['end_frame_exclusive']) if 'end_frame_exclusive' in data else max(frame_index) + 1
        fps = float(data['fps']) if 'fps' in data else None
    initial = first if initial_frame is None else initial_frame
    if not first <= initial < end:
        raise ValueError(f'프레임 번호는 {first}부터 {end-1}까지다.')

    server = viser.ViserServer(host='127.0.0.1', port=port, label='3D 모션 비교')
    server.scene.set_up_direction('+y')
    server.initial_camera.position = (0.15, 0.85, 5.2)
    server.initial_camera.look_at = (0, 0.4, 0)
    server.initial_camera.fov = np.deg2rad(43)
    server.gui.configure_theme(control_layout='floating', control_width='small', show_share_button=False)
    server.scene.add_grid('/floor', width=5.8, height=2, plane='xz', cell_size=0.25, section_size=1)
    server.gui.add_markdown('격자는 높이 0m, 보라색 선은 오른팔, 주황색 점은 양쪽 발끝이다.')
    frame = server.gui.add_slider('원본 프레임', first, max(first + 1, end - 1), 1, initial, disabled=end - first == 1)
    play = server.gui.add_checkbox('재생', False)
    info = server.gui.add_markdown('')

    joint_colors = np.tile(np.uint8([45, 105, 163]), (33, 1))
    joint_colors[[31, 32]] = [244, 137, 38]
    line_colors = np.tile(np.uint8([40, 108, 158]), (len(CONNECTIONS), 2, 1))
    line_colors[np.isin(CONNECTIONS[:, 1], [14, 16])] = [157, 49, 191]
    handles = {}
    for column, (key, label) in enumerate(STAGES):
        shift = ((column - 1) * 1.65, 0, 0)
        server.scene.add_label(f'/{key}/title', label, position=(shift[0], 2.0, 0), anchor='center-center')
        joints = server.scene.add_point_cloud(f'/{key}/joints', sequences[key][0], joint_colors,
                                              point_size=0.032, point_shape='circle', position=shift)
        bones = server.scene.add_line_segments(f'/{key}/bones', sequences[key][0][CONNECTIONS], line_colors,
                                               thickness=0.018, position=shift)
        handles[key] = joints, bones

    previous = None
    try:
        while True:
            current = int(frame.value)
            if current != previous:
                row = frame_index.get(current)
                with server.atomic():
                    for key, (joints, bones) in handles.items():
                        joints.visible = bones.visible = row is not None
                        if row is not None:
                            points = sequences[key][row]
                            joints.points = points
                            bones.points = points[CONNECTIONS]
                    status = ' · 자세 미검출' if row is None else ''
                    stamp = f'{current / fps:.2f}초 · ' if fps else ''
                    info.content = f'{stamp}{current}번 프레임{status}'
                previous = current
            time.sleep(1 / (fps or 60))
            if play.value and end - first > 1:
                frame.value = first + (int(frame.value) + 1 - first) % (end - first)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT/'data')
    parser.add_argument('--demo-dir', type=Path, default=ROOT/'demos')
    parser.add_argument('--view', metavar='NAME', help='저장된 영상 이름으로 Viser 열기')
    parser.add_argument('--frame', type=int, help='Viser에서 처음 볼 원본 프레임 번호')
    parser.add_argument('--port', type=int, default=8080)
    args = parser.parse_args()
    if args.view:
        path = args.data_dir / 'processed' / f'{args.view}_motion.npz'
        if not path.is_file():
            parser.error(f'먼저 후처리 결과를 생성하세요: {path}')
        play_comparison(path, args.frame, args.port)
        return
    paths = sorted((args.data_dir / 'raw_keypoints').glob('*.npz'))
    if not paths:
        parser.error('raw_keypoints 폴더가 비어 있습니다. p1_create_raw_keypoints.py를 먼저 실행하세요.')
    out = args.data_dir / 'processed'
    out.mkdir(parents=True, exist_ok=True)
    for path in paths:
        name = path.stem
        raw_seq, frames, visibility, info = load_raw_keypoints(path, return_info=True)
        target_seq = create_height_corrected_target(raw_seq)
        np.save(out / f'{name}_raw.npy', raw_seq)
        np.save(out / f'{name}_target.npy', target_seq)
        export_unity_csv(target_seq, out / f'{name}_target.csv')

        smoothed_seq = smooth_three_frames(raw_seq, frames)
        smooth_target = create_height_corrected_target(smoothed_seq)
        motions = {'raw': raw_seq, 'ground': target_seq, 'smooth': smooth_target}
        save_comparison_results(name, args.data_dir, args.demo_dir, motions, frames, visibility, info)


if __name__ == '__main__':
    main()
