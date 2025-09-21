use keyring::Entry;

const SERVICE: &str = "cloudcapital-widget-test";
const USER: &str = "refresh";

pub fn save_refresh(token: &str) -> Result<(), keyring::Error> {
  Entry::new(SERVICE, USER)?.set_password(token)
}
pub fn load_refresh() -> Result<String, keyring::Error> {
  Entry::new(SERVICE, USER)?.get_password()
}
pub fn delete_refresh() -> Result<(), keyring::Error> {
  Entry::new(SERVICE, USER)?.delete_password()
}
