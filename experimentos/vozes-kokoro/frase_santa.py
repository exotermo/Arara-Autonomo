from pathlib import Path
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

root = Path(__file__).resolve().parents[2]
model = Kokoro(str(root / 'modelos/kokoro/kokoro-v1.0.onnx'), str(root / 'modelos/kokoro/voices-v1.0.bin'))
class SessionAdapter:
    def __init__(self, session): self.session = session
    def __getattr__(self, name): return getattr(self.session, name)
    def run(self, outputs, inputs, *args, **kwargs):
        inputs['speed'] = np.asarray(inputs['speed'], dtype=np.float32)
        return self.session.run(outputs, inputs, *args, **kwargs)
model.sess = SessionAdapter(model.sess)
text = 'Tudo tranquilo até que esse arrombado decidiu derrubar a porra do copo. Ho ho ho! Calma, ninguém entra em pânico, o pano entra em cena e salva o roteiro, já o chão é outra história...'
audio, rate = model.create(text, voice='pm_santa', speed=1.0, lang='pt-br')
out = Path(__file__).resolve().parent / 'saida' / 'santa-frase-papainoel.wav'
sf.write(out, audio, rate)
print(f'{out}: {len(audio)/rate:.1f} segundos')
