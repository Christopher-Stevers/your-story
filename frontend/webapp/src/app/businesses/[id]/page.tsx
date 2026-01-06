'use client'

import { useEffect } from 'react'
import React from 'react'
import { useParams, useRouter } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { useBusiness } from '@/hooks/useBusinesses'
import { useBusinessStore } from '@/store/businessStore'
import { useClips } from '@/hooks/useUpload'
import { usePlans } from '@/hooks/usePlans'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { PlanCard } from '@/components/plan/PlanCard'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Building2, Upload, FileText, Video, Loader2, Plus } from 'lucide-react'
import Link from 'next/link'

export default function BusinessDetailPage() {
  const params = useParams()
  const router = useRouter()
  const businessId = params.id as string
  const { data: business, isLoading } = useBusiness(businessId)
  const setSelectedBusinessId = useBusinessStore((state) => state.setSelectedBusinessId)
  const { data: clips } = useClips({ business_id: businessId })
  const { data: plans } = usePlans(undefined, 100)

  const businessPlans = plans?.filter((p) => p.business_id === businessId) || []

  useEffect(() => {
    if (businessId) {
      setSelectedBusinessId(businessId)
    }
  }, [businessId, setSelectedBusinessId])

  if (isLoading) {
    return (
      <MainLayout>
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      </MainLayout>
    )
  }

  if (!business) {
    return (
      <MainLayout>
        <div className="text-center py-12">
          <p className="text-muted-foreground mb-4">Business not found</p>
          <Link href="/businesses">
            <Button>Back to Businesses</Button>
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
          { label: business.business_name },
        ]}
      />
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold">{business.business_name}</h1>
            {business.business_type && (
              <Badge className="mt-2">{business.business_type}</Badge>
            )}
          </div>
          <div className="flex space-x-2">
            <Link href={`/businesses/${businessId}/upload`}>
              <Button variant="outline">
                <Upload className="mr-2 h-4 w-4" />
                Upload Clips
              </Button>
            </Link>
            <Link href={`/businesses/${businessId}/plans/new`}>
              <Button>
                <Plus className="mr-2 h-4 w-4" />
                Generate Plan
              </Button>
            </Link>
          </div>
        </div>

        <Tabs defaultValue="overview">
          <TabsList>
            <TabsTrigger value="overview">
              <Building2 className="mr-2 h-4 w-4" />
              Overview
            </TabsTrigger>
            <TabsTrigger value="clips">
              <Video className="mr-2 h-4 w-4" />
              Clips ({clips?.length || 0})
            </TabsTrigger>
            <TabsTrigger value="plans">
              <FileText className="mr-2 h-4 w-4" />
              Plans ({businessPlans.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="overview">
            <div className="grid gap-6 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Description</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-muted-foreground">{business.description}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Details</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {business.target_audience && (
                    <div>
                      <span className="text-sm font-medium">Target Audience:</span>
                      <p className="text-sm text-muted-foreground">
                        {business.target_audience}
                      </p>
                    </div>
                  )}
                  {business.video_aims && (
                    <div>
                      <span className="text-sm font-medium">Video Aims:</span>
                      <p className="text-sm text-muted-foreground">
                        {business.video_aims}
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
              {business.key_products_services.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Products/Services</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="flex flex-wrap gap-2">
                      {business.key_products_services.map((product) => (
                        <Badge key={product} variant="outline">
                          {product}
                        </Badge>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
              {business.brand_values.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Brand Values</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="flex flex-wrap gap-2">
                      {business.brand_values.map((value) => (
                        <Badge key={value} variant="secondary">
                          {value}
                        </Badge>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          </TabsContent>

          <TabsContent value="clips">
            <Card>
              <CardHeader>
                <CardTitle>Uploaded Clips</CardTitle>
                <CardDescription>
                  {clips?.length || 0} clip(s) available for this business
                </CardDescription>
              </CardHeader>
              <CardContent>
                {clips && clips.length > 0 ? (
                  <div className="space-y-2">
                    {clips.map((clip) => (
                      <div
                        key={clip.clip_id}
                        className="p-3 border rounded-lg flex items-center justify-between"
                      >
                        <div>
                          <p className="font-medium">{clip.description}</p>
                          <p className="text-sm text-muted-foreground">
                            {(clip.duration_ms / 1000).toFixed(1)}s
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-8">
                    <p className="text-muted-foreground mb-4">No clips uploaded yet</p>
                    <Link href={`/businesses/${businessId}/upload`}>
                      <Button>
                        <Upload className="mr-2 h-4 w-4" />
                        Upload Clips
                      </Button>
                    </Link>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="plans">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold">Video Plans</h2>
              <Link href={`/businesses/${businessId}/plans/new`}>
                <Button>
                  <Plus className="mr-2 h-4 w-4" />
                  Generate Plan
                </Button>
              </Link>
            </div>
            {businessPlans.length > 0 ? (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {businessPlans.map((plan) => (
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
          </TabsContent>
        </Tabs>
      </div>
    </MainLayout>
  )
}

