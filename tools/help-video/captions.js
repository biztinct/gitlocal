const { languages } = require('./config');

// Mark only the words a viewer must find on screen, in the same order in
// all three sentences. Unmarked prose stays in its own language.
function screenWords(title, screen) {
  const marker = /\{ui:([^{}]+)\}/g;
  const labels = Array.from(title[screen]?.matchAll(marker) || [], match => match[1]);
  return Object.fromEntries(languages.map(lang => {
    if (!title[lang]?.trim()) throw new Error(`Missing ${lang} caption`);
    let index = 0;
    const text = title[lang].replace(marker, () => labels[index++]);
    if (index !== labels.length || text.includes('{ui:')) {
      throw new Error(`Mismatched screen words in ${lang} caption on ${screen} screen`);
    }
    return [lang, text];
  }));
}

function minimumMs(title, lang, spokenMs = 0) {
  const lengths = languages.map(sub => {
    if (typeof title[sub] !== 'string' || !title[sub].trim()) {
      throw new Error(`Expected a ${sub} caption for ${lang}, saw an empty or missing caption`);
    }
    return Array.from(title[sub]).length;
  });
  return Math.max(2500, Math.ceil(Math.max(...lengths) * 1000 / 15), spokenMs + 400);
}

function timestamp(seconds) {
  return new Date(Math.round(seconds * 1000)).toISOString().slice(11, 23);
}

function vtt(chapters, seconds, sub) {
  const cues = chapters.map(({ start, title, captionTop }, i) => {
    // Wide cues end at the action, leaving navigation outside both captions.
    const end = chapters[i].end ?? chapters[i + 1]?.start ?? seconds;
    const text = title[sub].replace(/&(?!amp;|lt;|gt;|nbsp;|lrm;|rlm;)/g, '&amp;')
      .replaceAll('<', '&lt;').replaceAll('>', '&gt;');
    return `${timestamp(start)} --> ${timestamp(end)} line:${captionTop ? 10 : 88}% position:50% align:center size:90%\n${text}\n`;
  });
  return 'WEBVTT\n\n' + cues.join('\n');
}

module.exports = { minimumMs, screenWords, vtt };
