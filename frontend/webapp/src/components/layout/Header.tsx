'use client'

import Link from 'next/link'
import { useUIStore } from '@/store/uiStore'
import { Menu } from 'lucide-react'
import { Button } from '@/components/ui/button'

export function Header() {
  const toggleSidebar = useUIStore((state) => state.toggleSidebar)

  return (
    <header className="sticky top-0 z-50 w-full border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container flex h-16 items-center">
        <Button
          variant="ghost"
          size="icon"
          className="mr-4 md:hidden"
          onClick={toggleSidebar}
        >
          <Menu className="h-6 w-6" />
        </Button>
        <Link href="/" className="mr-6 flex items-center space-x-2">
          <span className="text-xl font-bold bg-gradient-to-r from-primary-500 to-secondary-500 bg-clip-text text-transparent">
            Your Story
          </span>
        </Link>
        <nav className="flex items-center space-x-6 text-sm font-medium ml-auto">
          <Link
            href="/businesses"
            className="transition-colors hover:text-foreground/80 text-foreground/60"
          >
            Businesses
          </Link>
        </nav>
      </div>
    </header>
  )
}

