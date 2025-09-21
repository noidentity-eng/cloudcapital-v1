export default function MetaStamp({ meta }: { meta?: any }) {
  if (!meta) return null
  return (
    <div style={{ fontSize: 10, opacity: 0.7, marginTop: 4 }}>
      <div>Last refresh: {meta.last_refreshed_at || "—"}</div>
      <div>Data through: {meta.data_through || "—"}</div>
    </div>
  )
}
