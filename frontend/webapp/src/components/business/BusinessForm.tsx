'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { useCreateBusiness, useUpdateBusiness } from '@/hooks/useBusinesses'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import type { BusinessCreate } from '@/types/business'
import type { Business } from '@/types/business'

interface BusinessFormProps {
  business?: Business
  onSuccess?: () => void
}

export function BusinessForm({ business, onSuccess }: BusinessFormProps) {
  const router = useRouter()
  const createBusiness = useCreateBusiness()
  const updateBusiness = useUpdateBusiness()

  const [formData, setFormData] = useState<BusinessCreate>({
    business_name: business?.business_name || '',
    description: business?.description || '',
    business_type: business?.business_type || '',
    target_audience: business?.target_audience || '',
    key_products_services: business?.key_products_services || [],
    brand_values: business?.brand_values || [],
    video_aims: business?.video_aims || '',
  })

  const [productsInput, setProductsInput] = useState(
    business?.key_products_services.join(', ') || ''
  )
  const [valuesInput, setValuesInput] = useState(
    business?.brand_values.join(', ') || ''
  )

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    const submitData: BusinessCreate = {
      ...formData,
      key_products_services: productsInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      brand_values: valuesInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    }

    try {
      if (business) {
        await updateBusiness.mutateAsync({
          businessId: business.business_id,
          data: submitData,
        })
      } else {
        const newBusiness = await createBusiness.mutateAsync(submitData)
        router.push(`/businesses/${newBusiness.business_id}`)
      }
      onSuccess?.()
    } catch (error) {
      console.error('Error saving business:', error)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{business ? 'Edit Business' : 'Create Business'}</CardTitle>
        <CardDescription>
          {business
            ? 'Update your business information'
            : 'Add a new business to get started'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="business_name" className="text-sm font-medium">
              Business Name *
            </label>
            <Input
              id="business_name"
              value={formData.business_name}
              onChange={(e) =>
                setFormData({ ...formData, business_name: e.target.value })
              }
              required
              className="mt-1"
            />
          </div>

          <div>
            <label htmlFor="description" className="text-sm font-medium">
              Description *
            </label>
            <textarea
              id="description"
              value={formData.description}
              onChange={(e) =>
                setFormData({ ...formData, description: e.target.value })
              }
              required
              rows={4}
              className="mt-1 flex min-h-[80px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            />
          </div>

          <div>
            <label htmlFor="business_type" className="text-sm font-medium">
              Business Type
            </label>
            <Input
              id="business_type"
              value={formData.business_type || ''}
              onChange={(e) =>
                setFormData({ ...formData, business_type: e.target.value })
              }
              placeholder="e.g., Retail, Service, Food & Beverage"
              className="mt-1"
            />
          </div>

          <div>
            <label htmlFor="target_audience" className="text-sm font-medium">
              Target Audience
            </label>
            <Input
              id="target_audience"
              value={formData.target_audience || ''}
              onChange={(e) =>
                setFormData({ ...formData, target_audience: e.target.value })
              }
              placeholder="e.g., Young professionals, Families"
              className="mt-1"
            />
          </div>

          <div>
            <label htmlFor="products" className="text-sm font-medium">
              Key Products/Services
            </label>
            <Input
              id="products"
              value={productsInput}
              onChange={(e) => setProductsInput(e.target.value)}
              placeholder="Comma-separated list"
              className="mt-1"
            />
          </div>

          <div>
            <label htmlFor="values" className="text-sm font-medium">
              Brand Values
            </label>
            <Input
              id="values"
              value={valuesInput}
              onChange={(e) => setValuesInput(e.target.value)}
              placeholder="Comma-separated list"
              className="mt-1"
            />
          </div>

          <div>
            <label htmlFor="video_aims" className="text-sm font-medium">
              Video Aims
            </label>
            <textarea
              id="video_aims"
              value={formData.video_aims || ''}
              onChange={(e) =>
                setFormData({ ...formData, video_aims: e.target.value })
              }
              rows={3}
              placeholder="What do you want to achieve with your videos?"
              className="mt-1 flex min-h-[60px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            />
          </div>

          <div className="flex justify-end space-x-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => router.back()}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={createBusiness.isPending || updateBusiness.isPending}
            >
              {business ? 'Update' : 'Create'} Business
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

