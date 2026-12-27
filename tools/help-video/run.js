const { execFileSync } = require('node:child_process');
const { parseArgs } = require('node:util');
const path = require('node:path');
const cfg = require('./config');
const { Kit } = require('./kit');
const { caseKeys, loadCase } = require('./scenarios');
const { writeCatalog } = require('./catalog');

function status(result) {
  if (!result?.passed) return 'FAIL';
  const count = result.unchecked?.length;
  return count ? `PASS (${count} unchecked)` : 'PASS';
}

async function record({ meta, run }, lang, options) {
  const outDir = path.resolve(options.out, meta.key, lang);
  const kit = new Kit(meta, { lang, outDir });
  const [program, ...args] = cfg.resetCmd || [];
  if (meta.shape === 'wide') {
    if (!program || options['no-reset']) throw new Error('Every office run needs a fresh practice copy');
    args.push('--office');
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
  if (program && !options['no-reset']) execFileSync(program, args, { cwd: __dirname, stdio: 'inherit' });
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

async function main() {
  const { positionals, values } = parseArgs({
    allowPositionals: true,
    options: {
      lang: { type: 'string', default: 'en' },
      out: { type: 'string', default: cfg.outRoot },
      'no-reset': { type: 'boolean' },
    },
  });
  const [key] = positionals;
  const keys = caseKeys();
  const languages = Object.keys(cfg.langs);
  if (positionals.length !== 1 || (key !== 'all' && !keys.includes(key)) ||
      (values.lang !== 'all' && !languages.includes(values.lang))) {
    throw new Error(`Expected node run.js <case|all> [--lang en|vi|id|all] [--out <dir>] [--no-reset], saw ${process.argv.slice(2).join(' ')}`);
  }
  const rows = [];
  const parked = [];
  for (const name of key === 'all' ? keys : [key]) {
    for (const lang of values.lang === 'all' ? languages : [values.lang]) {
      let result;
      try {
        const scenario = loadCase(name);
        if (key === 'all' && scenario.meta.parked) {
          parked.push({ case: name, reason: scenario.meta.parked });
          break;
        }
        result = await record(scenario, lang, values);
      } catch (error) {
        console.error(`${name} ${lang}: expected a complete recording, saw ${error.message}`);
      }
      if (!result?.passed) process.exitCode = 1;
      rows.push({ case: name, language: lang, result: status(result), seconds: result?.seconds ?? '—' });
    }
  }
  if (key === 'all' || values.lang === 'all') console.table(rows);
  if (key === 'all') {
    if (parked.length) {
      console.log('Parked cases skipped');
      console.table(parked);
    }
    writeCatalog(path.resolve(values.out));
  }
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
