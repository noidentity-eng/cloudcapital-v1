import { useEffect, useState } from "react"
import { apiGet } from "../state/api"
import MetaStamp from "./MetaStamp"

export default function Snapshot() {
  const [data, setData] = useState<any>()
  useEffect(() => {
    apiGet("/overview/basic")
      .then(setData)
      .catch(() => {})
  }, [])
  const d = data?.data
  return (
    <div style={{ padding: 8 }}>
      <div style={{ fontSize: 14 }}>Month-to-date</div>
      <div style={{ fontSize: 28 }}>${d?.month_to_date?.toFixed?.(2)}</div>
      <div style={{ fontSize: 12, marginTop: 4 }}>
        vs same day last month:{" "}
        <b>{d?.change_vs_same_day_last_month?.percent?.toFixed?.(1) ?? "—"}%</b>{" "}
        {d?.change_vs_same_day_last_month?.direction}
      </div>
      <div style={{ fontSize: 12 }}>
        Projected EOM: <b>${d?.projected_eom?.toFixed?.(2)}</b>
      </div>
      <MetaStamp meta={data?.meta} />
    </div>
  )
}
