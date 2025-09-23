import { create } from "zustand"

export interface Entitlement {
  feature: string
  allowed: boolean
  reason?: string
}

interface SettingsState {
  isAlwaysOnTop: boolean
  monthlyEntitlement: Entitlement | null
  dailyEntitlement: Entitlement | null
  windowVisible: boolean

  // Actions
  setAlwaysOnTop: (enabled: boolean) => void
  setMonthlyEntitlement: (entitlement: Entitlement | null) => void
  setDailyEntitlement: (entitlement: Entitlement | null) => void
  setWindowVisible: (visible: boolean) => void
  toggleAlwaysOnTop: () => void
  checkEntitlements: () => Promise<void>
}

export const useSettingsStore = create<SettingsState>((set, get) => ({
  isAlwaysOnTop: false,
  monthlyEntitlement: null,
  dailyEntitlement: null,
  windowVisible: true,

  setAlwaysOnTop: (isAlwaysOnTop) => set({ isAlwaysOnTop }),
  setMonthlyEntitlement: (monthlyEntitlement) => set({ monthlyEntitlement }),
  setDailyEntitlement: (dailyEntitlement) => set({ dailyEntitlement }),
  setWindowVisible: (windowVisible) => set({ windowVisible }),

  toggleAlwaysOnTop: () => {
    const { isAlwaysOnTop } = get()
    set({ isAlwaysOnTop: !isAlwaysOnTop })
    // This will be implemented with Tauri commands
    console.log("Toggling always on top:", !isAlwaysOnTop)
  },

  checkEntitlements: async () => {
    try {
      // This will be implemented with Tauri commands
      console.log("Checking entitlements...")
    } catch (error) {
      console.error("Failed to check entitlements:", error)
    }
  },
}))









