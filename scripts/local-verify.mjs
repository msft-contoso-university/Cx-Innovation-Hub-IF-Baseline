import { spawnSync } from 'node:child_process';
import { existsSync, lstatSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(root);
const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm';
const python = process.platform === 'win32' ? 'python' : 'python3';
const mode = process.argv[2] ?? '--full';
const failures = [];

function run(label, command, args, options = {}) {
  console.log(`\n== ${label} ==`);
  const result = spawnSync(command, args, {
    cwd: root,
    stdio: 'inherit',
    shell: process.platform === 'win32' && command.endsWith('.cmd'),
    ...options,
  });
  if (result.error || result.status !== 0) {
    const reason = result.error?.message ?? `exit ${result.status ?? 'unknown'}`;
    console.error(`FAIL: ${label}: ${reason}`);
    failures.push(label);
    return false;
  }
  console.log(`PASS: ${label}`);
  return true;
}

function filesWithExtension(dir, extension) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    return entry.isDirectory() ? filesWithExtension(path, extension) : entry.isFile() && path.endsWith(extension) ? [path] : [];
  });
}

function fast() {
  run('Unstaged whitespace', 'git', ['diff', '--check']);
  run('Staged whitespace', 'git', ['diff', '--cached', '--check']);
  if (process.env.PR_BASE_SHA) {
    if (/^[0-9a-f]{40}$/i.test(process.env.PR_BASE_SHA)) {
      run('PR whitespace', 'git', ['diff', '--check', process.env.PR_BASE_SHA, 'HEAD']);
    } else {
      console.error('FAIL: invalid PR base commit');
      failures.push('PR whitespace');
    }
  }
  for (const file of filesWithExtension('concept/apps/api/src', '.js')) {
    run(`JavaScript syntax ${file}`, process.execPath, ['--check', file]);
  }
  for (const file of ['scripts/local-verify.mjs', 'scripts/check-arm-report.mjs', 'scripts/check-workflows.mjs', '.github/hooks/scripts/local-verify-hook.mjs']) {
    run(`JavaScript syntax ${file}`, process.execPath, ['--check', file]);
  }
  const gitArgs = [
    ['ls-files', '--modified', '--others', '--exclude-standard', '-z'],
    ['diff', '--cached', '--name-only', '--diff-filter=ACMRT', '-z'],
  ];
  if (/^[0-9a-f]{40}$/i.test(process.env.PR_BASE_SHA ?? '')) {
    gitArgs.push(['diff', '--name-only', '--diff-filter=ACMRT', '-z', process.env.PR_BASE_SHA, 'HEAD']);
  }
  const files = new Set();
  for (const args of gitArgs) {
    const result = spawnSync('git', args, { cwd: root, encoding: 'utf8' });
    if (result.error || result.status !== 0) {
      console.error(`FAIL: discover changed files: ${result.error?.message ?? result.stderr}`);
      failures.push('Discover changed files');
      continue;
    }
    for (const file of result.stdout.split('\0').filter(Boolean)) files.add(file);
  }
  for (const file of files) {
    if (existsSync(file) && lstatSync(file).isFile()) {
      run(`Secret scan ${file}`, 'gitleaks', ['dir', '--config', join(root, '.gitleaks.toml'), '--redact', '--no-banner', '--exit-code', '1', resolve(file)]);
    }
  }
}

function unit() {
  run('Vitest unit tests', npm, ['--prefix', 'concept/tests/unit', 'test']);
}

