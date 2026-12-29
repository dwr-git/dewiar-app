import sherpa_onnx, numpy as np, glob, os
from functools import lru_cache
R='/home/claude/vs/'
@lru_cache(None)
def voice(n):
    from piper import PiperVoice
    return PiperVoice.load(glob.glob(f'{R}vits-piper-ru_RU-{n}-medium/*.onnx')[0])
def say(t,who='dmitri',speed=1.0):
    from piper import SynthesisConfig
    ch=list(voice(who).synthesize(t,SynthesisConfig(length_scale=1/speed))); sr=ch[0].sample_rate
    x=np.concatenate([c.audio_float_array for c in ch])
    n=int(len(x)*16000/sr); y=np.interp(np.linspace(0,len(x)-1,n),np.arange(len(x)),x)
    # обрезать тишину по краям
    k=np.where(np.abs(y)>0.01)[0]; return y[k[0]:k[-1]+1] if len(k) else y
@lru_cache(None)
def asr():
    d=R+'sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16/'
    return sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d+'encoder.int8.onnx',decoder=d+'decoder.onnx',joiner=d+'joiner.onnx',tokens=d+'tokens.txt',num_threads=2,model_type='nemo_transducer')
def hear(x,sr=16000):
    s=asr().create_stream(); s.accept_waveform(sr,x); asr().decode_stream(s); return s.result.text
