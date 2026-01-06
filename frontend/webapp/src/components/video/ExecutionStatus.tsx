'use client'

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Loader2, CheckCircle2, XCircle, Clock } from 'lucide-react'
import type { JobStatusResponse } from '@/types/api'

interface ExecutionStatusProps {
  status: JobStatusResponse | null
  isLoading?: boolean
}

const statusConfig = {
  pending: {
    label: 'Pending',
    icon: Clock,
    color: 'bg-yellow-100 text-yellow-800',
    progress: 10,
  },
  planning: {
    label: 'Planning',
    icon: Loader2,
    color: 'bg-blue-100 text-blue-800',
    progress: 30,
  },
  executing: {
    label: 'Executing',
    icon: Loader2,
    color: 'bg-purple-100 text-purple-800',
    progress: 60,
  },
  completed: {
    label: 'Completed',
    icon: CheckCircle2,
    color: 'bg-green-100 text-green-800',
    progress: 100,
  },
  failed: {
    label: 'Failed',
    icon: XCircle,
    color: 'bg-red-100 text-red-800',
    progress: 0,
  },
}

export function ExecutionStatus({ status, isLoading }: ExecutionStatusProps) {
  if (isLoading || !status) {
    return (
      <Card>
        <CardContent className="p-6">
          <div className="flex items-center space-x-2">
            <Loader2 className="h-5 w-5 animate-spin text-primary-500" />
            <span className="text-sm text-muted-foreground">Loading status...</span>
          </div>
        </CardContent>
      </Card>
    )
  }

  const config = statusConfig[status.status]
  const Icon = config.icon

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Execution Status</CardTitle>
          <Badge className={config.color}>
            <Icon className="h-3 w-3 mr-1" />
            {config.label}
          </Badge>
        </div>
        {status.message && (
          <CardDescription>{status.message}</CardDescription>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium">Progress</span>
            <span className="text-sm text-muted-foreground">
              {config.progress}%
            </span>
          </div>
          <Progress value={config.progress} />
        </div>
        {status.email && (
          <div className="text-sm">
            <span className="text-muted-foreground">Email:</span>{' '}
            <span className="font-medium">{status.email}</span>
          </div>
        )}
        {status.status === 'completed' && (
          <div className="p-4 bg-green-50 rounded-lg text-sm text-green-900">
            Video creation completed! Check your email for the download link.
          </div>
        )}
        {status.status === 'failed' && (
          <div className="p-4 bg-red-50 rounded-lg text-sm text-red-900">
            Video creation failed. Please try again or contact support.
          </div>
        )}
      </CardContent>
    </Card>
  )
}