function staticChecks() {
  run('Workflow lint', process.execPath, ['scripts/check-workflows.mjs']);
  if (existsSync('concept/infrastructure/terraform')) {
    run('Terraform formatting', 'terraform', ['fmt', '-check', '-recursive', 'concept/infrastructure/terraform']);
  }
  const semgrepEnv = { ...process.env, SEMGREP_SEND_METRICS: 'off' };
  delete semgrepEnv.SEMGREP_APP_TOKEN;
  run('Semgrep SAST', 'semgrep', ['scan', '--config', 'p/security-audit', '--metrics=off', '--error', '.'], { env: semgrepEnv });
  run('Gitleaks working-tree secrets', 'gitleaks', ['dir', '--config', join(root, '.gitleaks.toml'), '--redact', '--no-banner', '--exit-code', '1', '.']);
  run('Trivy Dockerfile and supported IaC configuration', 'trivy', ['config', '--disable-telemetry', '--severity', 'HIGH,CRITICAL', '--exit-code', '1', '.']);
  const az = process.platform === 'win32' ? 'az.cmd' : 'az';
  const bicepRoot = 'concept/infrastructure/bicep';
  const dir = mkdtempSync(join(tmpdir(), 'taskify-bicep-'));
  try {
    const templates = join(dir, 'templates');
    mkdirSync(templates);
    for (const file of filesWithExtension(bicepRoot, '.bicep')) {
      const compiled = spawnSync(az, ['bicep', 'build', '--file', file, '--stdout'], {
        cwd: root, encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
        shell: process.platform === 'win32',
      });
      if (compiled.error || compiled.status !== 0 || !compiled.stdout.trim()) {
        console.error(`FAIL: Bicep compilation ${file}: ${compiled.error?.message ?? compiled.stderr ?? 'no output'}`);
        failures.push(`Bicep compilation ${file}`);
        continue;
      }
      const target = join(templates, `${relative(bicepRoot, file)}.json`);
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, compiled.stdout);
    }
    const report = join(dir, 'report.json');
    run('Trivy compiled Bicep ARM templates', 'trivy', [
      'config', '--disable-telemetry', '--include-non-failures', '--format', 'json',
      '--output', report, templates,
    ]);
    run('Verify ARM scanner produced checks', process.execPath, ['scripts/check-arm-report.mjs', report]);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
  for (const dir of ['concept/apps/api', 'concept/apps/web', 'concept/tests/unit', 'concept/tests/e2e']) {
    run(`npm audit ${dir}`, npm, ['--prefix', dir, 'audit', '--audit-level=high']);
  }
  run('Python dependency audit', python, ['-m', 'pip_audit', '-r', 'concept/tests/performance/requirements.txt']);
}

async function integration() {
  if (process.env.LOCAL_VERIFY_ALLOW_MUTATIONS !== '1') {
    console.error('FAIL: integration and load tests require LOCAL_VERIFY_ALLOW_MUTATIONS=1 and an isolated local stack.');
    failures.push('Integration and load tests not authorized');
    return;
  }
  try {
    for (const url of ['http://localhost:3000/api/health', 'http://localhost:5173/']) {
      const response = await fetch(url, { signal: AbortSignal.timeout(5000) });
      if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
    }
  } catch (error) {
    console.error(`FAIL: local stack health: ${error.message}`);
    failures.push('Local stack health');
    return;
  }
  run('Playwright integration tests', npm, ['--prefix', 'concept/tests/e2e', 'run', 'test:e2e'], {
    env: { ...process.env, PLAYWRIGHT_SKIP_WEBSERVER: '1', PLAYWRIGHT_HTML_OPEN: 'never' },
  });
  const output = join(root, `concept/tests/performance/results/local-verify-${process.pid}`);
  mkdirSync(dirname(output), { recursive: true });
  if (run('Local Locust load test', python, ['-m', 'locust', '-f', 'concept/tests/performance/locustfile.py', '--host', 'http://localhost:3000', '--headless', '-u', '5', '-r', '5', '-t', '30s', '--csv', output, '--exit-code-on-error', '1'])) {
    run('Local Locust thresholds', python, ['scripts/check-locust.py', `${output}_stats.csv`]);
  }
}

function images() {
  for (const app of ['api', 'web']) {
    const tag = `local-verify-taskify-${app}:scan-${process.pid}`;
    if (run(`Build ${app} image`, 'docker', ['build', '-t', tag, '-f', `concept/apps/${app}/Dockerfile`, `concept/apps/${app}`])) {
      run(`Scan ${app} image`, 'trivy', ['image', '--disable-telemetry', '--severity', 'HIGH,CRITICAL', '--exit-code', '1', tag]);
    }
  }
}

if (!['--fast', '--unit', '--static', '--full'].includes(mode)) {
  console.error('Usage: npm run local-verify -- [--fast|--unit|--static|--full]');
  process.exitCode = 2;
} else {
  if (mode === '--fast' || mode === '--full') fast();
  if (mode === '--unit' || mode === '--full') unit();
  if (mode === '--static' || mode === '--full') staticChecks();
  if (mode === '--full') {
    run('Web type check and production build', npm, ['--prefix', 'concept/apps/web', 'run', 'build']);
    await integration();
    images();
  }
  if (failures.length) {
    console.error(`\nVerification failed or could not run: ${failures.join(', ')}`);
    process.exitCode = 1;
  } else {
    console.log(`\n${mode} checks passed.`);
  }
}
