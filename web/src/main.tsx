import { tocarClique } from './som'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import './estilo.css'

document.addEventListener('click', tocarClique, true)
if (import.meta.hot) import.meta.hot.dispose(() => document.removeEventListener('click', tocarClique, true))

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
