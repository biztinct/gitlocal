const { execFileSync } = require('node:child_process');
const { parseArgs } = require('node:util');
const path = require('node:path');
const cfg = require('./config');
const { Kit } = require('./kit');

async function record({ meta, run }, lang, root) {
  const kit = new Kit(meta, { lang, outDir: path.join(root, meta.key, lang) });
  const [program, ...args] = cfg.resetCmd || [];
  if (program) execFileSync(program, args, { cwd: __dirname, stdio: 'inherit' });
  try {
    await kit.start();
  } catch (error) {
    await kit.close();
    throw error;
  }
  try {
    await run(kit, { lang, t: (en, vi) => lang === 'vi' ? vi : en });
  } catch (error) {
    await kit.check(`Complete case at step ${kit.chapters.length}`, async () => { throw error; });
  }
  const result = await kit.finish();
  console.log(`${meta.key} ${lang}: ${result.passed ? 'PASS' : 'FAIL'} (${result.seconds}s) ${kit.outDir}`);
  return result.passed;
}

async function main() {
  const { positionals, values } = parseArgs({
    allowPositionals: true,
    options: { lang: { type: 'string', default: 'en' }, out: { type: 'string', default: cfg.outRoot } },
  });
  const [key] = positionals;
  if (positionals.length !== 1 || !/^[a-z0-9][a-z0-9.-]*$/.test(key) ||
      ![...Object.keys(cfg.langs), 'all'].includes(values.lang)) {
    throw new Error(`Expected node run.js <key> [--lang en|vi|all] [--out <dir>], saw ${process.argv.slice(2).join(' ')}`);
  }
  const scenario = require(`./cases/${key}.js`);
  if (scenario.meta?.key !== key) throw new Error(`Expected case key ${key}, saw ${scenario.meta?.key}`);
  const languages = values.lang === 'all' ? Object.keys(cfg.langs) : [values.lang];
  for (const lang of languages) {
    try {
      if (!await record(scenario, lang, path.resolve(values.out))) process.exitCode = 1;
    } catch (error) {
      console.error(`${key} ${lang}: expected a complete recording, saw ${error.message}`);
      process.exitCode = 1;
    }
  }
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
