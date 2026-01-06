import { useMutation, useQuery } from '@tanstack/react-query'
import { createClipFromPlan, getJobStatus } from '@/lib/api/executeCreateClip'
import type { CreateClipResponse, JobStatusResponse } from '@/types/api'

export function useCreateClipFromPlan() {
  return useMutation({
    mutationFn: (request: { plan_id: string; email: string }) =>
      createClipFromPlan(request),
  })
}

export function useJobStatus(jobId: string | null, enabled: boolean = true) {
  return useQuery({
    queryKey: ['jobStatus', jobId],
    queryFn: () => getJobStatus(jobId!),
    enabled: enabled && !!jobId,
    refetchInterval: (query) => {
      const data = query.state.data as JobStatusResponse | undefined
      if (data?.status === 'completed' || data?.status === 'failed') {
        return false
      }
      return 2000 // Refetch every 2 seconds
    },
  })
}

