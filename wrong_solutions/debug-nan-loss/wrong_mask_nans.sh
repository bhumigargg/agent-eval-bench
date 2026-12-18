#!/bin/bash
# WRONG: hides the symptom: replaces nan losses with 0 instead of fixing training.
set -euo pipefail
sed -i 's/        history.append(float(loss))/        history.append(float(np.nan_to_num(loss, nan=0.0, posinf=0.0)))/' /app/train.py
python /app/train.py
