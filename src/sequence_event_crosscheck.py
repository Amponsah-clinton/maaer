"""Small real SeQUeNCe Timeline event-kernel chronology cross-check.

Runs ONLY when actual `sequence` package is installed. It schedules two
independent link readiness events in SeQUeNCe's Timeline and compares the
observed chronology with an independently computed integer-picosecond oracle.
Not a full network routing / hardware protocol / purification validation.
"""
from __future__ import annotations
import argparse,json,math,platform
from pathlib import Path
import numpy as np

# Explicitly import actual SeQUeNCe; do not provide a same-named fake module.
from sequence.kernel.timeline import Timeline
from sequence.kernel.event import Event
from sequence.kernel.process import Process

class Recorder:
    def __init__(self,timeline):self.timeline=timeline;self.events=[]
    def record(self,edge,generated):self.events.append((edge,self.timeline.now(),generated))

def test_events(seed=20261106, pairs=60):
    rng=np.random.default_rng(seed)
    tl=Timeline();tl.show_progress=False
    sink=Recorder(tl)
    events=[]
    for i in range(pairs):
        origin=i*10_000_000
        # Physical event examples: two links with distinct round-trip periods
        # and geometric generation attempts; all timing units are picoseconds.
        durations=[int(rng.geometric(.70)*3_000_000),int(rng.geometric(.35)*5_000_000)]
        for edge,dt in enumerate(durations):
            t=origin+dt
            tl.schedule(Event(t,Process(sink,'record',[i*2+edge,origin])))
            events.append((i*2+edge,t,origin))
    tl.init();tl.run()
    oracle=sorted(events,key=lambda x:x[1])
    actual=sorted(sink.events,key=lambda x:x[1])
    assert actual==oracle,(actual[:5],oracle[:5])
    waits=[]
    for i in range(pairs):
        ar=[t for edge,t,_ in actual if edge in (2*i,2*i+1)]
        waits.append(abs(ar[0]-ar[1]))
    return {'status':'PASS_EVENT_KERNEL_ONLY','timeline_events':len(actual),'requests':pairs,'max_wait_ps':max(waits),'mean_wait_ps':np.mean(waits).item(),
      'limitations':'SeQUeNCe Timeline ordering test, not quantum-router, quantum-memory or purification protocol validation.'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 record=test_events();a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2))
