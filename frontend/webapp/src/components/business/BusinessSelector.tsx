'use client'

import { useBusinessStore } from '@/store/businessStore'
import { useBusinesses } from '@/hooks/useBusinesses'
import { Button } from '@/components/ui/button'
import { Building2, ChevronDown } from 'lucide-react'

export function BusinessSelector() {
  const selectedBusinessId = useBusinessStore((state) => state.selectedBusinessId)
  const setSelectedBusinessId = useBusinessStore((state) => state.setSelectedBusinessId)
  const { data: businesses, isLoading } = useBusinesses()

  const selectedBusiness = businesses?.find(
    (b) => b.business_id === selectedBusinessId
  )

  if (isLoading) {
    return <div className="text-sm text-muted-foreground">Loading...</div>
  }

  if (!businesses || businesses.length === 0) {
    return null
  }

  return (
    <div className="flex items-center space-x-2">
      <Building2 className="h-4 w-4 text-muted-foreground" />
      <select
        value={selectedBusinessId || ''}
        onChange={(e) => setSelectedBusinessId(e.target.value || null)}
        className="bg-background border border-input rounded-md px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
      >
        <option value="">Select a business</option>
        {businesses.map((business) => (
          <option key={business.business_id} value={business.business_id}>
            {business.business_name}
          </option>
        ))}
      </select>
    </div>
  )
}

