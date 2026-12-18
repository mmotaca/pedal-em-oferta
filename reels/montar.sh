#!/bin/bash
# Gera reels/saida/reels-suplementos.mp4 (teste, não posta nada).
set -e
cd "$(dirname "$0")"
mkdir -p saida tmp
for f in narracao/t*.mp3; do ffmpeg -v error -y -i "$f" -ar 44100 -ac 2 "tmp/$(basename "${f%.mp3}").wav"; done
python3 reels.py .. tmp saida/reels.mp4 ml50 ml54 ml51 ml55 ml52
python3 - <<'PY'
import json,subprocess
t=json.load(open('saida/tempos.json')); d=t['duracoes']; g=t['gap']
starts=[sum(d[:k])+g for k in range(len(d))]; total=sum(d)
subprocess.run(['python3','musica.py','tmp/musica.wav',str(total)],check=True)
inp=[]; flt=[]
for k,s in enumerate(starts):
    inp+=['-i',f'tmp/t{k}.wav']; ms=int(s*1000); flt.append(f'[{k}:a]adelay={ms}|{ms}[v{k}]')
n=len(starts)
flt.append(''.join(f'[v{k}]' for k in range(n))+f'amix=inputs={n}:normalize=0,apad,atrim=0:{total}[voz]')
flt.append('[voz]asplit[voz1][sc]')
flt.append(f'[{n}:a]volume=0.22[mus]')
flt.append('[mus][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[musd]')
flt.append('[voz1][musd]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]')
cmd=['ffmpeg','-v','error','-y']+inp+['-i','tmp/musica.wav','-i','saida/reels.video.mp4','-filter_complex',';'.join(flt),'-map',f'{n+1}:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','44100','-shortest','-movflags','+faststart','saida/reels-suplementos.mp4']
subprocess.run(cmd,check=True); print('total', round(total,2))
PY
rm -f saida/reels.video.mp4 saida/tempos.json
