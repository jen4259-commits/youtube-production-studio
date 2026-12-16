import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const RUNNER = path.join(PROJECT_ROOT, 'scripts', 'hq_production_queue_runner.py');
const OUT_DIR = '/working_dir/c_086e09045b741d76/artifacts/file_generation/ttl=63d/output/parallel_018_ep01_output';

test('Parallel 018-1: Real production queue executes EP01_COONES private preview with ffprobe proof & SQLite journal', () => {
  const stdout = execFileSync('python3', [RUNNER, OUT_DIR], { encoding: 'utf8', timeout: 60000 });
  const proof = JSON.parse(stdout);

  assert.equal(proof.episode_id, 'EP01_COONES');
  assert.equal(proof.video_codec, 'h264');
  assert.equal(proof.audio_codec, 'aac');
  assert.equal(proof.resolution, '1920x1080');
  assert.ok(proof.duration_sec >= 18.0, `Expected >= 18s duration, got ${proof.duration_sec}`);
  assert.equal(proof.private_only, true);
  assert.equal(proof.paid_cloud_spend_usd, 0.0);

  const logPath = path.join(OUT_DIR, 'EP01_COONES_EXECUTION_LOG.json');
  const log = JSON.parse(fs.readFileSync(logPath, 'utf8'));
  const actions = log.queue_journal.map((e) => e.action);
  assert.deepEqual(actions, ['queued', 'claimed', 'complete']);
  assert.equal(log.governance.publication_enabled, false);
  assert.equal(log.governance.additional_spending_enabled, false);
  assert.equal(log.governance.ryan_appearance_blocked, true);
});
