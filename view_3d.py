"""Viser에서 같은 프레임의 원본 키포인트와 두 가지 후처리 결과를 비교한다."""

import argparse
import time
from pathlib import Path

import numpy as np
import viser


CONNECTIONS = np.array([
    (7, 8), (7, 11), (8, 12), (11, 12), (11, 23), (12, 24), (23, 24),
    (11, 13), (13, 15), (12, 14), (14, 16), (23, 25), (25, 27),
    (24, 26), (26, 28), (27, 29), (29, 31), (28, 30), (30, 32),
])
STAGES = (('raw', '추출 직후'), ('ground', '높이 보정'), ('smooth', '이동평균 후 높이 보정'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('motion', type=Path, help='motion_compare.py에서 저장한 motion.npz')
    parser.add_argument('--frame', type=int, help='처음 표시할 원본 프레임 번호')
    parser.add_argument('--port', type=int, default=8080)
    args = parser.parse_args()

    with np.load(args.motion) as data:
        sequences = {key: data[key] for key, _ in STAGES}
        frame_index = {int(frame): i for i, frame in enumerate(data['frames'])}
        total = int(data['total_frames'])
        first = int(data['first_frame']) if 'first_frame' in data else 0
        end = int(data['end_frame_exclusive']) if 'end_frame_exclusive' in data else total
        fps = float(data['fps'])
    initial = first if args.frame is None else args.frame
    if not first <= initial < end:
        parser.error(f'프레임 번호는 {first}부터 {end - 1}까지다.')

    server = viser.ViserServer(host='127.0.0.1', port=args.port, label='3D 모션 비교')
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
                    info.content = f'{current / fps:.2f}초 · {current}번 프레임{status}'
                previous = current
            time.sleep(1 / fps)
            if play.value and end - first > 1:
                frame.value = first + (int(frame.value) + 1 - first) % (end - first)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == '__main__':
    main()
