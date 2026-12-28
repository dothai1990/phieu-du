# characters.js

Cập nhật: 2026-12-21

Chọn và nạp nhân vật (D19): `wantedChar()` (URL ?char=chimlac|hac|co|bocau nếu hợp lệ (`Object.hasOwn`), không thì localStorage `hoguom.char` nếu hợp lệ, không thì mặc định), `saveChar(id)`, class `Characters` (`get(id)` nạp `assets/characters/<id>.glb` theo yêu cầu bằng GLTFLoader + meshopt, cache; `bocau` dùng `assets.pigeon`; thiếu file -> null -> chim tạm). Đường file lấy từ `manifest.files.characters.list[id].file`, thiếu thì `CFG.chars[id].file`.

## Liên quan
- config.js (`CFG.chars`), pigeon.js (`init`), main.js, three GLTFLoader.

## Được dùng bởi
- main.js
