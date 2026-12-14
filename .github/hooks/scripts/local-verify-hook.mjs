import { spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

export function shouldCheck(toolName) {
  return /^(apply_patch|edit|create|write|str_replace_editor|bash|powershell|shell)$/i.test(toolName ?? '');
}

export function resultFor(event, passed, active = false) {
  if (passed) return {};
  if (event === 'post') return { additionalContext: 'Fast local verification failed. Fix or report the failure before finishing.' };
  if (active) return {};
  return { decision: 'block', reason: 'Full local verification failed or could not run. Fix the failures or report the blockers; do not claim success.' };
}

function execute(event, payload) {
  if (event === 'post' && !shouldCheck(payload.toolName)) return {};
  if (event === 'stop') {
    const status = spawnSync('git', ['status', '--porcelain', '--untracked-files=normal'], { encoding: 'utf8' });
    if (status.error || status.status !== 0) return resultFor(event, false, payload.stop_hook_active);
    if (!status.stdout.trim()) return {};
    if (payload.stop_hook_active) {
      console.error('Full local verification remains unresolved; report the failure rather than retrying indefinitely.');
      return {};
    }
  }
  const result = spawnSync(process.execPath, ['scripts/local-verify.mjs', event === 'post' ? '--fast' : '--full'], {
    encoding: 'utf8',
    maxBuffer: 8 * 1024 * 1024,
  });
  if (result.stdout) process.stderr.write(result.stdout);
  if (result.stderr) process.stderr.write(result.stderr);
  if (result.error) console.error(result.error.message);
  return resultFor(event, !result.error && result.status === 0, payload.stop_hook_active);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    let input = '';
    for await (const chunk of process.stdin) input += chunk;
    const event = process.argv[2];
    if (!['post', 'stop'].includes(event)) throw new Error('Invalid hook event');
    console.log(JSON.stringify(execute(event, JSON.parse(input))));
  } catch (error) {
    console.error(`Local verification hook failed: ${error.message}`);
    console.log(JSON.stringify(resultFor(process.argv[2], false)));
  }
}
