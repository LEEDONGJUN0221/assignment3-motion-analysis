"""한 영상의 BlazePose 관절을 추출하고 지면 보정 및 3프레임 평활화를 비교한다."""

import argparse
import csv
import json
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from p1_2_post_processing import LEFT_TOE, RIGHT_TOE, create_height_corrected_target, smooth_three_frames


LEFT_HIP, RIGHT_HIP = 23, 24
VISIBILITY_THRESHOLD = 0.5


def extract_3d_keypoints(video, start, stop, x_range):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"영상을 열 수 없습니다: {video}")

    rows = []
    image_xy = []
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        if not np.isfinite(fps) or fps <= 0:
            raise ValueError(f"영상의 FPS를 읽을 수 없습니다: {video}")
        source_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        first = round(start * fps)
        end = source_frames if stop is None else round(stop * fps)
        if not 0 <= first < end <= source_frames:
            raise ValueError("시작·끝 시간이 영상 길이를 벗어났습니다.")
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        left, right = (round(x * width) for x in x_range)
        if not 0 <= left < right <= width:
            raise ValueError("대상 인물의 가로 범위는 0부터 1 사이로 지정하세요.")
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        with mp.solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=2,
            smooth_landmarks=True,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        ) as pose:
            for frame in range(first, end):
                ok, bgr = cap.read()
                if not ok:
                    raise OSError(f"원본 영상의 {frame}번 프레임을 읽을 수 없습니다.")
                crop = bgr[:, left:right]
                result = pose.process(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
                if result.pose_world_landmarks:
                    for joint, lm in enumerate(result.pose_world_landmarks.landmark):
                        rows.append((frame, joint, lm.x, -lm.y, lm.z, lm.visibility))
                    image_xy.append([((left + lm.x * (right - left)) / width, lm.y)
                                     for lm in result.pose_landmarks.landmark])
    finally:
        cap.release()

    if not rows:
        raise ValueError(f"3D 관절이 검출된 프레임이 없습니다: {video}")
    return np.asarray(rows), np.asarray(image_xy), fps, first, end, source_frames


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="분석할 영상 파일")
    parser.add_argument("--output", type=Path, required=True, help="이 영상의 결과를 저장할 폴더")
    parser.add_argument("--start", type=float, default=0.0, help="원본에서 분석을 시작할 시간(초)")
    parser.add_argument("--stop", type=float, help="분석을 끝낼 시간(초, 해당 프레임 제외)")
    parser.add_argument("--x-range", type=float, nargs=2, default=(0, 1), metavar=("LEFT", "RIGHT"),
                        help="대상 인물이 움직이는 가로 범위(원본 너비의 비율)")
    args = parser.parse_args()

    table, image_xy, fps, first, end, source_frames = extract_3d_keypoints(
        args.video, args.start, args.stop, args.x_range)
    total = end - first
    grouped = table.reshape(-1, 33, 6)
    frames = grouped[:, 0, 0].astype(int)
    raw = grouped[:, :, 2:5]
    visibility = grouped[:, :, 5]
    ground = create_height_corrected_target(raw)
    smooth = create_height_corrected_target(smooth_three_frames(raw, frames))
    motions = {"raw": raw, "ground": ground, "smooth": smooth}

    visible = np.minimum(visibility[:, LEFT_TOE], visibility[:, RIGHT_TOE]) >= VISIBILITY_THRESHOLD
    consecutive = frames[2:] - frames[:-2] == 2
    valid_triples = consecutive & visible[:-2] & visible[1:-1] & visible[2:]
    summary = {
        "video": args.video.name,
        "fps": fps,
        "total_frames": total,
        "source_frames": source_frames,
        "first_frame": first,
        "end_frame_exclusive": end,
        "x_range": list(args.x_range),
        "detected_frames": len(frames),
        "detection_pct": 100 * len(frames) / total,
        "both_toes_visible_frames": int(visible.sum()),
        "both_toes_visible_pct": float(100 * visible.mean()),
        "valid_triples": int(valid_triples.sum()),
    }
    for name, seq in motions.items():
        summary[name] = summarize_foot_motion(seq, visible, valid_triples)

    args.output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output / "raw_keypoints.npz", data=table)
    np.savez_compressed(args.output / "motion.npz", **motions, frames=frames, visibility=visibility,
                        image_xy=image_xy, fps=fps, total_frames=source_frames, first_frame=first,
                        end_frame_exclusive=end)
    write_frame_csv(args.output / "frames.csv", frames, fps, visibility, motions)
    report = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
    (args.output / "summary.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
