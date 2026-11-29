"""관절 추출에 사용한 두 쇼츠를 minami.mp4와 ava.mp4로 저장한다."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from pytubefix import YouTube


VIDEOS = {
    "minami.mp4": "https://www.youtube.com/watch?v=gkc_z7HdjTg",
    "ava.mp4": "https://www.youtube.com/watch?v=jeCyef6kc3w",
}


def download_video(url, destination):
    streams = YouTube(url).streams
    # itag 137: 1080p MP4, 영상 전용
    stream = streams.get_by_itag(137)
    if stream is None:
        stream = streams.filter(file_extension="mp4", progressive=True).get_highest_resolution()
    if stream is None:
        raise RuntimeError(f"MP4 스트림을 찾을 수 없습니다: {url}")

    expected_size = stream.filesize
    if destination.exists():
        if destination.stat().st_size == expected_size:
            print(f"기존 파일 사용: {destination}")
            return
        raise FileExistsError(f"같은 이름의 다른 파일이 있습니다. 다른 출력 폴더를 지정하세요: {destination}")

    with TemporaryDirectory(dir=destination.parent) as temp_dir:
        saved = Path(stream.download(output_path=temp_dir, filename=destination.name))
        if saved.stat().st_size != expected_size:
            raise IOError(f"다운로드한 영상 크기가 일치하지 않습니다: {destination.name}")
        saved.replace(destination)
    print(f"저장 완료: {destination} ({stream.resolution}, {stream.fps} fps)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("videos"), help="영상 저장 폴더")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, url in VIDEOS.items():
        download_video(url, args.output / filename)


if __name__ == "__main__":
    main()
