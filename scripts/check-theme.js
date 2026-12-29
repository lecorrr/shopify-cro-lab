// Runs Shopify's own theme linter with every rule it has. Any finding fails the check.
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Severity } from '@shopify/theme-check-common';
import { check } from '@shopify/theme-check-node';

const theme = fileURLToPath(new URL('../theme', import.meta.url));
const findings = await check(theme);

for (const { uri, start, check: rule, message, severity } of findings) {
  const file = path.relative(theme, fileURLToPath(uri));
  console.log(`${file}:${start.line + 1} ${Severity[severity]} ${rule}: ${message}`);
}
console.log(`theme: ${findings.length} findings`);
process.exitCode = findings.length > 0 ? 1 : 0;
