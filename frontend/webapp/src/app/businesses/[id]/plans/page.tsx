'use client'

import { useParams } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { PlanCard } from '@/components/plan/PlanCard'
import { usePlans } from '@/hooks/usePlans'
import { useBusiness } from '@/hooks/useBusinesses'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { FileText, Plus, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function PlansPage() {
  const params = useParams()
  const businessId = params.id as string
  const { data: business } = useBusiness(businessId)
  const { data: allPlans, isLoading } = usePlans()

  const plans = allPlans?.filter((p) => p.business_id === businessId) || []

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: business?.business_name || 'Business', href: `/businesses/${businessId}` },
          { label: 'Plans' },
        ]}
      />
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold">Video Plans</h1>
            <p className="text-muted-foreground mt-1">
              Manage video plans for {business?.business_name}
            </p>
          </div>
          <Link href={`/businesses/${businessId}/plans/new`}>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Generate Plan
            </Button>
          </Link>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : plans.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {plans.map((plan) => (
              <PlanCard key={plan.plan_id} plan={plan} />
            ))}
          </div>
        ) : (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12">
              <FileText className="h-12 w-12 text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">No plans yet</h3>
              <p className="text-muted-foreground text-center mb-4">
                Generate your first video plan for this business
              </p>
              <Link href={`/businesses/${businessId}/plans/new`}>
                <Button>
                  <Plus className="mr-2 h-4 w-4" />
                  Generate Plan
                </Button>
              </Link>
            </CardContent>
          </Card>
        )}
      </div>
    </MainLayout>
  )
}

