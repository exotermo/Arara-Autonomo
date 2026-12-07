"""Variações experimentais das vozes PT-BR do Kokoro, executadas localmente."""
from pathlib import Path
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

root = Path(__file__).resolve().parents[2]
out = Path(__file__).resolve().parent / 'saida'
out.mkdir(exist_ok=True)
model = Kokoro(str(root / 'modelos/kokoro/kokoro-v1.0.onnx'), str(root / 'modelos/kokoro/voices-v1.0.bin'))
class SessionAdapter:
    def __init__(self, session): self.session = session
    def __getattr__(self, name): return getattr(self.session, name)
    def run(self, outputs, inputs, *args, **kwargs):
        inputs['speed'] = np.asarray(inputs['speed'], dtype=np.float32)
        return self.session.run(outputs, inputs, *args, **kwargs)
model.sess = SessionAdapter(model.sess)
text = 'Tudo tranquilo... até que o copo decidiu passear! Calma, ninguém entra em pânico! O pano salva a mesa. O chão... é outra história.'
santa, alex, dora = (model.get_voice_style(n) for n in ('pm_santa', 'pm_alex', 'pf_dora'))
for name, voice, speed in [('santa_alex_70_30', .7*santa+.3*alex, 1.0), ('santa_alex_40_60', .4*santa+.6*alex, 1.0), ('santa_dora_70_30', .7*santa+.3*dora, 1.0)]:
    samples, rate = model.create(text, voice=voice, speed=speed, lang='pt-br')
    sf.write(out / f'{name}.wav', samples, rate)
    print(f'{name}: {len(samples)/rate:.1f}s', flush=True)
