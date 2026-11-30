"""안무 영상을 내려받고 BlazePose로 3D 키포인트를 추출한다."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import mediapipe as mp
import numpy as np
from pytubefix import YouTube


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RAW_VIDEO_DIR = DATA_DIR / "raw_videos"
RAW_KEYPOINT_DIR = DATA_DIR / "raw_keypoints"

# [1] 공식 쇼츠 두 편의 분석 시간과 출연자 한 명이 움직이는 가로 범위를 정하고, 저장된 영상은 다시 사용했다.
VIDEOS = [
    {"name": "runaway", "url": "https://www.youtube.com/watch?v=GwgrFVxXHZU",
     "start": 7.50, "stop": 12.20, "x_range": (0.0, 0.59), "sample_frame": 255},
    {"name": "love_attack", "url": "https://www.youtube.com/watch?v=I2l09NXd4Ec",
     "start": 0.00, "stop": 10.50, "x_range": (0.46, 1.0), "sample_frame": 162},
]


def download_youtube(url, dir_path=RAW_VIDEO_DIR, name=None):
    directory = Path(dir_path)
    directory.mkdir(parents=True, exist_ok=True)
    if name is None:
        name = YouTube(url).title.replace(" ", "_").replace("/", "_")
    video_path = directory / f"{name}.mp4"
    if video_path.is_file():
        print(f"기존 영상 사용: {video_path}")
        return video_path, name

    streams = YouTube(url).streams
    stream = streams.get_by_itag(137)
    if stream is None:
        stream = streams.filter(file_extension="mp4", progressive=True).get_highest_resolution()
    if stream is None:
        raise RuntimeError(f"MP4 영상을 찾을 수 없습니다: {url}")
    with TemporaryDirectory(dir=directory) as temporary:
        saved = Path(stream.download(output_path=temporary, filename=video_path.name))
        if saved.stat().st_size != stream.filesize:
            raise OSError(f"영상 다운로드가 완료되지 않았습니다: {name}")
        saved.replace(video_path)
    return video_path, name


def extract_3d_keypoints(video_path, dir_path=RAW_KEYPOINT_DIR, name="Data", *,
                         start=0.0, stop=None, x_range=(0.0, 1.0), sample_frame=None):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise OSError(f"영상을 열 수 없습니다: {video_path}")

    pose_rows = []
    image_xy = []
    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        if not np.isfinite(fps) or fps <= 0:
            raise ValueError(f"영상의 FPS를 읽을 수 없습니다: {video_path}")
        first = round(start * fps)
        end = total_frames if stop is None else round(stop * fps)
        if not 0 <= first < end <= total_frames:
            raise ValueError("분석 시간이 영상 범위를 벗어났습니다.")
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        left, right = (round(value * width) for value in x_range)
        if not 0 <= left < right <= width:
            raise ValueError("가로 범위는 0부터 1 사이로 지정하세요.")
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)

        with mp.solutions.pose.Pose(
            static_image_mode=False, model_complexity=2, smooth_landmarks=True,
            enable_segmentation=False, min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        ) as pose_model:
            for frame_idx in range(first, end):
                ret, frame = cap.read()
                if not ret:
                    raise OSError(f"원본의 {frame_idx}번 프레임을 읽을 수 없습니다.")
                rgb = cv2.cvtColor(frame[:, left:right], cv2.COLOR_BGR2RGB)
                res = pose_model.process(rgb)
                if res.pose_world_landmarks:
                    for i, lm in enumerate(res.pose_world_landmarks.landmark):
                        pose_rows.append([frame_idx, i, lm.x, -lm.y, lm.z, lm.visibility])
                    # [2] 원본 영상 위에서 관절 위치를 확인할 수 있도록 2D 좌표와 원본 프레임 정보를 함께 저장했다.
                    image_xy.append([((left + lm.x * (right - left)) / width, lm.y)
                                     for lm in res.pose_landmarks.landmark])
    finally:
        cap.release()

    if not pose_rows:
        raise ValueError(f"검출된 자세가 없습니다: {video_path}")
    if sample_frame is None:
        sample_frame = pose_rows[0][0]
    directory = Path(dir_path)
    directory.mkdir(parents=True, exist_ok=True)
    out_path = directory / f"{name}.npz"
    with TemporaryDirectory(dir=directory) as temporary:
        saved = Path(temporary) / out_path.name
        np.savez_compressed(saved, data=np.asarray(pose_rows), image_xy=np.asarray(image_xy),
                            fps=fps, first_frame=first, end_frame_exclusive=end,
                            total_frames=total_frames, x_range=x_range, sample_frame=sample_frame)
        saved.replace(out_path)
    print(f"3D 키포인트 저장: {out_path}")
    return out_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="영상과 키포인트를 저장할 폴더")
    args = parser.parse_args()
    for video in VIDEOS:
        video_path, name = download_youtube(video["url"], args.data_dir / "raw_videos", video["name"])
        extract_3d_keypoints(video_path, args.data_dir / "raw_keypoints", name,
                             start=video["start"], stop=video["stop"], x_range=video["x_range"],
                             sample_frame=video["sample_frame"])


if __name__ == "__main__":
    main()
