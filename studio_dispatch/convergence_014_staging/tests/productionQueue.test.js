import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const RUNNER = path.join(PROJECT_ROOT, 'scripts', 'hq_production_queue_runner.py');
const VOICE = process.env.CRUSH3D_RYAN_VOICE_WAV;

test('Parallel 018-1: technical slate preview, verified voice, durable SQLite receipt and safe replay', { skip: !VOICE && 'Approved WAV path not supplied' }, (t) => {
  const OUT_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'crush3d-preview-'));
  t.after(() => fs.rmSync(OUT_DIR, { recursive: true, force: true }));
  const args = [RUNNER, OUT_DIR, '--voice', VOICE];
  const stdout = execFileSync('python3', args, { encoding: 'utf8', timeout: 150000 });
  const proof = JSON.parse(stdout);

  assert.equal(proof.episode_id, 'EP01_COONES');
  assert.equal(proof.video_codec, 'h264');
  assert.equal(proof.audio_codec, 'aac');
  assert.equal(proof.resolution, '1920x1080');
  assert.ok(proof.duration_sec >= 18.0, `Expected >= 18s duration, got ${proof.duration_sec}`);
  assert.equal(proof.artifact_kind, 'technical_slate_preview');
  assert.equal(proof.episode_complete, false);
  assert.equal(proof.private_only, true);
  assert.equal(proof.paid_cloud_spend_usd, 0.0);

  const logPath = path.join(OUT_DIR, 'EP01_COONES_EXECUTION_LOG.json');
  const log = JSON.parse(fs.readFileSync(logPath, 'utf8'));
  const actions = log.queue_journal.map((e) => e.action);
  assert.deepEqual(actions, ['queued', 'claimed', 'complete']);
  assert.equal(log.governance.publication_enabled, false);
  assert.equal(log.governance.additional_spending_enabled, false);
  assert.equal(log.governance.ryan_appearance_blocked, true);
  const replay = JSON.parse(execFileSync('python3', args, { encoding: 'utf8', timeout: 20000 }));
  assert.deepEqual(replay, proof);
  assert.deepEqual(JSON.parse(fs.readFileSync(logPath, 'utf8')).queue_journal.map(e => e.action), actions);
});

test('Preview fails closed for wrong voice; no job database is created', (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'crush3d-rejected-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const wrong = path.join(root, 'invalid.wav');
  fs.writeFileSync(wrong, 'invalid audio');
  const out = path.join(root, 'output');
  assert.throws(() => execFileSync('python3', [RUNNER, out, '--voice', wrong], { stdio: 'pipe', timeout: 10000 }), /Voice master SHA mismatch/);
  assert.equal(fs.existsSync(path.join(out, 'ep01_production_queue.sqlite3')), false);
});
