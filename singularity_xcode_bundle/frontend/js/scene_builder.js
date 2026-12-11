// SINGULARITY ENGINE R&D — Zero-Cost Procedural Scene Prompt Builder & Unlimited Asset Pool
import * as THREE from "three";
import { buildArticulatedCharacter, buildLibraryProp } from "./character_library.js";

const ARCHETYPE_CYCLE = ["host_karma", "host_justice", "detective_noir", "runner_crush"];
const PROP_CYCLE = ["camera_rig", "evidence_desk", "street_lamp"];
const TOTAL_ASSETS = 10000000;

const FAMILIES = [
  { prefix: "CharRig", label: "Character Rig", kind: "character" },
  { prefix: "SetWall", label: "Stage Wall & Arch", kind: "prop_wall" },
  { prefix: "LampRig", label: "Cinema Light & Lamp", kind: "prop_lamp" },
  { prefix: "DeskProp", label: "Evidence & Studio Desk", kind: "prop_desk" },
  { prefix: "SplatScan", label: "3DGS Spatial Cloud", kind: "splat_demo" },
];

function disposeManagedNode(obj) {
  obj.traverse((node) => {
    if (node.geometry && typeof node.geometry.dispose === "function") {
      node.geometry.dispose();
    }
    const mats = Array.isArray(node.material) ? node.material : (node.material ? [node.material] : []);
    mats.forEach((m) => {
      if (m && typeof m.dispose === "function") {
        m.dispose();
      }
    });
  });
}

export function buildSceneFromPrompt(sceneGroup, promptText, lookdev = "noir") {
  // Remove and dispose only prior prompt-generated nodes; keep caller children intact
  const managed = sceneGroup.children.filter((c) => c.userData && c.userData.promptManaged);
  managed.forEach((c) => {
    sceneGroup.remove(c);
    disposeManagedNode(c);
  });

  const p = (promptText || "").toLowerCase();
  const isRainOrNight = p.includes("rain") || p.includes("night") || p.includes("noir") || p.includes("alley") || p.includes("crime");
  const isStudioOrNews = p.includes("studio") || p.includes("news") || p.includes("anchor") || p.includes("desk") || p.includes("broadcast");
  const isCityOrStreet = p.includes("city") || p.includes("street") || p.includes("intersection") || p.includes("road") || p.includes("downtown");
  const isForestOrOutdoor = p.includes("forest") || p.includes("woods") || p.includes("park") || p.includes("field") || p.includes("hill");

  const wallColor = isRainOrNight ? 0x1e293b : (isStudioOrNews ? 0x172554 : (isForestOrOutdoor ? 0x14532d : 0x334155));
  const accentColor = isRainOrNight ? 0xf97316 : (isStudioOrNews ? 0x38bdf8 : (isForestOrOutdoor ? 0x4ade80 : 0xfacc15));

  const wallMat = new THREE.MeshStandardMaterial({ color: wallColor, roughness: 0.55, metalness: 0.25 });
  const accentMat = new THREE.MeshStandardMaterial({
    color: accentColor, emissive: accentColor, emissiveIntensity: 0.45, roughness: 0.25,
  });

  let createdCount = 0;
  const addManaged = (obj) => {
    obj.userData = { ...(obj.userData || {}), promptManaged: true };
    sceneGroup.add(obj);
    createdCount++;
    return obj;
  };

  const backWall = new THREE.Mesh(new THREE.BoxGeometry(26, 7.5, 0.5), wallMat);
  backWall.position.set(0, 3.75, -9.5);
  backWall.receiveShadow = true;
  addManaged(backWall);

  const leftWall = new THREE.Mesh(new THREE.BoxGeometry(0.5, 6.5, 20), wallMat);
  leftWall.position.set(-12.5, 3.25, 0);
  leftWall.receiveShadow = true;
  addManaged(leftWall);

  const rightWall = new THREE.Mesh(new THREE.BoxGeometry(0.5, 6.5, 20), wallMat);
  rightWall.position.set(12.5, 3.25, 0);
  rightWall.receiveShadow = true;
  addManaged(rightWall);

  const headerBar = new THREE.Mesh(new THREE.BoxGeometry(14, 0.28, 0.6), accentMat);
  headerBar.position.set(0, 5.4, -9.1);
  addManaged(headerBar);

  const count = (isCityOrStreet || isRainOrNight) ? 8 : 6;
  for (let i = 0; i < count; i++) {
    const spread = ((i / Math.max(count - 1, 1)) - 0.5) * 18;
    const zPos = (i % 2 === 0) ? -6.8 : -3.8;
    if (isForestOrOutdoor) {
      const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(0.22, 0.35, 3.2, 8),
        new THREE.MeshStandardMaterial({ color: 0x451a03, roughness: 0.9 })
      );
      trunk.position.set(spread, 1.6, zPos);
      const canopy = new THREE.Mesh(
        new THREE.ConeGeometry(1.45, 3.2, 8),
        new THREE.MeshStandardMaterial({ color: 0x166534, roughness: 0.75 })
      );
      canopy.position.set(spread, 4.2, zPos);
      addManaged(trunk);
      addManaged(canopy);
    } else {
      const pillar = new THREE.Mesh(new THREE.BoxGeometry(1.6, 4.4, 1.6), wallMat);
      pillar.position.set(spread, 2.2, zPos);
      pillar.castShadow = true;
      pillar.receiveShadow = true;
      const trim = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.14, 1.72), accentMat);
      trim.position.set(spread, 4.35, zPos);
      addManaged(pillar);
      addManaged(trim);
    }
  }

  if (isStudioOrNews) {
    const desk = buildLibraryProp("evidence_desk");
    desk.position.set(0, 0, -2.5);
    addManaged(desk);
  }
  const lampA = buildLibraryProp("street_lamp");
  lampA.position.set(-5.5, 0, -4.5);
  const lampB = buildLibraryProp("street_lamp");
  lampB.position.set(5.5, 0, -4.5);
  addManaged(lampA);
  addManaged(lampB);

  if (isRainOrNight) {
    const drops = 900;
    const positions = new Float32Array(drops * 3);
    for (let i = 0; i < drops; i++) {
      positions[i * 3 + 0] = (Math.random() - 0.5) * 24;
      positions[i * 3 + 1] = Math.random() * 9;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 18;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const pts = new THREE.Points(
      geo,
      new THREE.PointsMaterial({ color: 0x93c5fd, size: 0.09, transparent: true, opacity: 0.75 })
    );
    pts.name = "SceneRainDrops";
    addManaged(pts);
  }

  return { setName: promptText.trim() || "Custom Stage", lookdev, propCount: createdCount };
}

