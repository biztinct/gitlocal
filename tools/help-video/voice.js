const { execFile, execFileSync, spawnSync } = require('node:child_process');
const path = require('node:path');
const { promisify } = require('node:util');
const ffmpeg = require('ffmpeg-static');

const run = promisify(execFile);
let missingSay = false;

// Work in whole milliseconds so exactly 150 ms over is still allowed.
function overruns(chapters, lengthsMs, seconds) {
  const late = [];
  for (const [i, chapter] of chapters.entries()) {
    const end = Math.min(chapter.end ?? Infinity, chapters[i + 1]?.start ?? seconds);
    const slot = Math.round(end * 1000) - Math.round(chapter.start * 1000);
    const over = lengthsMs[i] - slot;
    if (over > 150) {
      late.push({ cue: i + 1, slot: slot / 1000, spoken: lengthsMs[i] / 1000, over: over / 1000 });
    }
  }
  return late;
}

function videoSeconds(file) {
  // The last slot ends at the encoded frame boundary, not the wall clock.
  const { stderr, error } = spawnSync(ffmpeg, ['-hide_banner', '-i', file], { encoding: 'utf8' });
  if (error) throw error;
  const duration = stderr.match(/Duration: (\d+):(\d+):([\d.]+)/);
  if (!duration) throw new Error('Expected a video duration from ffmpeg, found none');
  return Number(duration[1]) * 3600 + Number(duration[2]) * 60 + Number(duration[3]);
}

class Narration {
  constructor({ voice, rate }, folder) {
    this.name = voice;
    this.rate = rate;
    this.folder = folder;
    this.cache = new Map();
  }

  async measure(text) {
    if (!text || missingSay) return 0;
    if (this.cache.has(text)) return this.cache.get(text).ms;
    const file = path.join(this.folder, `line-${this.cache.size}.aiff`);
    const rate = this.rate == null ? [] : ['-r', String(this.rate)];
    try {
      await run('say', ['-v', this.name, ...rate, '-o', file, text]);
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
      if (!missingSay) console.warn('macOS say was not found. Recording without speech.');
      missingSay = true;
      return 0;
    }
    // Count decoded samples rather than using the rounded duration in ffmpeg's banner.
    const { stdout } = await run(ffmpeg, ['-v', 'error', '-i', file,
      '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'], { encoding: null, maxBuffer: 4 * 1024 * 1024 });
    const ms = Math.ceil(stdout.length / 32); // 16 samples per ms, 2 bytes per sample
    if (!ms) throw new Error(`Expected speech from ${this.name}, got an empty clip`);
    this.cache.set(text, { file, ms });
    return ms;
  }

  build(video, chapters, lang) {
    if (!chapters.length || missingSay) {
      return { file: null, voice: { name: null, rate: null, overruns: [] } };
    }
    const seconds = videoSeconds(video);
    const clips = chapters.map(chapter => this.cache.get(chapter.title[lang]));
    const late = overruns(chapters, clips.map(clip => clip.ms), seconds);
    const args = ['-y', '-loglevel', 'error', '-i', video];
    const filters = [];
    const inputs = [];
    for (const [i, clip] of clips.entries()) {
      args.push('-i', clip.file);
      const delay = Math.round(chapters[i].start * 1000);
      filters.push(`[${i + 1}:a]adelay=${delay}:all=1[a${i}]`);
      inputs.push(`[a${i}]`);
    }
    filters.push(`${inputs.join('')}amix=inputs=${clips.length}:normalize=0,apad[out]`);
    const file = path.join(this.folder, 'voiced.mp4');
    execFileSync(ffmpeg, [...args, '-filter_complex', filters.join(';'), '-map', '0:v:0', '-map', '[out]',
      '-c:v', 'copy', '-c:a', 'aac', '-b:a', '64k', '-ac', '1', '-t', String(seconds), '-movflags', '+faststart', file]);
    return { file, voice: { name: this.name, rate: this.rate, overruns: late } };
  }
}

module.exports = { Narration, overruns };
