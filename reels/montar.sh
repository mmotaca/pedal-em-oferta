#!/bin/bash
# Monta o vídeo descrito em reels/pedido.json -> reels/saida/<data>.mp4 (não posta nada).
set -e
cd "$(dirname "$0")"
DATA=$(python3 -c "import json,os;print(json.load(open(os.environ.get('PEDIDO','pedido.json')))['data'])")
NARR=narracao/$DATA
# "pronto": vídeo da semana já montado e conferido (o mesmo que foi para o TikTok)
if [ "${PEDIDO:-pedido.json}" = pedido.json ] && grep -q '"pronto": true' pedido.json && [ -f "saida/$DATA.mp4" ]; then echo "Vídeo já pronto"; exit 0; fi
rm -rf tmp && mkdir -p saida tmp
for f in $NARR/t*.mp3; do ffmpeg -v error -y -i "$f" -ar 44100 -ac 2 "tmp/$(basename "${f%.mp3}").wav"; done
python3 - "$@" <<'PY'
import json, os, subprocess, sys
p = json.load(open(os.environ.get('PEDIDO','pedido.json')))
if p.get('tipo') == 'unico':  # um produto só (TikTok e Reels)
    subprocess.run(['python3', 'unico.py', '..', 'tmp', 'tmp/reels.mp4', *sys.argv[1:]], check=True)
else:
    subprocess.run(['python3', 'reels.py', '..', 'tmp', 'tmp/reels.mp4', p['capa'][0], p['capa'][1], *p['ids']], check=True)
t = json.load(open('tmp/tempos.json')); d = t['duracoes']; g = t['gap']
starts = [sum(d[:k]) + g for k in range(len(d))]; total = sum(d)
subprocess.run(['python3', 'musica.py', 'tmp/musica.wav', str(total), str(int(p['data'][8:10]) if p.get('pronto') else 0)], check=True)
inp, flt = [], []
for k, s in enumerate(starts):
    inp += ['-i', f'tmp/t{k}.wav']; ms = int(s * 1000); flt.append(f'[{k}:a]adelay={ms}|{ms}[v{k}]')
n = len(starts)
flt.append(''.join(f'[v{k}]' for k in range(n)) + f'amix=inputs={n}:normalize=0,apad,atrim=0:{total}[voz]')
flt.append('[voz]asplit[voz1][sc]')
flt.append(f'[{n}:a]volume=0.22[mus]')
flt.append('[mus][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[musd]')
flt.append('[voz1][musd]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]')
cmd = ['ffmpeg', '-v', 'error', '-y'] + inp + ['-i', 'tmp/musica.wav', '-i', 'tmp/reels.video.mp4', '-filter_complex', ';'.join(flt),
       '-map', f'{n+1}:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest',
       '-movflags', '+faststart', f"saida/{p['data']}.mp4"]
subprocess.run(cmd, check=True); print('total', round(total, 2))
PY
rm -rf tmp
