import React from 'react'
import { useApp } from '@/lib/store'

export default function Header() {
  const { plan } = useApp()
  return (
    <div className="row">
      <strong>CloudCapital</strong>
      <span className="small">Plan: {plan}</span>
    </div>
  )
}
