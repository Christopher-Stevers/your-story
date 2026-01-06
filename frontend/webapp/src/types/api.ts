export interface ApiError {
  detail: string
  status_code?: number
}

export interface UploadResponse {
  message_id?: string | null
  video_id?: string | null
  image_id?: string | null
  file_path?: string | null
  upload_start_time: number
  upload_sent_time: number
  status: string
  content_type?: string | null
  files_processed?: number | null
}

export interface CreateClipResponse {
  job_id: string
  status: string
  message: string
}

export interface JobStatusResponse {
  job_id: string
  status: 'pending' | 'planning' | 'executing' | 'completed' | 'failed'
  message?: string | null
  email?: string | null
}

export interface Clip {
  clip_id: string
  video_id: string
  business_id: string | null
  storage_path: string
  start_time_ms: number
  end_time_ms: number
  duration_ms: number
  objects: string[]
  actions: string[]
  scenes: string[]
  audio_tags: string[]
  description: string
  thumbnail_path: string | null
  created_at: string
}

