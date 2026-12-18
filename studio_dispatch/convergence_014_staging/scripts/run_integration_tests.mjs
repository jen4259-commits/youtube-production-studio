#!/usr/bin/env node
/**
 * Cumulative integration test runner — OPERATION FIRST CONTACT
 */
import { spawn } from 'node:child_process';
import { readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const testsDir = join(root, 'tests');
const files = readdirSync(testsDir).filter((f) => f.endsWith('.test.js'));

console.log('FIRST CONTACT cumulative tests:', files.join(', '));

const child = spawn('node', ['--test', ...files.map((f) => join(testsDir, f))], {
  cwd: root,
  stdio: 'inherit'
});

child.on('exit', (code) => process.exit(code ?? 1));
