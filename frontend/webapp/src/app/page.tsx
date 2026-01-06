'use client'

import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { BusinessCard } from '@/components/business/BusinessCard'
import { useBusinesses } from '@/hooks/useBusinesses'
import { usePlans } from '@/hooks/usePlans'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Building2, FileText, Plus, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function HomePage() {
  const { data: businesses, isLoading: businessesLoading } = useBusinesses()
  const { data: plans, isLoading: plansLoading } = usePlans()

  return (
    <MainLayout>
      <Navigation items={[{ label: 'Dashboard' }]} />
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold">Dashboard</h1>
            <p className="text-muted-foreground mt-1">
              Overview of your businesses and video plans
            </p>
          </div>
          <Link href="/businesses/new">
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              New Business
            </Button>
          </Link>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Total Businesses</CardTitle>
              <Building2 className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {businessesLoading ? (
                  <Loader2 className="h-6 w-6 animate-spin" />
                ) : (
                  businesses?.length || 0
                )}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Total Plans</CardTitle>
              <FileText className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {plansLoading ? (
                  <Loader2 className="h-6 w-6 animate-spin" />
                ) : (
                  plans?.length || 0
                )}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Active Plans</CardTitle>
              <FileText className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {plansLoading ? (
                  <Loader2 className="h-6 w-6 animate-spin" />
                ) : (
                  plans?.filter((p) => p.status === 'approved' || p.status === 'executing')
                    .length || 0
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-2xl font-semibold">Recent Businesses</h2>
            <Link href="/businesses">
              <Button variant="outline" size="sm">
                View All
              </Button>
            </Link>
          </div>
          {businessesLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          ) : businesses && businesses.length > 0 ? (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {businesses.slice(0, 6).map((business) => (
                <BusinessCard key={business.business_id} business={business} />
              ))}
            </div>
          ) : (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12">
                <Building2 className="h-12 w-12 text-muted-foreground mb-4" />
                <h3 className="text-lg font-semibold mb-2">No businesses yet</h3>
                <p className="text-muted-foreground text-center mb-4">
                  Get started by creating your first business
                </p>
                <Link href="/businesses/new">
                  <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    Create Business
                  </Button>
                </Link>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </MainLayout>
  )
}

