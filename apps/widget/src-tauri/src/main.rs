#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")] // hide console in release

use std::{sync::{Arc, Mutex}, thread, time::Duration};
use serde::{Deserialize, Serialize};
use tauri::{Manager, SystemTray, SystemTrayMenu, SystemTrayEvent, CustomMenuItem};
use rand::{distributions::Alphanumeric, Rng};
use sha2::{Digest, Sha256};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use tiny_http::{Server, Response};
use reqwest::blocking::Client;

const SERVICE: &str = "cloudcapital-widget";

#[derive(Deserialize)]
struct StartCfg { domain: String, client_id: String, scopes: String, redirect: String }

#[derive(Default)]
struct TokenState { access_token: Option<String>, refresh_token: Option<String> }

fn set_refresh_token(account: &str, token: &str) -> Result<(), String> {
  let entry = keyring::Entry::new(SERVICE, account).map_err(|e| e.to_string())?;
  entry.set_password(token).map_err(|e| e.to_string())
}
fn get_refresh_token(account: &str) -> Result<String, String> {
  let entry = keyring::Entry::new(SERVICE, account).map_err(|e| e.to_string())?;
  entry.get_password().map_err(|e| e.to_string())
}
fn clear_refresh_token(account: &str) -> Result<(), String> {
  let entry = keyring::Entry::new(SERVICE, account).map_err(|e| e.to_string())?;
  let _ = entry.delete_password();
  Ok(())
}

fn random_string(len: usize) -> String { rand::thread_rng().sample_iter(&Alphanumeric).take(len).map(char::from).collect() }

#[tauri::command]
fn logout_and_clear(state: tauri::State<Arc<Mutex<TokenState>>>) -> Result<(), String> {
  clear_refresh_token("cognito").ok();
  let mut s = state.lock().unwrap();
  s.access_token = None; s.refresh_token = None; Ok(())
}

#[tauri::command]
fn start_cognito_pkce(cfg: StartCfg, state: tauri::State<Arc<Mutex<TokenState>>>) -> Result<(), String> {
  // 1) PKCE values
  let verifier = random_string(64);
  let code_challenge = {
    let digest = Sha256::digest(verifier.as_bytes());
    URL_SAFE_NO_PAD.encode(digest)
  };
  let state_val = random_string(24);

  // 2) Build authorize URL
  let authorize = format!(
    "{domain}/oauth2/authorize?client_id={cid}&response_type=code&redirect_uri={redir}&scope={scopes}&code_challenge_method=S256&code_challenge={cc}&state={st}",
    domain = cfg.domain.trim_end_matches('/'),
    cid = urlencoding::encode(&cfg.client_id),
    redir = urlencoding::encode(&cfg.redirect),
    scopes = urlencoding::encode(&cfg.scopes),
    cc = code_challenge,
    st = state_val
  );

  // 3) Start a tiny loopback listener to capture the code
  thread::spawn(move || {
    let server = Server::http("127.0.0.1:5317").expect("bind 5317");
    let client = Client::builder().build().unwrap();

    // Open browser
    let _ = open::that(&authorize);

    // Single-request server
    if let Ok(mut req) = server.recv() {
      let url = format!("http://localhost:5317{}", req.url());
      let parsed = url::Url::parse(&url).unwrap();
      let code = parsed.query_pairs().find(|(k,_)| k == "code").map(|(_,v)| v.to_string());
      let state_q = parsed.query_pairs().find(|(k,_)| k == "state").map(|(_,v)| v.to_string());

      let mut ok = false;
      if let (Some(code), Some(st)) = (code, state_q) {
        if st == state_val {
          // 4) Token exchange
          let token_url = format!("{}/oauth2/token", cfg.domain.trim_end_matches('/'));
          let form = [
            ("grant_type", "authorization_code"),
            ("client_id", cfg.client_id.as_str()),
            ("code", code.as_str()),
            ("redirect_uri", cfg.redirect.as_str()),
            ("code_verifier", verifier.as_str()),
          ];
          if let Ok(resp) = client.post(token_url).form(&form).send() {
            if let Ok(json) = resp.json::<serde_json::Value>() {
              let mut s = state.inner().lock().unwrap();
              s.access_token = json.get("access_token").and_then(|v| v.as_str()).map(|s| s.to_string());
              if let Some(rt) = json.get("refresh_token").and_then(|v| v.as_str()) {
                let _ = set_refresh_token("cognito", rt);
                s.refresh_token = Some(rt.to_string());
              }
              ok = s.access_token.is_some();
            }
          }
        }
      }
      let body = if ok { "You can close this window." } else { "Login failed. Check the app logs." };
      let _ = req.respond(Response::from_string(body));
      // Give the response a moment, then close the temp server by dropping it
      thread::sleep(Duration::from_millis(200));
    }
  });

  Ok(())
}

#[tauri::command]
fn bff_get(path: String, params: Option<serde_json::Value>, state: tauri::State<Arc<Mutex<TokenState>>>) -> Result<serde_json::Value, String> {
  let s = state.lock().unwrap();
  let access = s.access_token.clone().ok_or("Not logged in")?;
  let base = std::env::var("BFF_BASE").unwrap_or_else(|_| "http://localhost:4000".into());
  let url = format!("{}{}", base, path);
  let client = Client::builder().build().map_err(|e| e.to_string())?;
  let mut req = client.get(&url).bearer_auth(access);
  if let Some(p) = params { if let Some(obj) = p.as_object() { req = req.query(&obj); } }
  let resp = req.send().map_err(|e| e.to_string())?;
  let status = resp.status().as_u16();
  let text = resp.text().map_err(|e| e.to_string())?;
  Ok(serde_json::json!({ "status": status, "body": text }))
}

fn build_tray() -> SystemTray {
  let show = CustomMenuItem::new("show".to_string(), "Show");
  let hide = CustomMenuItem::new("hide".to_string(), "Hide");
  let stay = CustomMenuItem::new("stay".to_string(), "Toggle Stay-on-top");
  let quit = CustomMenuItem::new("quit".to_string(), "Quit");
  let menu = SystemTrayMenu::new().add_item(show).add_item(hide).add_item(stay).add_item(quit);
  SystemTray::new().with_menu(menu)
}

fn main() {
  let state = Arc::new(Mutex::new(TokenState::default()));

  tauri::Builder::default()
    .manage(state)
    .system_tray(build_tray())
    .on_system_tray_event(|app, event| match event {
      SystemTrayEvent::MenuItemClick { id, .. } => {
        let win = app.get_window("main").unwrap();
        match id.as_str() {
          "show" => { let _ = win.show(); let _ = win.unminimize(); let _ = win.set_focus(); },
          "hide" => { let _ = win.hide(); },
          "stay" => { let cur = win.is_always_on_top().unwrap_or(false); let _ = win.set_always_on_top(!cur); },
          "quit" => { std::process::exit(0); },
          _ => {}
        }
      }
      _ => {}
    })
    .invoke_handler(tauri::generate_handler![start_cognito_pkce, bff_get, logout_and_clear])
    .run(tauri::generate_context!())
    .expect("error while running tauri application");
}
