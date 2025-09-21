import { useState } from "react"
import { invoke } from "@tauri-apps/api/tauri"
import Snapshot from "./Snapshot"
import Monthly from "./Monthly"
import Daily from "./Daily"

type Tab = "snapshot" | "monthly" | "daily"

export default function Frame() {
  const [activeTab, setActiveTab] = useState<Tab>("snapshot")

  const renderTabContent = () => {
    switch (activeTab) {
      case "snapshot":
        return <Snapshot />
      case "monthly":
        return <Monthly />
      case "daily":
        return <Daily />
      default:
        return <Snapshot />
    }
  }

  return (
    <div
      style={{
        background: "rgba(255,255,255,0.95)",
        borderRadius: 8,
        overflow: "hidden",
      }}
    >
      {/* Draggable area */}
      <div
        style={{
          padding: 8,
          background: "rgba(0,0,0,0.1)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <span style={{ fontSize: 12, fontWeight: "bold" }}>CloudCapital</span>
        <div>
          <button
            onClick={() => invoke("set_always_on_top", { enabled: true })}
            style={{ marginRight: 4, fontSize: 10 }}
          >
            📌
          </button>
          <button onClick={() => window.close()} style={{ fontSize: 10 }}>
            ✕
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: "flex", borderBottom: "1px solid #eee" }}>
        {(["snapshot", "monthly", "daily"] as Tab[]).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            style={{
              flex: 1,
              padding: 8,
              fontSize: 11,
              border: "none",
              background: activeTab === tab ? "#f0f0f0" : "transparent",
              textTransform: "capitalize",
            }}
          >
            {tab}
          </button>
        ))}
      </div>

      {/* Content */}
      <div style={{ minHeight: 120 }}>{renderTabContent()}</div>
    </div>
  )
}
