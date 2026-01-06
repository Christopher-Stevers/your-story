'use client'

import { Progress } from '@/components/ui/progress'
import { CheckCircle2, AlertCircle, Loader2 } from 'lucide-react'

interface UploadProgressProps {
  progress: number
  status: 'idle' | 'uploading' | 'success' | 'error'
  message?: string
}

export function UploadProgress({
  progress,
  status,
  message,
}: UploadProgressProps) {
  if (status === 'idle') {
    return null
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-2">
          {status === 'uploading' && (
            <Loader2 className="h-4 w-4 animate-spin text-primary-500" />
          )}
          {status === 'success' && (
            <CheckCircle2 className="h-4 w-4 text-green-500" />
          )}
          {status === 'error' && (
            <AlertCircle className="h-4 w-4 text-red-500" />
          )}
          <span className="text-sm font-medium">
            {status === 'uploading' && 'Uploading...'}
            {status === 'success' && 'Upload complete!'}
            {status === 'error' && 'Upload failed'}
          </span>
        </div>
        {status === 'uploading' && (
          <span className="text-sm text-muted-foreground">{progress}%</span>
        )}
      </div>
      {status === 'uploading' && <Progress value={progress} />}
      {message && (
        <p className="text-sm text-muted-foreground">{message}</p>
      )}
    </div>
  )
}

