const { execFileSync } = require('node:child_process');
const { parseArgs } = require('node:util');
const path = require('node:path');
const cfg = require('./config');
const { Kit } = require('./kit');
const { caseKeys, loadCase } = require('./scenarios');

async function record({ meta, run }, lang, options) {
  const outDir = path.resolve(options.out, meta.key, lang);
  const kit = new Kit(meta, { lang, outDir });
  const [program, ...args] = cfg.resetCmd || [];
  if (program && !options['no-reset']) execFileSync(program, args, { cwd: __dirname, stdio: 'inherit' });
  try {
    await kit.start({ recordSignIn: meta.recordSignIn === true });
  } catch (error) {
    if (kit.errors.length) await kit.checkErrors();
    await kit.close();
    throw error;
  }
  try {
    const t = (en, vi, id) => ({ en, vi, id: id ?? en })[lang];
    await run(kit, { lang, t });
  } catch (error) {
    await kit.check(`Complete case at step ${kit.chapters.length}`, async () => { throw error; });
  }
  const result = await kit.finish();
  console.log(`${meta.key} ${lang}: ${result.passed ? 'PASS' : 'FAIL'} (${result.seconds}s) ${outDir}`);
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
  for (const name of key === 'all' ? keys : [key]) {
    for (const lang of values.lang === 'all' ? languages : [values.lang]) {
      let result;
      try {
        result = await record(loadCase(name), lang, values);
      } catch (error) {
        console.error(`${name} ${lang}: expected a complete recording, saw ${error.message}`);
      }
      if (!result?.passed) process.exitCode = 1;
      rows.push({ case: name, language: lang, result: result?.passed ? 'PASS' : 'FAIL', seconds: result?.seconds ?? '—' });
    }
  }
  if (key === 'all' || values.lang === 'all') console.table(rows);
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