function _buildAssetAt(index) {
  const fam = FAMILIES[index % FAMILIES.length];
  const variantNum = Math.floor(index / FAMILIES.length) + 1;
  const name = `${fam.label} #${variantNum.toLocaleString()}`;
  const archetype = ARCHETYPE_CYCLE[index % ARCHETYPE_CYCLE.length];
  const preset = PROP_CYCLE[index % PROP_CYCLE.length];
  const hueHex = `#${(((index * 2654435761) >>> 0) & 0xffffff).toString(16).padStart(6, "0")}`;
  return { id: `${fam.prefix}_${index}`, name, category: fam.label, kind: fam.kind, archetype, preset, colorHex: hueHex };
}

export function buildUnlimitedAssetCatalog(page = 0, pageSize = 24, filterText = "") {
  const safePage = Math.max(0, page);
  const q = filterText.trim().toLowerCase();
  const items = [];
  if (!q) {
    const start = safePage * pageSize;
    for (let offset = 0; offset < pageSize && start + offset < TOTAL_ASSETS; offset++) {
      items.push(_buildAssetAt(start + offset));
    }
    return { totalCatalogCount: TOTAL_ASSETS, page: safePage, pageSize, items };
  }
  const maxProbe = 4096;
  const stride = Math.max(1, Math.floor(TOTAL_ASSETS / maxProbe));
  const matches = [];
  for (let pIdx = 0; pIdx < maxProbe && matches.length < (safePage + 1) * pageSize; pIdx++) {
    const candidateIdx = (pIdx * stride) % TOTAL_ASSETS;
    const item = _buildAssetAt(candidateIdx);
    if (item.name.toLowerCase().includes(q) || item.category.toLowerCase().includes(q)) {
      matches.push(item);
    }
  }
  return { totalCatalogCount: TOTAL_ASSETS, page: safePage, pageSize, items: matches.slice(safePage * pageSize, (safePage + 1) * pageSize) };
}

export function instantiateCatalogAsset(asset, position = { x: 0, y: 0, z: 0 }) {
  const px = position.x || 0, py = position.y || 0, pz = position.z || 0;
  if (asset.kind === "character") {
    const rig = buildArticulatedCharacter(asset.archetype || "host_karma");
    rig.position.set(px, py, pz);
    return rig;
  }
  if (asset.kind === "prop_wall") {
    const mat = new THREE.MeshStandardMaterial({ color: new THREE.Color(asset.colorHex || "#334155"), roughness: 0.55, metalness: 0.2 });
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(2.4, 3.2, 0.35), mat);
    mesh.position.set(px, py + 1.6, pz);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    return mesh;
  }
  const propKind =
    asset.kind === "prop_desk" ? "evidence_desk" :
    asset.kind === "prop_lamp" ? "street_lamp" :
    (asset.preset || "camera_rig");
  const prop = buildLibraryProp(propKind);
  prop.position.set(px, py, pz);
  return prop;
}
