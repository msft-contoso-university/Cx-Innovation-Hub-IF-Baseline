import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export function isKnownGeneratedQueueSchemaGap(finding) {
  const path = finding.filepath?.replaceAll('\\', '/');
  return /^\.github\/workflows\/[^/]+\.lock\.yml$/.test(path ?? '')
    && finding.kind === 'syntax-check'
    && finding.message === 'unexpected key "queue" for "concurrency" section. expected one of "cancel-in-progress", "group"'
    && finding.snippet?.trimStart().startsWith('queue: max\n');
}

if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const shellcheck = spawnSync('shellcheck', ['--version'], { encoding: 'utf8' });
  if (shellcheck.error || shellcheck.status !== 0) {
    console.error(`FAIL: ShellCheck is required for workflow lint: ${shellcheck.error?.message ?? shellcheck.stderr}`);
    process.exit(1);
  }
  const result = spawnSync('actionlint', ['-format', '{{json .}}'], { encoding: 'utf8' });
  if (result.error || ![0, 1].includes(result.status)) {
    console.error(`FAIL: actionlint could not run: ${result.error?.message ?? result.stderr}`);
    process.exitCode = 1;
  } else {
    try {
      const findings = JSON.parse(result.stdout);
      if (!Array.isArray(findings)) throw new Error('expected an array of findings');
      const gaps = findings.filter(isKnownGeneratedQueueSchemaGap);
      const errors = findings.filter((finding) => !isKnownGeneratedQueueSchemaGap(finding));
      if (result.status !== 0 && findings.length === 0) {
        throw new Error('actionlint failed without reporting findings');
      }
      if (gaps.length) {
        console.warn(`actionlint 1.7.12 does not recognize queue: max in ${gaps.length} generated workflow locations.`);
      }
      for (const finding of errors) {
        console.error(`${finding.filepath}:${finding.line}:${finding.column}: ${finding.message} [${finding.kind}]`);
      }
      if (errors.length) process.exitCode = 1;
    } catch (error) {
      console.error(`FAIL: could not read actionlint findings: ${error.message}`);
      process.exitCode = 1;
    }
  }
}
