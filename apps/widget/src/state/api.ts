import ky from "ky"
const base = import.meta.env.VITE_BFF_BASE_URL

async function bearer() {
  const { getTokens } = await import("./auth")
  const t = await getTokens()
  return t.access_token as string
}

export async function apiGet(path: string) {
  const token = await bearer()
  const res = await ky
    .get(`${base}${path}`, { headers: { Authorization: `Bearer ${token}` } })
    .json()
  return res as any
}
