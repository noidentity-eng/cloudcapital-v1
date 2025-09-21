import { invoke } from "@tauri-apps/api/tauri"
import { open } from "@tauri-apps/api/shell"

const REGION = import.meta.env.VITE_COGNITO_REGION
const POOL = import.meta.env.VITE_COGNITO_USER_POOL_ID
const CLIENT = import.meta.env.VITE_COGNITO_APP_CLIENT_ID
const REDIRECT = import.meta.env.VITE_REDIRECT_URL

function randomString(len = 32) {
  const chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
  return Array.from(
    { length: len },
    () => chars[Math.floor(Math.random() * chars.length)]
  ).join("")
}

async function pkce() {
  const ver = randomString(43)
  const data = new TextEncoder().encode(ver)
  const digest = await crypto.subtle.digest("SHA-256", data)
  const challenge = btoa(String.fromCharCode(...new Uint8Array(digest)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "")
  return { ver, challenge }
}

export async function startLogin() {
  const state = randomString(12)
  const { ver, challenge } = await pkce()
  sessionStorage.setItem("pkce_verifier", ver)
  const url = new URL(
    `https://cognito-idp.${REGION}.amazonaws.com/${POOL}/oauth2/authorize`
  )
  url.searchParams.set("response_type", "code")
  url.searchParams.set("client_id", CLIENT)
  url.searchParams.set("redirect_uri", REDIRECT)
  url.searchParams.set("scope", "openid email profile")
  url.searchParams.set("code_challenge_method", "S256")
  url.searchParams.set("code_challenge", challenge)
  url.searchParams.set("state", state)
  await invoke("start_login", { authorizeUrl: url.toString() })
}

export async function exchangeFromCallback(code: string) {
  const verifier = sessionStorage.getItem("pkce_verifier")!
  const tokens = await invoke("exchange_code", { code, codeVerifier: verifier })
  return tokens as any
}

export async function getTokens() {
  // fetch from native (refresh if needed)
  return (await invoke("get_tokens")) as any
}

export async function logout() {
  await invoke("logout")
}
