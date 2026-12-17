import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
// @ts-ignore: CSS side-effect imports are resolved by the bundler.
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode><App /></React.StrictMode>,
)
