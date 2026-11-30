import { useEffect, useSyncExternalStore } from 'react';
import { mountRealtime } from './modules/core/realtime/client';
import './App.css'
import { BrowserRouter } from 'react-router-dom'
import AppScreen from './modules/app/screen/AppScreen'
import { ThemeProvider } from './modules/core/context/ThemeContext'
import { getStoredUser, getWebSessionEpoch, isAuthenticated } from './modules/auth/api/authApi'

function sessionScope() {
  const account = isAuthenticated() ? getStoredUser()?.id : undefined
  return account ? account + ':' + getWebSessionEpoch() : 'signed-out'
}

function subscribeSession(update: () => void) {
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === 'user' || event.key === 'access_token') update()
  }
  window.addEventListener('storage', onStorage)
  window.addEventListener('finora:session', update)
  return () => {
    window.removeEventListener('storage', onStorage)
    window.removeEventListener('finora:session', update)
  }
}

export default function App() {
  useEffect(mountRealtime, [])
  const accountScope = useSyncExternalStore(subscribeSession, sessionScope)
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AppScreen key={accountScope} />
      </BrowserRouter>
    </ThemeProvider>
  )
}
