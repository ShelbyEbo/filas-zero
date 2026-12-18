import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { MotionConfig } from 'motion/react'
import { BrowserRouter } from 'react-router'
import './index.css'
import App from './App.tsx'
import { AvisosProvider, SessaoProvider } from './components/Providers'
import "@fontsource/bitter/500.css";
import "@fontsource/bitter/600.css";
import "@fontsource/source-sans-3/400.css";
import "@fontsource/source-sans-3/600.css";

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      {/* reducedMotion="user": quem pede menos movimento no sistema não vê as animações */}
      <MotionConfig reducedMotion="user">
        <SessaoProvider>
          <AvisosProvider>
            <App />
          </AvisosProvider>
        </SessaoProvider>
      </MotionConfig>
    </BrowserRouter>
  </StrictMode>,
)
