"""Optional conservative adaptive noise gate for PCM16, not echo cancellation."""
import array
import math

class NoiseGate:
    def __init__(self, threshold=350):
        self.threshold=max(30,int(threshold)); self.floor=0.0; self.gain=1.0
    def process(self, data):
        samples=array.array('h',data)
        if not samples:return data
        rms=math.sqrt(sum(x*x for x in samples)/len(samples))
        # Learn only quiet frames; never adapt upward to loud speech.
        if rms < self.threshold:
            self.floor=.95*self.floor+.05*rms
        limit=max(self.threshold,2.5*self.floor)
        target=.25 if rms<limit else 1.0
        self.gain=target if target>self.gain else .6*self.gain+.4*target
        return array.array('h',(int(x*self.gain) for x in samples)).tobytes()
