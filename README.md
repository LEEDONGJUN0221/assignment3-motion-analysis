# Assignment 3 · 〈LOVE ATTACK〉 안무 영상의 3D 모션 데이터 후처리

세원과 Ava의 〈LOVE ATTACK〉 커버 영상에서 BlazePose로 3D 키포인트(관절 좌표) 33개를 추출했다. 11주차 강의안 61~64쪽의 높이 보정 방식을 적용하고, 3프레임 이동평균을 추가했을 때 발을 드는 동작이 어떻게 달라지는지 비교했다.

## 영상 선택과 자세 확인

처음 검토한 미나미 영상에서는 머리 뒤로 올린 오른팔을 여러 프레임에서 아래로 추정했다. 다시 검출해도 팔이 원본 영상과 맞지 않아 세원의 전신 영상으로 교체했다. 최종 비교 장면은 원본 영상에 어깨·팔꿈치·손목을 표시해 앞뒤 프레임과 함께 확인했다.

| 영상 | 입력 파일 | 자세 검출 / 전체 프레임 | 양쪽 발끝의 가시성 점수가 모두 0.5 이상인 프레임 |
|---|---|---:|---:|
| [세원 안무 커버](https://www.youtube.com/shorts/pt8DVVuRips) | `sewon.mp4` | 684 / 684 | 677 (99.0%) |
| [Ava 안무 커버](https://www.youtube.com/shorts/jeCyef6kc3w) | `ava.mp4` | 1,128 / 1,128 | 1,037 (91.9%) |

세원 영상의 15.89~17.57초(475~525번 프레임)를 원본과 한 장씩 대조했다. 51장 모두 오른손목이 오른쪽 어깨보다 위에 있었고, 원본에 겹쳐 그린 2D 키포인트와 3D 좌표에서도 같은 방향을 확인했다. 15.93초 장면에서 모델이 추정한 손목은 어깨보다 39.5cm 높았다. 양손이 겹친 순간의 정확한 깊이는 원본만으로 알 수 없다.

## 높이 보정과 이동평균

`motion_compare.py`는 실습 코드 `p1_create_raw_keypoints.py`와 같은 설정으로 관절 좌표를 추출한다. 추출한 좌표는 골반이 기준이라 서 있는 장면에서도 발끝 높이가 음수로 나타난다.

- **높이 보정(Height Adjustment)** · 실습 코드 `p1_2_post_processing.py`의 방법을 사용했다. 프레임마다 더 낮은 쪽 발끝의 높이를 모든 관절의 y좌표에서 빼고, 남은 음수는 0으로 처리했다.
- **3프레임 이동평균** · 같은 파일에 이동평균 함수를 추가했다. 각 관절의 좌표를 앞뒤 한 프레임씩 포함해 평균한 뒤 높이를 보정했다. 앞뒤 프레임 중 하나라도 좌표가 없으면 현재 좌표를 그대로 사용했다.
- **비교 시각화** · 원본 영상 위에 2D 키포인트를 표시하고, 같은 시점의 3D 골격을 추출 직후·높이 보정 후·이동평균 후 높이 보정의 세 단계로 나란히 그렸다. Viser에서는 같은 세 골격을 회전시키며 볼 수 있다. 보라색 선은 인물의 오른팔, 주황색 점은 양쪽 발끝이다.

## 보정 전후 결과

Ava 영상 22.70초에는 오른발을 딛고 왼발을 들어 올린다. 추출 직후 오른발끝의 높이는 −88.6cm였다. 높이 보정 후 오른발끝은 0cm, 왼발끝은 38.5cm가 됐다. 이동평균을 추가하자 같은 프레임의 왼발끝은 34.8cm로 낮아졌다.

두 영상 전체에서는 좌우 발끝의 높이 차가 갑자기 달라지는 정도를 비교했다. 프레임마다 왼발끝 높이에서 오른발끝 높이를 뺀 뒤, 그 값이 앞뒤 두 프레임의 평균에서 얼마나 벗어났는지 구했다. 아래 표는 그 차이의 절댓값을 평균한 결과다. 연속된 세 프레임에서 양쪽 발끝의 가시성 점수(`visibility`)가 모두 0.5 이상인 구간만 포함했다.

| 영상 | 분석 구간 수 | 높이 보정 후 | 이동평균 후 높이 보정 | 감소율 |
|---|---:|---:|---:|---:|
| 세원 | 673 | 0.41cm | 0.21cm | 48.2% |
| Ava | 1,013 | 0.50cm | 0.24cm | 52.4% |

두 영상 모두 이동평균을 적용하자 발끝 높이 차의 변동이 절반가량 줄었다. Ava의 22.70초 장면처럼 빠르게 들어 올린 발도 낮게 나타날 수 있다. 또한 두 발이 모두 공중에 떠 있어도 높이 보정은 낮은 쪽 발끝을 0cm에 놓으므로, 실제로 바닥을 딛고 있는지는 영상과 함께 확인해야 한다.

## Miniconda에서 실행

Windows의 Anaconda Prompt에서 저장소 폴더로 이동해 실행한다. 기존에 만든 `motion_pose` 환경이 있으면 `conda env update -n motion_pose -f environment.yml`로 Viser를 포함한 의존성을 맞춘 뒤 활성화한다.

```bat
conda env create -f environment.yml
conda activate motion_pose
python download_videos.py --output videos
python motion_compare.py videos/sewon.mp4 --output results/sewon
python motion_compare.py videos/ava.mp4 --output results/ava
```

영상과 BlazePose 모델을 처음 내려받을 때는 인터넷 연결이 필요하다. 영상을 갖고 있다면 위 표의 파일 이름으로 `videos` 폴더에 넣고 다운로드 단계를 건너뛴다. 결과는 영상별로 `raw_keypoints.npz`(추출한 좌표), `motion.npz`(세 단계의 좌표), `frames.csv`(프레임별 발끝·골반 높이), `summary.json`(전체 집계)에 저장된다.

## 보고서 장면 재현

다음 명령으로 보고서의 대표 장면 두 개를 PNG로 저장한다. 이어지는 두 명령은 같은 장면의 앞뒤를 원래 속도의 ¼로 재생하는 비교 영상을 만든다.

```bat
python visualize_motion.py videos/sewon.mp4 results/sewon/motion.npz --time 15.93 --overlay --right-arm --output demos/sewon_476.png
python visualize_motion.py videos/ava.mp4 results/ava/motion.npz --time 22.70 --overlay --right-arm --output demos/ava_681.png
python visualize_motion.py videos/sewon.mp4 results/sewon/motion.npz --start 15.40 --duration 2.25 --speed 0.25 --overlay --right-arm --output demos/sewon.mp4
python visualize_motion.py videos/ava.mp4 results/ava/motion.npz --start 22.55 --duration 0.45 --speed 0.25 --overlay --right-arm --output demos/ava.mp4
```

Viser에서 세원 영상의 476번 프레임부터 보려면 아래 명령을 실행하고 브라우저에서 `http://127.0.0.1:8080`을 연다. 프레임을 바꾸거나 장면을 회전해 보정 전후를 비교할 수 있다. 종료할 때는 Anaconda Prompt에서 `Ctrl+C`를 누른다.

```bat
python view_3d.py results/sewon/motion.npz --frame 476
```
