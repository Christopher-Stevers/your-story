export interface Plan {
  plan_id: string
  business_id: string
  plan_type: string
  status: 'pending' | 'approved' | 'executing' | 'completed' | 'failed'
  plan_json: PlanJSON
  target_duration_seconds: number | null
  video_count: number | null
  created_at?: string
  updated_at?: string
  executed_at?: string | null
}

export interface PlanJSON {
  overview: string
  target_duration_seconds: number
  video_count: number
  videos: VideoPlan[]
}

export interface VideoPlan {
  video_id: string
  purpose: string
  target_duration_seconds: number
  content_description: string
  required_clips: RequiredClip[]
  editing_instructions: EditingInstructions
}

export interface RequiredClip {
  clip_id: string
  description: string
  duration_seconds: number
  required_objects: string[]
  required_actions: string[]
  required_scenes: string[]
  audio_requirements: string
}

export interface EditingInstructions {
  combine_videos?: CombineVideo[]
  audio_modifications?: AudioModification[]
  transitions?: Transition[]
}

export interface CombineVideo {
  input_clips: string[]
  order: string[]
  transitions?: Transition[]
}

export interface AudioModification {
  clip_id: string
  operation: 'mute' | 'volume' | 'fade_in' | 'fade_out'
  value?: number
}

export interface Transition {
  from_clip: string
  to_clip: string
  type: 'fade' | 'cut' | 'dissolve' | 'slide'
  duration_ms?: number
}

export interface PlanRequest {
  business_id: string
  video_aims?: string | null
}

