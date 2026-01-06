import axios from 'axios'
import type { UploadResponse, Clip } from '@/types/api'

const API_URL = process.env.NEXT_PUBLIC_CONTENT_INDEXING_URL || 'http://localhost:5001'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'multipart/form-data',
  },
})

export async function uploadFile(
  file: File,
  businessId?: string,
  onUploadProgress?: (progressEvent: any) => void
): Promise<UploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post<UploadResponse>('/upload', formData, {
    params: businessId ? { business_id: businessId } : {},
    onUploadProgress,
  })
  return response.data
}

export async function uploadFiles(
  files: File[],
  businessId?: string,
  onUploadProgress?: (progressEvent: any) => void
): Promise<UploadResponse[]> {
  const uploadPromises = files.map((file) => uploadFile(file, businessId, onUploadProgress))
  return Promise.all(uploadPromises)
}

export async function getClips(params?: {
  business_id?: string
  objects?: string[]
  actions?: string[]
  scenes?: string[]
  audio_tags?: string[]
  description_search?: string
  min_duration_ms?: number
  max_duration_ms?: number
  limit?: number
}): Promise<Clip[]> {
  const apiClient = axios.create({
    baseURL: API_URL,
    headers: {
      'Content-Type': 'application/json',
    },
  })

  const queryParams: Record<string, any> = {}
  if (params?.business_id) queryParams.business_id = params.business_id
  if (params?.objects) queryParams.objects = params.objects.join(',')
  if (params?.actions) queryParams.actions = params.actions.join(',')
  if (params?.scenes) queryParams.scenes = params.scenes.join(',')
  if (params?.audio_tags) queryParams.audio_tags = params.audio_tags.join(',')
  if (params?.description_search) queryParams.description_search = params.description_search
  if (params?.min_duration_ms) queryParams.min_duration_ms = params.min_duration_ms
  if (params?.max_duration_ms) queryParams.max_duration_ms = params.max_duration_ms
  if (params?.limit) queryParams.limit = params.limit

  const response = await apiClient.get<Clip[]>('/clips', { params: queryParams })
  return response.data
}

