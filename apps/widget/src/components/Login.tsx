import React, { useState } from 'react'
import { beginLogin } from '@/lib/api'
import { useApp } from '@/lib/store'

export default function Login() {
  const [busy, setBusy] = useState(false)
  const { setAuthed, setPlan } = useApp()

  async function onLogin() {
    try {
      setBusy(true)
      await beginLogin()
      // If successful, Rust saved tokens. Ask BFF who I am and plan.
      // Here we assume a BFF endpoint `/me` that returns { plan: 'free'|'premium'|'enterprise' }
      setAuthed(true)
      setPlan('free')
    } catch (e) {
      console.error(e)
      alert('Login failed. See logs.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <p style={{ marginBottom: 12 }}>Sign in to fetch your AWS billing snapshot.</p>
      <button className="btn btn-primary" onClick={onLogin} disabled={busy}>
        {busy ? 'Opening…' : 'Login with AWS (Cognito)'}
      </button>
    </div>
  )
}
