'use client'

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import type { Plan } from '@/types/plan'

interface PlanViewerProps {
  plan: Plan
}

export function PlanViewer({ plan }: PlanViewerProps) {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>Plan Details</CardTitle>
            <Badge>{plan.status}</Badge>
          </div>
          <CardDescription>
            {plan.plan_json.overview}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <span className="text-muted-foreground">Target Duration:</span>
              <p className="font-medium">{plan.target_duration_seconds}s</p>
            </div>
            <div>
              <span className="text-muted-foreground">Video Count:</span>
              <p className="font-medium">{plan.video_count}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Plan Type:</span>
              <p className="font-medium">{plan.plan_type}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Created:</span>
              <p className="font-medium">
                {plan.created_at
                  ? new Date(plan.created_at).toLocaleDateString()
                  : 'N/A'}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Videos</CardTitle>
          <CardDescription>
            {plan.plan_json.videos.length} video(s) in this plan
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {plan.plan_json.videos.map((video, index) => (
              <div
                key={video.video_id}
                className="p-4 border rounded-lg space-y-2"
              >
                <div className="flex items-center justify-between">
                  <h4 className="font-medium">{video.purpose}</h4>
                  <Badge variant="outline">{video.target_duration_seconds}s</Badge>
                </div>
                <p className="text-sm text-muted-foreground">
                  {video.content_description}
                </p>
                <div className="text-sm">
                  <p className="font-medium mb-1">Required Clips:</p>
                  <ul className="list-disc list-inside space-y-1 text-muted-foreground">
                    {video.required_clips.map((clip) => (
                      <li key={clip.clip_id}>
                        {clip.description} ({clip.duration_seconds}s)
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Raw JSON</CardTitle>
          <CardDescription>Full plan structure</CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="p-4 bg-muted rounded-lg overflow-auto text-xs">
            {JSON.stringify(plan.plan_json, null, 2)}
          </pre>
        </CardContent>
      </Card>
    </div>
  )
}

