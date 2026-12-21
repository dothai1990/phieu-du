// D19 character choice + loading. Ids/params live in CFG.chars (config.js); glb files in assets/characters/ (manifest.files.characters.list).
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { CFG } from './config.js';

const BASE = new URL('../assets/', import.meta.url).href;
const KEY = 'hoguom.char';

// URL ?char=, else the saved choice, else the default
export function wantedChar() {
  const ok = (id) => typeof id === 'string' && Object.hasOwn(CFG.chars, id);
  let id = null;
  try { id = new URLSearchParams(location.search).get('char'); } catch (e) { /* no location */ }
  if (ok(id)) return id;
  try { id = localStorage.getItem(KEY); } catch (e) { /* storage blocked */ }
  return ok(id) ? id : CFG.defaultChar;
}

export function saveChar(id) { try { localStorage.setItem(KEY, id); } catch (e) { /* storage blocked */ } }

export class Characters {
  // assets: result of loadAssets (pigeon.glb is already loaded there and serves 'bocau')
  constructor(assets) {
    this.assets = assets;
    this.cache = { bocau: assets?.pigeon || null };
    this.loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  }

  file(id) {
    const m = this.assets?.manifest?.files?.characters?.list?.[id]?.file;
    return m || CFG.chars[id].file;
  }

  // gltf or null (missing file -> the caller uses the stand-in bird)
  async get(id) {
    if (Object.hasOwn(this.cache, id)) return this.cache[id];
    try {
      this.cache[id] = await this.loader.loadAsync(BASE + this.file(id));
    } catch (e) {
      console.warn('character not loaded:', id, e?.message || e);
      this.cache[id] = null;
    }
    return this.cache[id];
  }
}
