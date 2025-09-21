use serde::{Deserialize, Serialize};
use tauri::{command, AppHandle};
use crate::keychain;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Tokens {
    pub access_token: String,
    pub refresh_token: String,
    pub expires_at: u64,
}

#[command]
pub async fn exchange_code(app: AppHandle, code: String) -> Result<Tokens, String> {
    Err("Not implemented".to_string())
}

#[command]
pub async fn get_tokens(app: AppHandle) -> Result<Option<Tokens>, String> {
    Ok(None)
}

#[command]
pub async fn logout(app: AppHandle) -> Result<(), String> {
    keychain::delete_refresh()
        .map_err(|e| format!("Failed to delete refresh token: {}", e))?;
    Ok(())
}

pub fn handle_callback_from_url(app: AppHandle, url: String) -> Result<(), String> {
    Ok(())
}
