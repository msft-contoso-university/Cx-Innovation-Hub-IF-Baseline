import { readFileSync } from 'node:fs';

try {
  const report = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const checks = (report.Results ?? [])
    .filter((result) => result.Type === 'azure-arm')
    .flatMap((result) => (result.Misconfigurations ?? [])
      .map((check) => ({ ...check, target: result.Target })));
  if (checks.length === 0) throw new Error('Trivy evaluated no ARM misconfiguration checks');
  const failures = checks.filter((check) =>
    check.Status === 'FAIL' && ['HIGH', 'CRITICAL'].includes(check.Severity));
  for (const check of failures) {
    console.error(`${check.target}: ${check.ID}: ${check.Title}`);
  }
  console.log(`Trivy evaluated ${checks.length} ARM checks (${failures.length} failed).`);
  if (failures.length) process.exitCode = 1;
} catch (error) {
  console.error(`FAIL: ARM scan evidence: ${error.message}`);
  process.exitCode = 1;
}
