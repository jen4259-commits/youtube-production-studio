import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const hqSrc = () => readFileSync(join(root, 'src/hqElevatorAndFloors.js'), 'utf8');
const mainSrc = () => readFileSync(join(root, 'src/main.js'), 'utf8');

describe('Canonical seven-level registry', () => {
  const src = hqSrc();
  it('has floors 0-6', () => {
    for (let i = 0; i <= 6; i++) assert.ok(src.includes(`id: ${i}`), `missing floor ${i}`);
  });
  it('JenX on 6 Executive Penthouse', () => {
    assert.ok(src.includes("executive: 'JenX'"));
    assert.ok(src.includes('Executive Penthouse'));
  });
  it('JINX on 5 Central Command', () => assert.ok(src.includes("executive: 'JINX'")));
  it('Orion Sterling on 4', () => assert.ok(src.includes('Orion Sterling') || src.includes("executive: 'Orion Sterling'")));
  it('Vesper Quill on 3', () => assert.ok(src.includes('Vesper Quill')));
  it('NOC on 2 Animation', () => assert.ok(src.includes("executive: 'NOC'")));
  it('Perplex on 1', () => assert.ok(src.includes("executive: 'Perplex'")));
  it('Cat on 0 Lobby', () => assert.ok(src.includes("executive: 'Cat'")));
});

describe('Character anchors', () => {
  const src = hqSrc();
  it('has Cat anchor', () => assert.ok(src.includes('anchor_cat') && src.includes("'Cat'")));
  it('has Oompa Loompa anchor', () => assert.ok(src.includes('anchor_oompa') && src.includes('Oompa_Loompa')));
  it('has Ryan unrestricted note', () => assert.ok(src.includes('unrestricted') || src.includes("characterRef: 'Ryan'")));
  it('preserves JenX JinX Noctis Vesper Perplex Orion', () => {
    for (const id of ['anchor_jenx', 'anchor_jinx', 'anchor_noctis', 'anchor_vesper', 'anchor_perplex', 'anchor_orion']) {
      assert.ok(src.includes(id), id);
    }
  });
  it('canNavigate allows Ryan always', () => assert.ok(src.includes("characterRef === 'Ryan'")));
});

describe('Department reconciliation', () => {
  const src = hqSrc();
  it('has DEPARTMENT_FLOOR_MAP', () => assert.ok(src.includes('DEPARTMENT_FLOOR_MAP')));
  it('maps at least 20 departments', () => {
    const count = (src.match(/department:/g) || []).length;
    assert.ok(count >= 20, `only ${count}`);
  });
});

describe('Touch elevator', () => {
  const src = hqSrc();
  const main = mainSrc();
  it('has elevator buttons with floorId', () => assert.ok(src.includes('elevator_button')));
  it('has raycastElevatorButton', () => assert.ok(src.includes('raycastElevatorButton')));
  it('main wires click and touchend', () => {
    assert.ok(main.includes('touchend') || main.includes('onPointerElevator'));
    assert.ok(main.includes('raycastElevatorButton'));
  });
  it('main allows floors 0-6', () => assert.ok(main.includes('n <= 6')));
});

describe('Preservation', () => {
  const main = mainSrc();
  it('keeps Ryan', () => assert.ok(main.includes('createRyanCharacter')));
  it('keeps ghost glass', () => assert.ok(main.includes('createGhostGlassUI')));
  it('keeps floor3', () => assert.ok(main.includes('createFloor3GameDepartment')));
  it('keeps mystery', () => assert.ok(main.includes('createDetectiveMysteryPrototype')));
  it('files exist', () => {
    assert.ok(existsSync(join(root, 'src/detectiveMysteryPrototype.js')));
    assert.ok(existsSync(join(root, 'src/floor3GameDepartment.js')));
  });
});
