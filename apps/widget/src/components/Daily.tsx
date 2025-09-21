import { useEffect, useState } from "react"
import { apiGet } from "../state/api"
import MetaStamp from "./MetaStamp"
import UpgradePrompt from "./UpgradePrompt"

export default function Daily() {
  const [data, setData] = useState<any>()
  const [entitlements, setEntitlements] = useState<any>()

  useEffect(() => {
    apiGet("/daily/anomalies")
      .then(setData)
      .catch(() => {})
    apiGet("/me")
      .then(setEntitlements)
      .catch(() => {})
  }, [])

  if (entitlements && !entitlements.entitlements?.features?.daily) {
    return <UpgradePrompt />
  }

  const d = data?.data
  return (
    <div style={{ padding: 8 }}>
      <div style={{ fontSize: 14 }}>Daily Anomalies</div>
      {d?.anomalies?.map((a: any, i: number) => (
        <div key={i} style={{ fontSize: 12, marginTop: 2 }}>
          {a.service}: ${a.cost?.toFixed?.(2)} ({a.change_percent?.toFixed?.(1)}
          %)
        </div>
      ))}
      <MetaStamp meta={data?.meta} />
    </div>
  )
}
