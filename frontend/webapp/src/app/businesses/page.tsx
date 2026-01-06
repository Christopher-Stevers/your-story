'use client'

import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { BusinessCard } from '@/components/business/BusinessCard'
import { useBusinesses } from '@/hooks/useBusinesses'
import { Button } from '@/components/ui/button'
import { Plus, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function BusinessesPage() {
  const { data: businesses, isLoading } = useBusinesses()

  return (
    <MainLayout>
      <Navigation items={[{ label: 'Businesses', href: '/businesses' }]} />
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold">Businesses</h1>
            <p className="text-muted-foreground mt-1">
              Manage your businesses and create video plans
            </p>
          </div>
          <Link href="/businesses/new">
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              New Business
            </Button>
          </Link>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : businesses && businesses.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {businesses.map((business) => (
              <BusinessCard key={business.business_id} business={business} />
            ))}
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center py-12 border rounded-lg">
            <p className="text-muted-foreground mb-4">No businesses found</p>
            <Link href="/businesses/new">
              <Button>
                <Plus className="mr-2 h-4 w-4" />
                Create Your First Business
              </Button>
            </Link>
          </div>
        )}
      </div>
    </MainLayout>
  )
}

