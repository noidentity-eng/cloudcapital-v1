import React, { useState } from 'react'
import Header from '@/components/Header'
import Login from '@/components/Login'
import BasicView from '@/components/BasicView'
import PremiumView from '@/components/PremiumView'
import { useApp } from '@/lib/store'

export default function App() {
  const { authed, plan } = useApp()
  const [tab, setTab] = useState<'basic'|'premium'>('basic')

  return (
    <div className="app">
      <Header />
      <div style={{ marginTop: 12 }}>
        {!authed ? (
          <Login />
        ) : (
          <>
            <div className="row" style={{ marginBottom: 8 }}>
              <div>
                <button className="btn" onClick={() => setTab('basic')} style={{ marginRight: 6, background: tab==='basic' ? '#2b2e33' : 'transparent', color: '#e7e9ea' }}>Basic</button>
                {plan !== 'free' && (
                  <button className="btn" onClick={() => setTab('premium')} style={{ background: tab==='premium' ? '#2b2e33' : 'transparent', color: '#e7e9ea' }}>Premium</button>
                )}
              </div>
              <div className="small">Stay on top via tray • ⎋ to hide</div>
            </div>
            {tab === 'basic' ? <BasicView /> : <PremiumView />}
          </>
        )}
      </div>
    </div>
  )
}
