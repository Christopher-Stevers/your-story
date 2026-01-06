import axios from 'axios'
import type { CreateClipResponse, JobStatusResponse } from '@/types/api'

const API_URL = process.env.NEXT_PUBLIC_EXECUTE_CREATE_CLIP_URL || 'http://localhost:5002'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export interface CreateClipFromPlanRequest {
  plan_id: string
  email: string
}

export async function createClipFromPlan(
  request: CreateClipFromPlanRequest
): Promise<CreateClipResponse> {
  const response = await api.post<CreateClipResponse>('/api/create-clip-from-plan', request)
  return response.data
}

export async function getJobStatus(jobId: string): Promise<JobStatusResponse> {
  const response = await api.get<JobStatusResponse>(`/api/status/${jobId}`)
  return response.data
}

