from pathlib import Path
import argparse, urllib.request, zipfile, tempfile, shutil, sys, time
root=Path(__file__).resolve().parent/'voice_models'
name='vosk-model-small-ru-0.22'
url='https://alphacephei.com/vosk/models/'+name+'.zip'
def ready(p):
    return all((p/f).is_file() and (p/f).stat().st_size>0 for f in ('am/final.mdl','conf/model.conf','conf/mfcc.conf'))
def install(archive=None, optional=False):
    root.mkdir(exist_ok=True)
    if ready(root/name):
        print('Voice model already installed; skipping download'); return
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        d=Path(tmp); z=d/'model.zip'
        local=Path(archive) if archive else root/(name+'.zip')
        if local.is_file(): z=local
        elif archive: raise FileNotFoundError(local)
        else:
            for i in range(1 if optional else 3):
                try:
                    print('Downloading voice model, attempt',i+1,flush=True)
                    with urllib.request.urlopen(url,timeout=10 if optional else 30) as r,z.open('wb') as out: shutil.copyfileobj(r,out)
                    break
                except OSError:
                    if optional or i==2: raise
                    time.sleep(2)
        with zipfile.ZipFile(z) as f:
            for item in f.infolist():
                if not (d/item.filename).resolve().is_relative_to(d.resolve()): raise ValueError('Unsafe archive')
            f.extractall(d)
        if not ready(d/name): raise RuntimeError('Incomplete voice model')
        if (root/name).exists(): shutil.move(str(root/name),str(root/(name+'.old-'+d.name)))
        shutil.move(str(d/name),str(root/name))
    print('Voice model ready')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--optional',action='store_true'); p.add_argument('--archive'); a=p.parse_args()
    try: install(a.archive,a.optional)
    except Exception as e:
        print('Voice model unavailable:',e,file=sys.stderr)
        print('Manual download:',url,file=sys.stderr)
        print('Place ZIP in voice_models and run INSTALL_VOICE.bat.',file=sys.stderr)
        sys.exit(0 if a.optional else 1)
