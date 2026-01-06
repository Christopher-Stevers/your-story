import { useMutation } from '@tanstack/react-query'
import { uploadFile, uploadFiles, getClips } from '@/lib/api/contentIndexing'
import type { UploadResponse, Clip } from '@/types/api'

export function useUploadFile() {
  return useMutation({
    mutationFn: ({
      file,
      businessId,
      onUploadProgress,
    }: {
      file: File
      businessId?: string
      onUploadProgress?: (progressEvent: any) => void
    }) => uploadFile(file, businessId, onUploadProgress),
  })
}

export function useUploadFiles() {
  return useMutation({
    mutationFn: ({
      files,
      businessId,
      onUploadProgress,
    }: {
      files: File[]
      businessId?: string
      onUploadProgress?: (progressEvent: any) => void
    }) => uploadFiles(files, businessId, onUploadProgress),
  })
}

import { useQuery } from '@tanstack/react-query'

export function useClips(params?: {
  business_id?: string
  objects?: string[]
  actions?: string[]
  scenes?: string[]
  audio_tags?: string[]
  description_search?: string
  min_duration_ms?: number
  max_duration_ms?: number
  limit?: number
}) {
  return useQuery({
    queryKey: ['clips', params],
    queryFn: () => getClips(params),
  })
}

