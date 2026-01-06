'use client'

import { useParams, useRouter } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { PlanViewer } from '@/components/plan/PlanViewer'
import { usePlan } from '@/hooks/usePlans'
import { useBusiness } from '@/hooks/useBusinesses'
import { Button } from '@/components/ui/button'
import { Play, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function PlanDetailPage() {
  const params = useParams()
  const router = useRouter()
  const businessId = params.id as string
  const planId = params.planId as string
  const { data: plan, isLoading } = usePlan(planId)
  const { data: business } = useBusiness(businessId)

  if (isLoading) {
    return (
      <MainLayout>
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      </MainLayout>
    )
  }

  if (!plan) {
    return (
      <MainLayout>
        <div className="text-center py-12">
          <p className="text-muted-foreground mb-4">Plan not found</p>
          <Link href={`/businesses/${businessId}/plans`}>
            <Button>Back to Plans</Button>
          </Link>
        </div>
      </MainLayout>
    )
  }

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: business?.business_name || 'Business', href: `/businesses/${businessId}` },
          { label: 'Plans', href: `/businesses/${businessId}/plans` },
          { label: `Plan ${planId.slice(0, 8)}` },
        ]}
      />
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold">Plan Details</h1>
            <p className="text-muted-foreground mt-1">
              View and execute video plan
            </p>
          </div>
          <Link href={`/businesses/${businessId}/plans/${planId}/execute`}>
            <Button>
              <Play className="mr-2 h-4 w-4" />
              Execute Plan
            </Button>
          </Link>
        </div>

        <PlanViewer plan={plan} />
      </div>
    </MainLayout>
  )
}

