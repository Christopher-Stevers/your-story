'use client'

import Link from 'next/link'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { FileText, ArrowRight, Clock } from 'lucide-react'
import type { Plan } from '@/types/plan'

interface PlanCardProps {
  plan: Plan
}

const statusColors = {
  pending: 'bg-yellow-100 text-yellow-800',
  approved: 'bg-blue-100 text-blue-800',
  executing: 'bg-purple-100 text-purple-800',
  completed: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
}

export function PlanCard({ plan }: PlanCardProps) {
  return (
    <Card className="hover:shadow-lg transition-shadow">
      <CardHeader>
        <div className="flex items-start justify-between">
          <div className="flex items-center space-x-2">
            <FileText className="h-5 w-5 text-primary-500" />
            <CardTitle className="text-lg">Plan {plan.plan_id.slice(0, 8)}</CardTitle>
          </div>
          <Badge className={statusColors[plan.status]}>
            {plan.status}
          </Badge>
        </div>
        <CardDescription className="line-clamp-2 mt-2">
          {plan.plan_json.overview || 'No overview available'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4 text-sm text-muted-foreground">
            {plan.video_count && (
              <div className="flex items-center space-x-1">
                <FileText className="h-4 w-4" />
                <span>{plan.video_count} videos</span>
              </div>
            )}
            {plan.target_duration_seconds && (
              <div className="flex items-center space-x-1">
                <Clock className="h-4 w-4" />
                <span>{plan.target_duration_seconds}s</span>
              </div>
            )}
          </div>
          <Link href={`/businesses/${plan.business_id}/plans/${plan.plan_id}`}>
            <Button variant="ghost" size="sm">
              View
              <ArrowRight className="ml-2 h-4 w-4" />
            </Button>
          </Link>
        </div>
      </CardContent>
    </Card>
  )
}

