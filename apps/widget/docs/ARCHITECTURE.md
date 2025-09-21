# CloudCapital Widget (apps/widget)

**Goal**: A tiny always-on widget that shows AWS cost snapshots. Auth via Cognito (Hosted UI + PKCE). The UI never holds tokens; Rust stores refresh token in OS keychain and calls BFF on behalf of the user.

## Components
- UI: React + Vite. 340×180 transparent, draggable, tray-controlled.
- Auth: Host browser → Cognito → loopback to 127.0.0.1:5317 → Rust exchanges code for tokens → stores refresh token.
- Secure storage: `keyring` crate → macOS Keychain / Windows Credential Manager.
- BFF proxy: Tauri commands `bff_get` (and extend with POST). Attaches `Authorization: Bearer <access_token>`.
- Plan logic: BFF `/me` returns plan; UI toggles tabs.

## Hot files
- `src-tauri/src/main.rs` — commands, tray, PKCE, keychain, BFF proxy.
- `src/components/*` — Login, Basic, Premium.

## Build
- Dev: `npm i && npm run tauri:dev`
- Prod: `npm run tauri:build`

## Notes
- Put **1024×1024** PNG at `src-tauri/icons/icon.png` to avoid the classic build error.
- Set env: `BFF_BASE` at runtime for Rust.
