use tauri::AppHandle;
use tiny_http::{Server, Response};
use std::sync::OnceLock;
use crate::auth;

static SERVER: OnceLock<()> = OnceLock::new();

pub fn run_loopback(app: AppHandle) {
  SERVER.get_or_init(|| {
    let server = Server::http("127.0.0.1:5317").expect("bind 5317");
    for request in server.incoming_requests() {
      let url = request.url().to_string(); // e.g. /callback?code=...&state=...
      if url.starts_with("/callback") {
        let _ = request.respond(Response::from_string("You may close this window."));
        // delegate to auth
        let _ = auth::handle_callback_from_url(app.clone(), url);
      } else {
        let _ = request.respond(Response::from_string("OK"));
      }
    }
  });
}
