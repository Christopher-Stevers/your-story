'use client'

import { useState, useEffect } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { ExecutionStatus } from '@/components/video/ExecutionStatus'
import { useCreateClipFromPlan, useJobStatus } from '@/hooks/useVideoExecution'
import { usePlan } from '@/hooks/usePlans'
import { useBusiness } from '@/hooks/useBusinesses'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Loader2, Mail } from 'lucide-react'
import Link from 'next/link'

export default function ExecutePage() {
  const params = useParams()
  const router = useRouter()
  const businessId = params.id as string
  const planId = params.planId as string
  const { data: plan } = usePlan(planId)
  const { data: business } = useBusiness(businessId)
  const createClip = useCreateClipFromPlan()

  const [email, setEmail] = useState('')
  const [jobId, setJobId] = useState<string | null>(null)
  const { data: jobStatus } = useJobStatus(jobId, !!jobId)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const response = await createClip.mutateAsync({
        plan_id: planId,
        email,
      })
      setJobId(response.job_id)
    } catch (error) {
      console.error('Error creating clip:', error)
    }
  }

  useEffect(() => {
    if (jobStatus?.status === 'completed' || jobStatus?.status === 'failed') {
      // Optionally redirect after completion
    }
  }, [jobStatus])

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: business?.business_name || 'Business', href: `/businesses/${businessId}` },
          { label: 'Plans', href: `/businesses/${businessId}/plans` },
          { label: `Plan ${planId.slice(0, 8)}`, href: `/businesses/${businessId}/plans/${planId}` },
          { label: 'Execute' },
        ]}
      />
      <div className="max-w-2xl mx-auto space-y-6">
        <div>
          <h1 className="text-3xl font-bold">Execute Plan</h1>
          <p className="text-muted-foreground mt-1">
            Create a video from this plan. The video will be sent to your email when complete.
          </p>
        </div>

        {!jobId ? (
          <Card>
            <CardHeader>
              <CardTitle>Start Video Creation</CardTitle>
              <CardDescription>
                Enter your email address to receive the completed video
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label htmlFor="email" className="text-sm font-medium">
                    Email Address *
                  </label>
                  <Input
                    id="email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    placeholder="your@email.com"
                    className="mt-1"
                  />
                </div>
                <div className="flex justify-end space-x-2">
                  <Link href={`/businesses/${businessId}/plans/${planId}`}>
                    <Button variant="outline" type="button">
                      Cancel
                    </Button>
                  </Link>
                  <Button
                    type="submit"
                    disabled={createClip.isPending || !email}
                  >
                    {createClip.isPending ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Starting...
                      </>
                    ) : (
                      <>
                        <Mail className="mr-2 h-4 w-4" />
                        Start Creation
                      </>
                    )}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        ) : (
          <ExecutionStatus status={jobStatus} isLoading={false} />
        )}

        {plan && (
          <Card>
            <CardHeader>
              <CardTitle>Plan Summary</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                {plan.plan_json.overview}
              </p>
              <div className="mt-4 text-sm">
                <p>
                  <span className="font-medium">Videos:</span> {plan.video_count}
                </p>
                <p>
                  <span className="font-medium">Target Duration:</span>{' '}
                  {plan.target_duration_seconds}s
                </p>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </MainLayout>
  )
}

