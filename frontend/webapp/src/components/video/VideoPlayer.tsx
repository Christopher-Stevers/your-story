'use client'

import { useRef, useEffect } from 'react'

interface VideoPlayerProps {
  src: string
  className?: string
  controls?: boolean
  autoPlay?: boolean
}

export function VideoPlayer({
  src,
  className,
  controls = true,
  autoPlay = false,
}: VideoPlayerProps) {
  const videoRef = useRef<HTMLVideoElement>(null)

  return (
    <div className={className}>
      <video
        ref={videoRef}
        src={src}
        controls={controls}
        autoPlay={autoPlay}
        className="w-full rounded-lg"
      >
        Your browser does not support the video tag.
      </video>
    </div>
  )
}

