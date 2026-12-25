#!/usr/bin/env python3
"""Add a spoken track to a recorded help video from its caption file (macOS `say`, local only).

usage: voice.py <case> <lang> [--rate N]   reads out/<case>/<lang>/, writes <case>.<lang>.voice.mp4
Each caption is spoken at its own start time. Overruns into the next caption are reported, not hidden.
"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.path.join(HERE, 'node_modules', 'ffmpeg-static', 'ffmpeg')
VOICES = {'en': 'Samantha', 'vi': 'Linh', 'id': 'Damayanti'}

def sec(t):
    h, m, s = t.split(':'); return int(h) * 3600 + int(m) * 60 + float(s)

def length(path):
    out = subprocess.run([FF, '-i', path], capture_output=True, text=True).stderr
    return sec(re.search(r'Duration: (\d+:\d+:[\d.]+)', out)[1])

def main():
    case, lang = sys.argv[1], sys.argv[2]
    rate = sys.argv[sys.argv.index('--rate') + 1] if '--rate' in sys.argv else None
    d = os.path.join(HERE, 'out', case, lang); stem = f'{case}.{lang}'
    cues = re.findall(r'(\d\d:\d\d:\d\d\.\d+) --> (\d\d:\d\d:\d\d\.\d+)[^\n]*\n([^\n]+)',
                      open(os.path.join(d, f'{stem}.{lang}.vtt'), encoding='utf8').read())
    video = os.path.join(d, stem + '.mp4'); total = length(video); report = []
    with tempfile.TemporaryDirectory() as tmp:
        args, filt = [FF, '-loglevel', 'error', '-y', '-i', video], []
        for i, (a, b, text) in enumerate(cues):
            clip = os.path.join(tmp, f'{i}.aiff')
            subprocess.run(['say', '-v', VOICES[lang]] + (['-r', rate] if rate else []) + ['-o', clip, text], check=True)
            start, slot, spoken = sec(a), (sec(cues[i + 1][0]) if i + 1 < len(cues) else total) - sec(a), length(clip)
            report.append({'cue': i + 1, 'slot': round(slot, 2), 'spoken': round(spoken, 2), 'over': round(max(0, spoken - slot), 2)})
            args += ['-i', clip]; filt.append(f'[{i + 1}:a]adelay={int(start * 1000)}:all=1[a{i}]')
        mix = ''.join(f'[a{i}]' for i in range(len(cues)))
        filt.append(f'{mix}amix=inputs={len(cues)}:normalize=0,apad[out]')
        out = os.path.join(d, stem + '.voice.mp4')
        subprocess.run(args + ['-filter_complex', ';'.join(filt), '-map', '0:v', '-map', '[out]', '-c:v', 'copy',
                               '-c:a', 'aac', '-b:a', '64k', '-ac', '1', '-t', str(total), out], check=True)
    over = [r for r in report if r['over'] > 0.15]
    json.dump({'voice': VOICES[lang], 'rate': rate, 'cues': report}, open(os.path.join(d, 'voice.json'), 'w'), indent=1)
    print(f'{stem}: {os.path.getsize(out) // 1024} KB (silent {os.path.getsize(video) // 1024} KB), {len(over)} of {len(cues)} lines run over', [(r['cue'], r['over']) for r in over])

main()
