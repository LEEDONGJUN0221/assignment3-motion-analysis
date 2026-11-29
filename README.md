# Assignment 3 · 〈LOVE ATTACK〉 3D 모션 데이터 후처리

리센느 미나미의 공식 쇼츠와 Ava의 커버 영상에서 BlazePose로 33개 관절을 추출했다. 수업에서 배포한 `p1_create_raw_keypoints.py`의 추출 설정과 `p1_2_post_processing.py`의 발끝 높이 보정을 사용했다. 수업의 Viser 예제를 참고해 골격을 연결하고, 3프레임 이동평균을 적용했을 때 발끝의 움직임이 어떻게 달라지는지 비교했다.

| 영상 | 원본 파일 이름 | 프레임 수 |
|---|---|---:|
| [미나미 공식 쇼츠](https://www.youtube.com/shorts/gkc_z7HdjTg) | `minami.mp4` | 704 |
| [Ava 1인 커버](https://www.youtube.com/shorts/jeCyef6kc3w) | `ava.mp4` | 1,128 |

## 실행

Windows의 Anaconda Prompt에서 이 저장소 폴더로 이동한 뒤 실행한다. 이미 `motion_pose` 환경을 만들었다면 두 번째 줄부터 실행한다.

```bat
conda env create -f environment.yml
conda activate motion_pose
python download_videos.py --output videos
python motion_compare.py videos/minami.mp4 --output results/minami
python motion_compare.py videos/ava.mp4 --output results/ava
```

영상 다운로드와 첫 실행 시의 BlazePose 모델 다운로드에는 인터넷 연결이 필요하다. 영상 파일이 있다면 `videos` 폴더에 위 이름으로 저장하고 다운로드 단계를 건너뛴다.

## 보고서 장면 재현

첫 명령은 미나미의 9.90초 장면을 PNG로 저장한다. 보라색 선은 모델이 추정한 오른팔이다. 다음 두 명령은 원영상과 세 골격(추출 직후, 지면 보정, 이동평균 후 지면 보정)을 같은 시점에 맞춰 비교 영상으로 저장한다.

```bat
python visualize_motion.py videos/minami.mp4 results/minami/motion.npz --time 9.90 --right-arm --output demos/minami_297.png
python visualize_motion.py videos/minami.mp4 results/minami/motion.npz --start 8.5 --duration 4 --right-arm --output demos/minami.mp4
python visualize_motion.py videos/ava.mp4 results/ava/motion.npz --start 16 --duration 7 --output demos/ava.mp4
```

각 영상의 결과 폴더에는 배포 코드 형식의 원본 관절 좌표(`raw_keypoints.npz`), 시각화용 좌표(`motion.npz`), 프레임별 발끝·골반 높이(`frames.csv`), 영상별 집계(`summary.json`)가 생성된다.
