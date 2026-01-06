'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useUIStore } from '@/store/uiStore'
import { useBusinessStore } from '@/store/businessStore'
import { useBusinesses } from '@/hooks/useBusinesses'
import {
  LayoutDashboard,
  Building2,
  Upload,
  FileText,
  Video,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export function Sidebar() {
  const pathname = usePathname()
  const sidebarOpen = useUIStore((state) => state.sidebarOpen)
  const setSidebarOpen = useUIStore((state) => state.setSidebarOpen)
  const selectedBusinessId = useBusinessStore((state) => state.selectedBusinessId)
  const { data: businesses } = useBusinesses()

  const navItems = [
    {
      title: 'Dashboard',
      href: '/',
      icon: LayoutDashboard,
    },
    {
      title: 'Businesses',
      href: '/businesses',
      icon: Building2,
    },
  ]

  const businessNavItems = selectedBusinessId
    ? [
        {
          title: 'Overview',
          href: `/businesses/${selectedBusinessId}`,
          icon: Building2,
        },
        {
          title: 'Upload Clips',
          href: `/businesses/${selectedBusinessId}/upload`,
          icon: Upload,
        },
        {
          title: 'Plans',
          href: `/businesses/${selectedBusinessId}/plans`,
          icon: FileText,
        },
      ]
    : []

  if (!sidebarOpen) return null

  return (
    <>
      <div
        className="fixed inset-0 bg-black/50 z-40 md:hidden"
        onClick={() => setSidebarOpen(false)}
      />
      <aside
        className={cn(
          'fixed top-16 left-0 z-50 h-[calc(100vh-4rem)] w-64 border-r bg-background transition-transform md:translate-x-0',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between p-4 border-b">
            <h2 className="text-lg font-semibold">Navigation</h2>
            <Button
              variant="ghost"
              size="icon"
              className="md:hidden"
              onClick={() => setSidebarOpen(false)}
            >
              <X className="h-5 w-5" />
            </Button>
          </div>
          <nav className="flex-1 space-y-1 p-4">
            {navItems.map((item) => {
              const Icon = item.icon
              const isActive = pathname === item.href
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    'flex items-center space-x-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-primary-50 text-primary-600'
                      : 'text-foreground/60 hover:bg-accent hover:text-foreground'
                  )}
                >
                  <Icon className="h-5 w-5" />
                  <span>{item.title}</span>
                </Link>
              )
            })}
            {businessNavItems.length > 0 && (
              <>
                <div className="my-4 h-px bg-border" />
                <div className="px-3 py-2 text-xs font-semibold text-foreground/40 uppercase tracking-wider">
                  Current Business
                </div>
                {businessNavItems.map((item) => {
                  const Icon = item.icon
                  const isActive = pathname === item.href || pathname.startsWith(item.href + '/')
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        'flex items-center space-x-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                        isActive
                          ? 'bg-primary-50 text-primary-600'
                          : 'text-foreground/60 hover:bg-accent hover:text-foreground'
                      )}
                    >
                      <Icon className="h-5 w-5" />
                      <span>{item.title}</span>
                    </Link>
                  )
                })}
              </>
            )}
          </nav>
          {businesses && businesses.length > 0 && (
            <div className="p-4 border-t">
              <div className="text-xs font-semibold text-foreground/40 uppercase tracking-wider mb-2">
                All Businesses
              </div>
              <div className="space-y-1">
                {businesses.slice(0, 5).map((business) => (
                  <Link
                    key={business.business_id}
                    href={`/businesses/${business.business_id}`}
                    className="block px-3 py-2 text-sm rounded-lg hover:bg-accent text-foreground/70 hover:text-foreground truncate"
                  >
                    {business.business_name}
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>
      </aside>
    </>
  )
}

