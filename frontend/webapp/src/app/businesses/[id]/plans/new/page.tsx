'use client'

import { useParams, useRouter } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { PlanGenerator } from '@/components/plan/PlanGenerator'
import { useBusiness } from '@/hooks/useBusinesses'

export default function NewPlanPage() {
  const params = useParams()
  const router = useRouter()
  const businessId = params.id as string
  const { data: business } = useBusiness(businessId)

  const handlePlanGenerated = (planId: string) => {
    router.push(`/businesses/${businessId}/plans/${planId}`)
  }

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: business?.business_name || 'Business', href: `/businesses/${businessId}` },
          { label: 'Plans', href: `/businesses/${businessId}/plans` },
          { label: 'Generate Plan' },
        ]}
      />
      <div className="max-w-2xl mx-auto">
        <PlanGenerator
          businessId={businessId}
          defaultVideoAims={business?.video_aims || undefined}
          onPlanGenerated={handlePlanGenerated}
        />
      </div>
    </MainLayout>
  )
}

