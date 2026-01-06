'use client'

import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Play, Download } from 'lucide-react'

interface VideoCardProps {
  title: string
  thumbnail?: string
  duration?: number
  onPlay?: () => void
  onDownload?: () => void
}

export function VideoCard({
  title,
  thumbnail,
  duration,
  onPlay,
  onDownload,
}: VideoCardProps) {
  return (
    <Card className="overflow-hidden hover:shadow-lg transition-shadow">
      {thumbnail && (
        <div className="aspect-video bg-muted relative">
          <img
            src={thumbnail}
            alt={title}
            className="w-full h-full object-cover"
          />
          {onPlay && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/20">
              <Button
                variant="ghost"
                size="icon"
                className="h-16 w-16 rounded-full bg-white/90 hover:bg-white"
                onClick={onPlay}
              >
                <Play className="h-8 w-8 text-primary-500" />
              </Button>
            </div>
          )}
        </div>
      )}
      <CardContent className="p-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium">{title}</h3>
            {duration && (
              <p className="text-sm text-muted-foreground">
                {Math.floor(duration / 60)}:{(duration % 60).toFixed(0).padStart(2, '0')}
              </p>
            )}
          </div>
          {onDownload && (
            <Button variant="ghost" size="icon" onClick={onDownload}>
              <Download className="h-5 w-5" />
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

