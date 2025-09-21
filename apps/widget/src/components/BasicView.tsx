import React, { useEffect, useState } from 'react'
import { bffGet } from '@/lib/api'

type Basic = {
  monthToDate: number
  deltaVsLastMonth: number // + means up
  projectedEom: number
}

export default function BasicView() {
  const [data, setData] = useState<Basic | null>(null)

  useEffect(() => {
    (async () => {
      try {
        const res = await bffGet<Basic>('/overview/basic')
        setData(res)
      } catch (e) {
        console.error(e)
      }
    })()
  }, [])

  if (!data) return <div className="small">Loading…</div>

  const arrow = data.deltaVsLastMonth >= 0 ? '↑' : '↓'

  return (
    <div>
      <div className="row" style={{ marginTop: 10 }}>
        <div>Month-to-date</div>
        <strong>${data.monthToDate.toLocaleString()}</strong>
      </div>
      <div className="row small" style={{ marginTop: 6 }}>
        <div>vs same-day last month</div>
        <div>{arrow} {Math.abs(data.deltaVsLastMonth).toFixed(1)}%</div>
      </div>
      <div className="row" style={{ marginTop: 10 }}>
        <div>Projected EOM</div>
        <strong>${data.projectedEom.toLocaleString()}</strong>
      </div>
    </div>
  )
}
