# Speaks every line of script.json with Kokoro and trims the silence.
import json, os
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
k = Kokoro('kokoro-v1.0.onnx', 'voices-v1.0.bin'); out = {}; os.makedirs('audio', exist_ok=True)
for id_, text in json.load(open('script.json', encoding='utf8')):
    a, sr = k.create(text, voice='am_puck', speed=1.0, lang='en-us')
    loud = np.where(np.abs(a) > .008)[0]; a = a[max(0, loud[0] - 400):loud[-1] + 1800]
    sf.write(f'audio/{id_}.wav', a, sr); out[id_] = round(len(a) / sr, 3)
json.dump(out, open('audio/durations.json', 'w')); print(out, sum(out.values()))
