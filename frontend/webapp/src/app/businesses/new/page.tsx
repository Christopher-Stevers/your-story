'use client'

import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { BusinessForm } from '@/components/business/BusinessForm'
import { useRouter } from 'next/navigation'

export default function NewBusinessPage() {
  const router = useRouter()

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: 'New Business' },
        ]}
      />
      <div className="max-w-2xl mx-auto">
        <BusinessForm
          onSuccess={() => {
            router.push('/businesses')
          }}
        />
      </div>
    </MainLayout>
  )
}

