'use client'

import { Header } from './Header'
import { Sidebar } from './Sidebar'
import { useUIStore } from '@/store/uiStore'

export function MainLayout({ children }: { children: React.ReactNode }) {
  const sidebarOpen = useUIStore((state) => state.sidebarOpen)

  return (
    <div className="min-h-screen flex flex-col">
      <Header />
      <div className="flex flex-1">
        <Sidebar />
        <main
          className={`flex-1 transition-all duration-300 ${
            sidebarOpen ? 'md:ml-64' : ''
          }`}
        >
          <div className="container py-6">{children}</div>
        </main>
      </div>
    </div>
  )
}

