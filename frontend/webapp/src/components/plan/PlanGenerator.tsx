'use client'

import { useState } from 'react'
import { useGeneratePlan } from '@/hooks/usePlans'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Loader2 } from 'lucide-react'

interface PlanGeneratorProps {
  businessId: string
  defaultVideoAims?: string
  onPlanGenerated?: (planId: string) => void
}

export function PlanGenerator({
  businessId,
  defaultVideoAims,
  onPlanGenerated,
}: PlanGeneratorProps) {
  const [videoAims, setVideoAims] = useState(defaultVideoAims || '')
  const generatePlan = useGeneratePlan()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const plan = await generatePlan.mutateAsync({
        business_id: businessId,
        video_aims: videoAims || undefined,
      })
      onPlanGenerated?.(plan.plan_id)
    } catch (error) {
      console.error('Error generating plan:', error)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Generate Video Plan</CardTitle>
        <CardDescription>
          Create a new video plan for this business using AI
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="video_aims" className="text-sm font-medium">
              Video Aims (Optional)
            </label>
            <textarea
              id="video_aims"
              value={videoAims}
              onChange={(e) => setVideoAims(e.target.value)}
              rows={4}
              placeholder="What do you want to achieve with this video? (Leave empty to use business default aims)"
              className="mt-1 flex min-h-[100px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            />
          </div>
          <Button
            type="submit"
            disabled={generatePlan.isPending}
            className="w-full"
          >
            {generatePlan.isPending ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Generating...
              </>
            ) : (
              'Generate Plan'
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

