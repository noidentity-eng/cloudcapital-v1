import { useEffect, useState } from "react"
import { apiGet } from "../state/api"
import MetaStamp from "./MetaStamp"
import UpgradePrompt from "./UpgradePrompt"

export default function Monthly() {
  const [data, setData] = useState<any>()
  const [entitlements, setEntitlements] = useState<any>()

  useEffect(() => {
    apiGet("/monthly/top-services")
      .then(setData)
      .catch(() => {})
    apiGet("/me")
      .then(setEntitlements)
      .catch(() => {})
  }, [])

  if (entitlements && !entitlements.entitlements?.features?.monthly) {
    return <UpgradePrompt />
  }

  const d = data?.data
  return (
    <div style={{ padding: 8 }}>
      <div style={{ fontSize: 14 }}>Monthly Services</div>
      {d?.services?.map((s: any, i: number) => (
        <div key={i} style={{ fontSize: 12, marginTop: 2 }}>
          {s.service}: ${s.cost?.toFixed?.(2)}
        </div>
      ))}
      <MetaStamp meta={data?.meta} />
    </div>
  )
}
