"""Optional local Silero VAD. No implicit network downloads."""
class NeuralGate:
    def __init__(self, threshold=.5, model=None):
        import torch
        if model is None:
            from silero_vad import load_silero_vad
            model=load_silero_vad()
        self.model=model; self.model.reset_states(); self.torch=torch
        self.threshold=threshold; self.pending=b''
    def feed(self,data):
        import array
        self.pending+=data
        voiced=False
        with self.torch.inference_mode():
            while len(self.pending)>=1024:
                raw,self.pending=self.pending[:1024],self.pending[1024:]
                samples=array.array('h',raw)
                x=self.torch.tensor(samples,dtype=self.torch.float32)/32768
                voiced=bool(self.model(x,16000).item()>=self.threshold) or voiced
        return voiced

def detector(enabled, status):
    if not enabled:return None
    try:return NeuralGate()
    except Exception as exc:
        status('Silero недоступен, используется порог громкости: '+str(exc)); return None
