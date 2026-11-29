# Assignment 3 · 〈LOVE ATTACK〉 안무 영상의 3D 모션 데이터 후처리

리센느 미나미의 공식 쇼츠와 Ava의 커버 영상에서 BlazePose로 3D 키포인트(관절 좌표) 33개를 추출했다. 11주차 강의안 61~64쪽의 실습에 따라 발끝을 기준으로 높이를 보정했다. 여기에 3프레임 이동평균을 추가해 발끝의 움직임이 어떻게 달라지는지 비교했다.

## 3D 키포인트 추출

두 영상 모두 해상도는 1080 × 1920이고 초당 30프레임이다. 추출에는 실습 코드 `p1_create_raw_keypoints.py`와 같은 모델 설정을 사용했다.

| 영상 | 입력 파일 | 자세가 검출된 프레임 / 전체 프레임 |
|---|---|---:|
| [미나미 공식 쇼츠](https://www.youtube.com/shorts/gkc_z7HdjTg) | `minami.mp4` | 703 / 704 |
| [Ava 1인 커버](https://www.youtube.com/shorts/jeCyef6kc3w) | `ava.mp4` | 1,128 / 1,128 |

## 높이 보정과 이동평균

1. **높이 보정(Height Adjustment)** · 실습 코드 `p1_2_post_processing.py`의 방법을 적용했다. 매 프레임에서 두 발끝 중 더 낮은 쪽의 높이를 구해 모든 관절의 y좌표에서 뺐다. 보정 후에도 높이가 0보다 작으면 0으로 두었다.
2. **3프레임 이동평균** · 관절 좌표가 한 프레임에서 갑자기 달라지는 현상을 줄이기 위해, 각 관절의 좌표를 앞뒤 한 프레임씩 포함해 평균한 후 같은 높이 보정을 적용했다. 앞이나 뒤 프레임의 좌표가 없을 때는 해당 프레임의 원래 좌표를 사용했다.
3. **시각화** · 수업의 Viser 예제를 참고해 관절을 연결했다. 원본 영상과 세 가지 결과(추출 직후, 높이 보정 후, 이동평균과 높이 보정 후)를 같은 프레임에서 나란히 볼 수 있다. 세 골격은 같은 각도와 크기로 그렸고, 주황색 점은 양쪽 발끝을 나타낸다.

## 보정 전후 비교

미나미 영상의 9.9초 장면에서는 오른발을 딛고 왼발을 들고 있다. 높이 보정 후 오른발끝은 0cm, 왼발끝은 54.2cm가 됐다. 반면 머리 뒤로 올린 오른팔은 처음부터 아래로 잘못 추정됐다. 모든 관절의 높이를 함께 옮기기 때문에 보정 후에도 손목은 어깨보다 48.6cm 아래에 있었다.

이동평균의 효과는 두 발끝의 높이 차로 비교했다. 각 프레임에서 양발의 높이 차를 구한 뒤, 이 값이 바로 앞뒤 두 프레임의 평균에서 얼마나 벗어나는지 측정했다. 아래 표는 그 차이의 절댓값을 전체 분석 구간에서 평균한 결과다. 연속된 세 프레임 모두에서 양쪽 발끝의 가시성 점수(`visibility`)가 0.5 이상인 구간만 사용했다.

| 영상 | 분석 구간 수 | 높이 보정 후 | 이동평균과 높이 보정 후 | 감소율 |
|---|---:|---:|---:|---:|
| 미나미 | 336 | 0.79cm | 0.37cm | 53.1% |
| Ava | 1,013 | 0.50cm | 0.24cm | 52.4% |

두 영상 모두 이동평균을 적용하자 양발 높이 차의 변동이 절반가량 줄었다. 큰 동작도 함께 줄어드는지 알아보기 위해, 미나미 영상에서 양쪽 발끝의 가시성 점수가 모두 0.5 이상인 348프레임을 따로 살펴봤다. 높이 보정 후에는 이 중 330프레임(약 95%)에서 두 발끝의 높이 차가 22.6cm 이하였다. 이동평균을 적용한 뒤에는 20.9cm 이하인 프레임이 330개였다. 빠르게 발을 드는 동작도 작게 나타날 수 있다.

높이 보정은 두 발이 공중에 떠 있어도 낮은 쪽 발끝을 0cm에 놓는다. 실제로 발이 바닥에 닿았는지는 원본 영상으로 확인해야 한다.

## Miniconda에서 실행

Windows의 Anaconda Prompt에서 저장소 폴더로 이동해 다음 명령을 실행한다. 이미 `motion_pose` 환경이 있다면 두 번째 줄부터 실행한다.

```bat
conda env create -f environment.yml
conda activate motion_pose
python download_videos.py --output videos
python motion_compare.py videos/minami.mp4 --output results/minami
python motion_compare.py videos/ava.mp4 --output results/ava
```

영상과 BlazePose 모델을 처음 내려받을 때는 인터넷 연결이 필요하다. 영상 파일이 있다면 `videos` 폴더에 위 표의 이름으로 저장하고 영상 다운로드 명령은 건너뛴다.

각 영상의 결과 폴더에 추출한 관절 좌표(`raw_keypoints.npz`), 보정 전후 좌표(`motion.npz`), 프레임별 발끝과 골반 높이(`frames.csv`), 영상별 집계(`summary.json`)가 저장된다.

## 보고서에 사용한 장면 재현

첫 번째 명령은 미나미의 9.9초 장면을 이미지로 저장한다. 보라색 선은 모델이 추정한 오른팔이다. 다음 두 명령은 각 영상의 보정 전후를 비교하는 MP4를 만든다.

```bat
python visualize_motion.py videos/minami.mp4 results/minami/motion.npz --time 9.90 --right-arm --output demos/minami_297.png
python visualize_motion.py videos/minami.mp4 results/minami/motion.npz --start 8.5 --duration 4 --right-arm --output demos/minami.mp4
python visualize_motion.py videos/ava.mp4 results/ava/motion.npz --start 16 --duration 7 --output demos/ava.mp4
```
