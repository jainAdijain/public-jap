import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App'
import './styles.css'
import { applyTheme, followOtherTabs, savedTheme } from './theme'

// Light, Dark or System (UI-4): theme-boot.js set it before the first paint; this keeps every
// open tab in step when another one changes it.
applyTheme(savedTheme())
followOtherTabs(() => undefined)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
