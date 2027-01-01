const { execFileSync } = require('node:child_process');
const { parseArgs } = require('node:util');
const path = require('node:path');
const cfg = require('./config');
const { Kit } = require('./kit');
const { caseKeys, loadCase, screenLanguages } = require('./scenarios');
const { writeCatalog } = require('./catalog');

function status(result) {
  if (!result?.passed) return 'FAIL';
  const count = result.unchecked?.length;
  return count ? `PASS (${count} unchecked)` : 'PASS';
}

async function record({ meta, run }, lang, options) {
  const outDir = path.resolve(options.out, meta.key, lang);
  const kit = new Kit(meta, { lang, voices: options.voices, outDir });
  const [program, ...args] = cfg.resetCmd || [];
  if (meta.shape === 'wide') {
    if (!program || options['no-reset']) throw new Error('Every office run needs a fresh practice copy');
    if (meta.set === 13) args.push("--b7-main");
    else if (meta.set === 12) args.push("--b6-main");
    else if (meta.set === 11) args.push("--b5-main");
    else if (meta.set === 10) args.push("--b4-main");
    else if (meta.set === 9) args.push("--b3-main");
    else if (meta.set === 8) args.push("--b2-main");
    else if (meta.set === 7) args.push("--b1-" + meta.variant);
    else args.push(meta.set === 6 ? (meta.key === 'office.record-a-leaver' ? '--n4-exit' : '--n4') : '--office');
  }
  try {
    return await capture(kit, run, program, args, options);
  } catch (error) {
    if (kit.wide) kit.failOffice({
      key: meta.key, lang, shape: meta.shape, role: meta.role, passed: false,
      checks: [...kit.checks, { label: 'Complete office recording', ok: false, detail: error.message }],
      chapters: kit.chapters, recordedAt: new Date().toISOString(),
    });
    throw error;
  }
}

async function capture(kit, run, program, args, options) {
  const { meta, outDir, lang } = kit;
  if (program && !options['no-reset']) execFileSync(program, args, {
    cwd: __dirname, stdio: 'inherit', env: { ...process.env, HV_SCREEN: lang },
  });
  try {
    await kit.start({ recordSignIn: meta.recordSignIn === true });
  } catch (error) {
    await kit.checkErrors();
    await kit.close();
    throw error;
  }
  try {
    const t = (en, vi, id) => ({ en, vi, id: id ?? en })[lang];
    await run(kit, { lang, t });
  } catch (error) {
    await kit.check(`Complete case at step ${kit.cues.length}`, async () => { throw error; });
  }
  const result = await kit.finish();
  console.log(`${meta.key} ${lang}: ${status(result)} (${result.seconds}s) ${outDir}`);
  return result;
}

function parseOptions(args) {
  const { positionals, values } = parseArgs({
    args,
    allowPositionals: true,
    options: {
      lang: { type: 'string', default: 'en' },
      voices: { type: 'string', default: cfg.languages.join(',') },
      out: { type: 'string', default: cfg.outRoot },
      'no-reset': { type: 'boolean' },
    },
  });
  const [key] = positionals;
  const keys = caseKeys();
  const languages = cfg.languages;
  const voices = values.voices.split(',');
  if (new Set(voices).size !== voices.length || voices.some(v => !languages.includes(v))) {
    throw new Error('Choose each voice once with --voices en,vi,id or a subset such as --voices vi');
  }
  if (positionals.length !== 1 || (key !== 'all' && !keys.includes(key)) ||
      (values.lang !== 'all' && !languages.includes(values.lang))) {
    throw new Error('Expected node run.js <case|all> [--lang en|vi|id|all] [--voices en,vi,id] [--out <dir>] [--no-reset]');
  }
  return { key, ...values, voices };
}

async function main() {
  const values = parseOptions(process.argv.slice(2));
  const { key } = values;
  const rows = [];
  const parked = [];
  for (const name of key === 'all' ? caseKeys() : [key]) {
    let scenario;
    try {
      scenario = loadCase(name);
    } catch (error) {
      console.error(`${name} could not load. ${error.message}`);
      process.exitCode = 1;
      continue;
    }
    if (key === 'all' && scenario.meta.parked) {
      parked.push({ case: name, reason: scenario.meta.parked });
      continue;
    }
    const screens = screenLanguages(scenario.meta, values.lang);
    if (!screens.length) {
      console.log(`${name} skips the ${values.lang} screen. Use --lang en --voices id for Indonesian speech.`);
    }
    for (const lang of screens) {
      let result;
      try {
        result = await record(scenario, lang, values);
      } catch (error) {
        console.error(`${name} ${lang}: expected a complete recording, saw ${error.message}`);
      }
      if (!result?.passed) process.exitCode = 1;
      rows.push({ case: name, language: lang, result: status(result), seconds: result?.seconds ?? '—' });
    }
  }
  if (key === 'all' || values.lang === 'all') console.table(rows);
  if (parked.length) {
    console.log('Parked cases skipped');
    console.table(parked);
  }
  // A named retry can change the available voices for an existing screen.
  writeCatalog(path.resolve(values.out));
}

if (require.main === module) main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});

module.exports = { parseOptions };
