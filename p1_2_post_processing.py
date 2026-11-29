"""11주차 실습의 높이 보정과 3프레임 이동평균."""

import numpy as np


LEFT_TOE, RIGHT_TOE = 31, 32


def create_height_corrected_target(raw_seq):
    seq = raw_seq.copy()
    foot_y = np.minimum(seq[:, LEFT_TOE, 1], seq[:, RIGHT_TOE, 1])
    seq[:, :, 1] -= foot_y[:, None]
    seq[:, :, 1] = np.maximum(seq[:, :, 1], 0)
    return seq


def smooth_three_frames(raw, frames):
    filtered = raw.copy()
    for t in range(1, len(frames) - 1):
        if frames[t + 1] - frames[t - 1] == 2:
            filtered[t] = raw[t - 1:t + 2].mean(axis=0)
    return filtered
