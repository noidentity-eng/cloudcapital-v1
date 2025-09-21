import {
  isPermissionGranted,
  requestPermission,
  sendNotification,
} from "@tauri-apps/api/notification"
import { apiGet } from "./api"

const interval = Number(import.meta.env.VITE_POLL_NOTIFS_MS || 300000)

// Safari/WebKit fallback for device ID
const device_id =
  (navigator as any).userAgentData?.platform || navigator.platform || "mac"

let granted = false
export async function initNotifications() {
  granted = await isPermissionGranted()
  if (!granted) {
    const p = await requestPermission()
    granted = p === "granted"
  }
  poll()
  setInterval(poll, interval)
}

async function poll() {
  try {
    const r = await apiGet("/notifications/budgets")
    const alerts = r?.data?.alerts || []
    for (const a of alerts) {
      sendNotification({
        title: "Budget Alert",
        body: a.title || "Threshold reached",
      })
    }
  } catch {}
}
