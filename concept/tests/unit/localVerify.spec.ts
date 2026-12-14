import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync, copyFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { resultFor, shouldCheck } from '../../../.github/hooks/scripts/local-verify-hook.mjs';
import { isKnownGeneratedQueueSchemaGap } from '../../../scripts/check-workflows.mjs';

const root = resolve(import.meta.dirname, '../../..');
const temporary: string[] = [];

function tempDir() {
  const dir = mkdtempSync(join(tmpdir(), 'taskify-verify-'));
  temporary.push(dir);
  return dir;
}

afterEach(() => {
  for (const dir of temporary.splice(0)) rmSync(dir, { recursive: true, force: true });
});

describe('local verification hooks', () => {
  it('runs after edits and shell tools, not reads', () => {
    expect(shouldCheck('apply_patch')).toBe(true);
    expect(shouldCheck('powershell')).toBe(true);
    expect(shouldCheck('view')).toBe(false);
  });

  it('blocks once on failed full verification and reports fast failures', () => {
    expect(resultFor('stop', false)).toMatchObject({ decision: 'block' });
    expect(resultFor('stop', false, true)).toEqual({});
    expect(resultFor('post', false)).toHaveProperty('additionalContext');
    expect(resultFor('stop', true)).toEqual({});
  });

  it('returns valid hook JSON for an unrelated tool', () => {
    const hook = join(root, '.github/hooks/scripts/local-verify-hook.mjs');
    const result = spawnSync(process.execPath, [hook, 'post'], {
      input: JSON.stringify({ toolName: 'view' }), encoding: 'utf8', cwd: root,
    });
    expect(result.status).toBe(0);
    expect(JSON.parse(result.stdout)).toEqual({});
  });

  it('fails closed when the security tools are missing', () => {
    const dir = tempDir();
    const result = spawnSync(process.execPath, [join(root, 'scripts/local-verify.mjs'), '--static'], {
      cwd: root, env: { ...process.env, PATH: dir }, encoding: 'utf8',
    });
    expect(result.status).not.toBe(0);
    expect(result.stderr).toContain('Verification failed or could not run');
  });

  it('detects an introduced JavaScript syntax error', () => {
    const dir = tempDir();
    mkdirSync(join(dir, 'scripts'), { recursive: true });
    mkdirSync(join(dir, '.github/hooks/scripts'), { recursive: true });
    mkdirSync(join(dir, 'concept/apps/api/src'), { recursive: true });
    copyFileSync(join(root, 'scripts/local-verify.mjs'), join(dir, 'scripts/local-verify.mjs'));
    copyFileSync(join(root, 'scripts/check-arm-report.mjs'), join(dir, 'scripts/check-arm-report.mjs'));
    copyFileSync(join(root, 'scripts/check-workflows.mjs'), join(dir, 'scripts/check-workflows.mjs'));
    copyFileSync(join(root, '.github/hooks/scripts/local-verify-hook.mjs'), join(dir, '.github/hooks/scripts/local-verify-hook.mjs'));
    execFileSync('git', ['init', '-q', dir]);
    writeFileSync(join(dir, 'concept/apps/api/src/broken.js'), 'const = ;\n');
    const result = spawnSync(process.execPath, [join(dir, 'scripts/local-verify.mjs'), '--fast'], {
      cwd: dir, encoding: 'utf8', env: { ...process.env, PR_BASE_SHA: '' },
    });
    expect(result.status).not.toBe(0);
    expect(result.stderr).toContain('JavaScript syntax');
  });
});

describe('workflow lint compatibility', () => {
  it('fails when ShellCheck is unavailable instead of silently omitting shell analysis', () => {
    const result = spawnSync(process.execPath, [join(root, 'scripts/check-workflows.mjs')], {
      cwd: root, env: { ...process.env, PATH: tempDir() }, encoding: 'utf8',
    });
    expect(result.status).not.toBe(0);
    expect(result.stderr).toContain('ShellCheck is required');
  });

  it('recognizes only the generated queue schema gap', () => {
    const gap = {
      filepath: '.github/workflows/example.lock.yml',
      kind: 'syntax-check',
      message: 'unexpected key "queue" for "concurrency" section. expected one of "cancel-in-progress", "group"',
      snippet: '      queue: max\n      ^~~~~~',
    };
    expect(isKnownGeneratedQueueSchemaGap(gap)).toBe(true);
    expect(isKnownGeneratedQueueSchemaGap({ ...gap, filepath: '.github/workflows/example.yml' })).toBe(false);
    expect(isKnownGeneratedQueueSchemaGap({ ...gap, snippet: 'queue: invalid\n^~~~~~' })).toBe(false);
    expect(isKnownGeneratedQueueSchemaGap({ ...gap, kind: 'shellcheck' })).toBe(false);
  });
});

describe('ARM scan evidence', () => {
  it.each([
    ['missing report', undefined, false],
    ['empty result', { Results: [] }, false],
    ['unrelated result', { Results: [{ Type: 'dockerfile', Misconfigurations: [{}] }] }, false],
    ['evaluated ARM check', { Results: [{ Type: 'azure-arm', Misconfigurations: [{ Status: 'PASS' }] }] }, true],
    ['medium finding', { Results: [{ Type: 'azure-arm', Misconfigurations: [{ Status: 'FAIL', Severity: 'MEDIUM' }] }] }, true],
    ['critical finding', { Results: [{ Type: 'azure-arm', Misconfigurations: [{ Status: 'FAIL', Severity: 'CRITICAL' }] }] }, false],
  ])('handles %s', (_name, report, passes) => {
    const file = join(tempDir(), 'report.json');
    if (report) writeFileSync(file, JSON.stringify(report));
    const result = spawnSync(process.execPath, [join(root, 'scripts/check-arm-report.mjs'), file], { encoding: 'utf8' });
    expect(result.status === 0).toBe(passes);
  });
});

describe('local load evidence', () => {
  it.each([
    ['healthy', 'GET,GET /api/health,100,0,100\n,Aggregated,100,0,100\n', true],
    ['threshold boundary', 'GET,GET /api/health,100,0,500\n,Aggregated,100,0,500\n', false],
    ['missing requests', ',Aggregated,0,0,0\n', false],
    ['failure rate boundary', 'GET,GET /api/health,100,1,100\n,Aggregated,100,1,100\n', false],
  ])('checks %s', (_name, rows, passes) => {
    const csv = join(tempDir(), 'stats.csv');
    writeFileSync(csv, `Type,Name,Request Count,Failure Count,95%\n${rows}`);
    const python = process.platform === 'win32' ? 'python' : 'python3';
    const result = spawnSync(python, [join(root, 'scripts/check-locust.py'), csv], { encoding: 'utf8' });
    expect(result.status === 0).toBe(passes);
  });
});
