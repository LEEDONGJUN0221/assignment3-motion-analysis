# Assignment 3 · 리센느 안무 영상의 3D 모션 데이터 후처리

리센느 공식 쇼츠 두 편에서 BlazePose로 한 사람의 3D 키포인트 33개를 추출했다. 발끝을 바닥에 맞추는 높이 보정과, 좌표의 흔들림을 줄이기 위한 3프레임 이동평균을 비교했다.

## 영상과 분석 구간

두 영상 모두 머리부터 발끝까지 보이고 발 주변의 바닥을 확인할 수 있는 구간을 골랐다. 두 사람이 함께 나오므로 화면 높이는 그대로 두고, 분석할 사람이 움직이는 가로 범위만 지정했다. 표의 좌우는 영상을 보는 사람을 기준으로 한다.

| 공식 쇼츠 | 분석 대상 | 원본 영상의 시간 | 자세 검출 / 전체 | 양쪽 발끝 가시성 ≥ 0.5 |
|---|---|---:|---:|---:|
| [Runaway](https://www.youtube.com/shorts/GwgrFVxXHZU) | 리브·메이 중 왼쪽 흰 셔츠 | 7.50~12.20초 | 141 / 141 | 141 (100.0%) |
| [LOVE ATTACK](https://www.youtube.com/shorts/I2l09NXd4Ec) | 원이·리브 중 오른쪽 흰 상의 | 0.00~10.50초 | 315 / 315 | 276 (87.6%) |

발끝 가시성은 모델이 각 발끝을 영상에서 얼마나 뚜렷하게 볼 수 있다고 판단했는지 나타내는 점수다. 마지막 열에는 자세를 검출한 프레임 중 양쪽 발끝 점수가 모두 0.5 이상인 프레임의 수와 비율을 적었다.

## 높이 보정과 이동평균

추출한 3D 좌표의 원점은 양쪽 골반의 중간이다. 사람이 바닥을 딛고 서 있어도 발끝의 높이는 음수로 나타난다. 분석 구간 전체에서 낮은 쪽 발끝의 평균 높이는 Runaway에서 −84.8cm, LOVE ATTACK에서 −86.4cm였다.

1. **높이 보정(Height Adjustment)**. 11주차 실습 코드 `p1_2_post_processing.py`의 방법을 적용했다. 프레임마다 더 낮은 쪽 발끝의 높이를 모든 키포인트의 y좌표에서 빼고, 남은 음수는 0으로 처리했다.
2. **3프레임 이동평균**. 각 키포인트의 x, y, z좌표를 앞·현재·뒤 세 프레임에 걸쳐 평균한 다음 같은 높이 보정을 적용했다. 앞이나 뒤에 연속된 프레임이 없으면 현재 좌표를 그대로 썼다.
3. **동작 시각화**. 원본 영상에 2D 키포인트를 겹쳐 표시하고 같은 프레임의 3D 골격을 추출 직후, 높이 보정 후, 이동평균과 높이 보정 후의 순서로 비교했다. Viser에서는 세 골격을 돌려 보거나 한 프레임씩 이동할 수 있다.

## 보정 전후 결과

높이 보정 후에는 두 영상 모두 낮은 쪽 발끝의 높이가 매 프레임 0cm였다. 양발이 동시에 뜨는 동작에서도 한쪽 발끝이 0cm에 놓이므로 실제 바닥 접촉 여부는 원본 영상으로 확인해야 한다.

좌우 발끝의 높이 차를 매 프레임 구했다. 그 차이가 앞뒤 두 프레임의 평균에서 얼마나 벗어나는지 절댓값으로 계산한 뒤, 분석 구간 전체에서 평균했다. 연속된 세 프레임 모두에서 양쪽 발끝의 가시성이 0.5 이상인 경우만 집계했다.

| 영상 | 분석 구간 수 | 높이 보정 후 | 이동평균 후 높이 보정 | 감소율 |
|---|---:|---:|---:|---:|
| Runaway | 139 | 0.81cm | 0.48cm | 41.1% |
| LOVE ATTACK | 272 | 0.11cm | 0.05cm | 56.8% |

두 영상 모두 이동평균을 적용한 뒤 한 프레임에서 갑자기 변하는 폭이 줄었다. Runaway 8.51초에는 왼발을 딛고 오른발을 든다. 오른발끝 높이는 보정 후 31.5cm였고, 이동평균을 추가하면 29.1cm로 낮아졌다. 이처럼 발을 빨리 들어 올리는 순간에는 움직임의 크기도 줄어든다. LOVE ATTACK 5.41초에는 두 발을 나란히 딛고 있지만 모델이 추정한 오른발끝은 높이 보정 후 5.1cm였다.

## Miniconda에서 실행

Windows의 Anaconda Prompt에서 저장소 폴더로 이동한다. 처음 실행할 때는 아래 명령으로 환경을 만든다. 이미 `motion_pose` 환경이 있으면 첫 줄 대신 `conda env update -n motion_pose -f environment.yml`을 실행한다.

```bat
conda env create -f environment.yml
conda activate motion_pose
python download_videos.py --output videos
python motion_compare.py videos/runaway.mp4 --start 7.50 --stop 12.20 --x-range 0 0.59 --output results/runaway
python motion_compare.py videos/love_attack.mp4 --start 0.00 --stop 10.50 --x-range 0.46 1 --output results/love_attack
```

`--start`와 `--stop`은 원본 영상의 시간(초)이고, 끝 프레임은 제외한다. `--x-range`는 원본 너비를 1로 놓았을 때의 왼쪽·오른쪽 경계다. 두 영상과 BlazePose 모델을 처음 내려받을 때는 인터넷 연결이 필요하다.

실행 결과는 영상별로 `results` 아래에 저장된다. `raw_keypoints.npz`에는 추출한 관절 좌표, `motion.npz`에는 세 단계의 좌표가 들어 있다. `frames.csv`에서 프레임별 발끝과 골반 높이를, `summary.json`에서 검출 수와 보정 전후 평균을 확인할 수 있다.

## 원본 영상과 3D 골격 비교

보고서에 실린 두 장면을 PNG로 저장하고, 분석한 구간을 원래 속도의 MP4로 재생할 수 있다. 보라색 선은 인물의 오른팔, 주황색 점은 양쪽 발끝이다.

```bat
python visualize_motion.py videos/runaway.mp4 results/runaway/motion.npz --time 8.51 --overlay --right-arm --output demos/runaway.png
python visualize_motion.py videos/love_attack.mp4 results/love_attack/motion.npz --time 5.41 --overlay --right-arm --output demos/love_attack.png
python visualize_motion.py videos/runaway.mp4 results/runaway/motion.npz --start 7.50 --duration 4.70 --overlay --right-arm --output demos/runaway.mp4
python visualize_motion.py videos/love_attack.mp4 results/love_attack/motion.npz --start 0 --duration 10.50 --overlay --right-arm --output demos/love_attack.mp4
```

Viser에서 Runaway의 8.51초 장면부터 확인하려면 다음 명령을 실행하고 브라우저에서 `http://127.0.0.1:8080`을 연다. 마우스로 시점을 돌리거나 프레임을 바꿔 세 골격을 비교할 수 있다. 종료할 때는 Anaconda Prompt에서 `Ctrl+C`를 누른다.

```bat
python view_3d.py results/runaway/motion.npz --frame 255
```
