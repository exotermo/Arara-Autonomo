"""Gera amostras independentes de narração PT-BR no CPU, sem acessar serviços online."""
from pathlib import Path
import soundfile as sf
import numpy as np
from kokoro_onnx import Kokoro

root = Path(__file__).resolve().parents[2]
out = Path(__file__).resolve().parent / 'saida'
out.mkdir(exist_ok=True)
model = Kokoro(str(root / 'modelos/kokoro/kokoro-v1.0.onnx'), str(root / 'modelos/kokoro/voices-v1.0.bin'))
# A versão atual do wrapper passa speed como inteiro, mas este modelo exige float.
class SessionAdapter:
    def __init__(self, session):
        self.session = session
    def __getattr__(self, name):
        return getattr(self.session, name)
    def run(self, outputs, inputs, *args, **kwargs):
        inputs['speed'] = np.asarray(inputs['speed'], dtype=np.float32)
        return self.session.run(outputs, inputs, *args, **kwargs)
model.sess = SessionAdapter(model.sess)
text = 'Tudo tranquilo... até que o copo decidiu passear! Calma, ninguém entra em pânico! O pano salva a mesa. O chão... é outra história.'
for voice in ('pf_dora', 'pm_alex', 'pm_santa'):
    samples, rate = model.create(text, voice=voice, speed=1.0, lang='pt-br')
    path = out / f'{voice}.wav'
    sf.write(path, samples, rate)
    print(f'{path}: {len(samples)/rate:.1f} s, {rate} Hz', flush=True)
