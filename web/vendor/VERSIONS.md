# Vendored libraries (no CDN at runtime)

Downloaded 2026-12-17 with PowerShell Invoke-WebRequest from jsDelivr. Both MIT licensed (LICENSE files beside them).

| Package | Version | Source URL |
|---|---|---|
| three | 0.187.0 | https://cdn.jsdelivr.net/npm/three@0.187.0/ |
| three-mesh-bvh | 0.10.1 | https://cdn.jsdelivr.net/npm/three-mesh-bvh@0.10.1/build/index.module.js |

Files taken from three@0.187.0 (same relative paths under `vendor/three/`):
- `build/three.module.js`, `build/three.core.js`
- `examples/jsm/loaders/`: GLTFLoader, DRACOLoader, KTX2Loader
- `examples/jsm/libs/meshopt_decoder.module.js`
- `examples/jsm/libs/draco/gltf/`: draco_decoder.js, draco_decoder.wasm, draco_wasm_wrapper.js
- `examples/jsm/libs/basis/`: basis_transcoder.js, basis_transcoder.wasm (KTX2)
- `examples/jsm/objects/`: Sky.js, Water.js
- `examples/jsm/utils/`: BufferGeometryUtils.js, SkeletonUtils.js

Import map (index.html): `three` -> vendor/three/build/three.module.js, `three/addons/` -> vendor/three/examples/jsm/, `three-mesh-bvh` -> vendor/three-mesh-bvh/index.module.js.
CSM was not vendored: the game uses one directional shadow that follows the bird.

## Thêm 2026-12-18 (ánh sáng thật hơn, SPEC D14)
Tải từ jsDelivr bằng Python urllib (TLS bình thường), cùng three@0.187.0, cùng đường dẫn tương đối dưới `vendor/three/examples/jsm/`:
- `postprocessing/`: EffectComposer, RenderPass, ShaderPass, Pass, MaskPass, OutputPass, GTAOPass, UnrealBloomPass, FXAAPass, SMAAPass
- `shaders/`: CopyShader, OutputShader, GTAOShader, PoissonDenoiseShader, FXAAShader, SMAAShader, LuminosityHighPassShader
- `math/SimplexNoise.js` (GTAOPass cần), `loaders/EXRLoader.js`, `loaders/HDRLoader.js` (chưa dùng), `libs/fflate.module.js` (EXRLoader cần)

## HDRI bầu trời
| Tệp | Nguồn | Giấy phép |
|---|---|---|
| `assets/env/DaySkyHDRI063B_2K.exr` | ambientCG "Day Sky HDRI 063 B", bản 2K, https://ambientcg.com/a/DaySkyHDRI063B (tải 2026-12-18 từ https://ambientcg.com/get?file=DaySkyHDRI063B_2K.zip) | CC0 |

Chọn vì mặt trời cao ~18-19 độ (khớp nắng chiều `CFG.sunElevationDeg` = 18), trời ít mây, hơi mù. Poly Haven (dl.polyhaven.org) vẫn trả 503 ngày 2026-12-18 nên dùng ambientCG.

## Thêm 2026-12-18 (mức Tối đa, SPEC D22)
- three@0.187.0 `examples/jsm/csm/`: CSM.js, CSMFrustum.js, CSMShader.js (bóng đổ nhiều tầng; tải bằng Python urllib từ jsDelivr, TLS bình thường). Dòng "CSM was not vendored" ở trên chỉ đúng cho Thấp/Cao.
- `assets/env/DaySkyHDRI063B_4K.exr`: cùng bầu trời ambientCG "Day Sky HDRI 063 B" bản 4K (14,7 MB), CC0, https://ambientcg.com/a/DaySkyHDRI063B ; tải bằng `pipeline/fetch_hires.py` (https://ambientcg.com/get?file=DaySkyHDRI063B_4K.zip).
- `assets/ground_hi/*.jpg`: bản 2K của Grass004 / Grass001 / Grass003 / Ground037 (ambientCG, CC0), cùng tên file với `assets/ground/`; cùng script.
